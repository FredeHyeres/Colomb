"""Sauvegarde et restauration depuis l'interface (mode bureau seulement ;
sous Docker, ces adresses n'existent pas).

  GET  /api/sauvegarde/etat                 copies automatiques, dernier état
  POST /api/sauvegarde/creer                prépare le fichier de sauvegarde
  GET  /api/sauvegarde/telecharger/{jeton}  le télécharge (une seule fois)
  POST /api/sauvegarde/verifier             reçoit un fichier, le vérifie et
                                            le prépare (corps : le zip brut)
  POST /api/sauvegarde/verifier-copie       prépare une copie automatique
  POST /api/sauvegarde/verifier-copie-securite
                                            prépare le retour à une copie
                                            d'avant restauration
  POST /api/sauvegarde/restaurer            applique la préparation
  POST /api/sauvegarde/annuler              abandonne la préparation
  POST /api/sauvegarde/supprimer-copie-securite
                                            supprime une copie d'avant
                                            restauration (jamais automatique)

Les POST passent par le contrôle d'Origin (protection_locale.py) : une autre
page web ne peut ni lancer une sauvegarde ni restaurer. Le téléchargement est
un GET, accessible seulement avec le jeton aléatoire que renvoie « creer ».

Vérifier ne touche à rien : tout se passe dans le dossier « temporaire ».
Pendant la restauration, les autres requêtes attendent (GardeRestauration) et
les connexions à la base sont fermées : aucune écriture ne peut se glisser
entre la copie de sécurité et le remplacement.
"""
import asyncio
import logging
import secrets
import shutil
import sqlite3
import sys
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel
from starlette.background import BackgroundTask

import archive_colomb
import config_manager
import copies_auto
import restauration
import version_base
from archive_colomb import MIO, SauvegardeRefusee
from database import engine
from sauvegarde_sqlite import SauvegardeImpossible, copier_base

# Journal (journal.py) : refus, échecs et résultats, sans noms ni contenu.
log = logging.getLogger("colomb.sauvegarde")

router = APIRouter(prefix="/api/sauvegarde", tags=["Sauvegarde"])

VALIDITE = 3600          # secondes : préparations et téléchargements non utilisés
ATTENTE_MAX = 30         # secondes : fin des requêtes en cours avant de restaurer


# ── Pause des requêtes pendant la restauration ───────────────────────────────

class Garde:
    def __init__(self):
        self.actives = 0
        self.ouvert = True
        self.restauration_en_cours = False
        self.hors_service: Optional[dict] = None    # échec grave : redémarrer Colomb

    async def attendre_seule(self, delai: float) -> bool:
        """Attend que la requête de restauration soit la seule en cours."""
        limite = time.monotonic() + delai
        while self.actives > 1:
            if time.monotonic() > limite:
                return False
            await asyncio.sleep(0.05)
        return True


GARDE = Garde()
CHEMINS_LIBRES = {"/health", "/api/bureau/quitter"}


class GardeRestauration:
    """Middleware : compte les requêtes en cours ; pendant une restauration,
    les nouvelles attendent qu'elle soit finie (/health et « Quitter Colomb »
    passent toujours)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["path"] in CHEMINS_LIBRES:
            await self.app(scope, receive, send)
            return
        if GARDE.hors_service is not None:
            await JSONResponse(status_code=503, content={"detail": GARDE.hors_service})(scope, receive, send)
            return
        while not GARDE.ouvert:
            await asyncio.sleep(0.05)
        GARDE.actives += 1
        try:
            await self.app(scope, receive, send)
        finally:
            GARDE.actives -= 1


# ── Préparations et téléchargements ──────────────────────────────────────────

@dataclass
class Preparation:
    dossier: Path
    source: restauration.Source
    cree: float = field(default_factory=time.monotonic)


@dataclass
class Telechargement:
    fichier: Path
    nom: str
    cree: float = field(default_factory=time.monotonic)


PREPARATIONS: Dict[str, Preparation] = {}
TELECHARGEMENTS: Dict[str, Telechargement] = {}


def _donnees() -> restauration.Donnees:
    return restauration.Donnees.de_colomb()


def _refus(exc: SauvegardeRefusee, statut: Optional[int] = None) -> HTTPException:
    if statut is None:
        statut = 507 if exc.motif == "espace_disque" else 422
    # Le détail (texte d'une erreur, qui peut citer des noms ou des
    # matricules) va à l'utilisateur ; le journal n'a que le type et les
    # codes de l'erreur d'origine (journal.resume).
    import journal
    origine = exc.__cause__ or exc.__context__ or sys.exc_info()[1]
    log.log(logging.ERROR if statut >= 500 else logging.WARNING,
            "Refus ou échec (%s, %s)%s", exc.motif, statut,
            f" : {journal.resume(origine)}" if origine is not None and origine is not exc else "")
    return HTTPException(status_code=statut, detail=exc.detail())


def _effacer(chemin: Path) -> None:
    if chemin.is_dir():
        shutil.rmtree(chemin, ignore_errors=True)
    else:
        try:
            chemin.unlink(missing_ok=True)
        except OSError:
            pass


def _annuler_preparations() -> None:
    for jeton in list(PREPARATIONS):
        _effacer(PREPARATIONS.pop(jeton).dossier)


def _nettoyer_telechargements() -> None:
    for jeton, telechargement in list(TELECHARGEMENTS.items()):
        if time.monotonic() - telechargement.cree > VALIDITE:
            _effacer(TELECHARGEMENTS.pop(jeton).fichier)


def _taille(chemin: Path) -> int:
    try:
        return chemin.stat().st_size
    except OSError:
        return 0


def _texte(valeur, longueur=40) -> Optional[str]:
    """Valeur lue dans un fichier envoyé : affichée telle quelle, donc bornée."""
    return valeur[:longueur] if isinstance(valeur, str) else None


def _actuelles(d: restauration.Donnees) -> dict:
    try:
        _, pigeons = archive_colomb.compter_pigeons(d.base)
    except sqlite3.Error:
        pigeons = None
    return {"pigeons": pigeons, "photos": restauration.compter_photos(d.photos)}


# ── Adresses ─────────────────────────────────────────────────────────────────

@router.get("/etat")
async def etat():
    d = _donnees()
    copies = await asyncio.to_thread(copies_auto.lister, d.sauvegardes, version_base.VERSION_ACTUELLE)
    copies_securite = await asyncio.to_thread(restauration.lister_copies_securite, d)
    auto = copies_auto.ETAT
    recuperation = restauration.DERNIERE_RECUPERATION
    return {
        "copies": copies,
        "copies_securite": copies_securite,
        "copie_du_jour": {"statut": auto.statut, "erreur": auto.erreur},
        "recuperation": None if recuperation is None else {
            "copie": str(recuperation.copie), "debut": recuperation.debut, "quand": recuperation.quand},
        "dossier_sauvegardes": str(d.sauvegardes),
    }


@router.post("/creer")
async def creer(request: Request):
    d = _donnees()
    _nettoyer_telechargements()
    jeton = secrets.token_urlsafe(24)
    nom = f"Colomb-sauvegarde-{datetime.now():%Y-%m-%d-%H%M}.zip"
    fichier = d.travail / f"telechargement-{jeton[:16]}.zip"
    try:
        d.travail.mkdir(parents=True, exist_ok=True)
        resume = await asyncio.to_thread(archive_colomb.creer, d.base, d.photos, d.config, fichier,
                                         request.app.version)
    except SauvegardeRefusee as exc:
        raise _refus(exc, 507 if exc.motif == "espace_disque" else 500)
    except OSError as exc:
        raise _refus(SauvegardeRefusee("ecriture", detail=str(exc)[:300]), 500)
    TELECHARGEMENTS[jeton] = Telechargement(fichier, nom)
    log.info("Sauvegarde créée : %s pigeons, %s photos, %s octets", resume.pigeons, resume.photos, resume.taille)
    return {"jeton": jeton, "nom": nom, "taille": resume.taille, "pigeons": resume.pigeons,
            "photos": resume.photos}


@router.get("/telecharger/{jeton}")
async def telecharger(jeton: str):
    telechargement = TELECHARGEMENTS.pop(jeton, None)
    if telechargement is None or not telechargement.fichier.is_file():
        raise _refus(SauvegardeRefusee("expiree"), 404)
    return FileResponse(telechargement.fichier, media_type="application/zip", filename=telechargement.nom,
                        background=BackgroundTask(_effacer, telechargement.fichier))


async def _recevoir(request: Request, cible: Path) -> None:
    """Enregistre le corps de la requête (le fichier choisi) sans dépasser
    l'espace disque libre ; aucune taille maximale fixe."""
    libre = archive_colomb.espace_libre(cible.parent)
    annonce = request.headers.get("content-length", "")
    if annonce.isdigit():
        archive_colomb.verifier_espace(cible.parent, int(annonce))
    maximum = libre - archive_colomb.MARGE_DISQUE
    recu = 0
    with open(cible, "wb") as f:
        async for morceau in request.stream():
            recu += len(morceau)
            if recu > maximum:
                raise SauvegardeRefusee("espace_disque", necessaire_mo=-(-(recu + archive_colomb.MARGE_DISQUE) // MIO),
                                        libre_mo=libre // MIO)
            f.write(morceau)
    if recu == 0:
        raise SauvegardeRefusee("vide")


def _nouvelle_preparation(d: restauration.Donnees):
    _annuler_preparations()
    jeton = secrets.token_urlsafe(24)
    dossier = d.travail / f"preparation-{jeton[:16]}"
    try:
        dossier.mkdir(parents=True)
    except OSError as exc:
        raise _refus(SauvegardeRefusee("ecriture", detail=str(exc)[:300]), 500)
    return jeton, dossier


@router.post("/verifier")
async def verifier(request: Request):
    """Corps : le fichier de sauvegarde tel quel (Content-Type application/zip)."""
    d = _donnees()
    jeton, dossier = _nouvelle_preparation(d)
    try:
        archive = dossier / "sauvegarde.zip"
        await _recevoir(request, archive)
        contenu = await asyncio.to_thread(archive_colomb.extraire, archive, dossier / "contenu",
                                          _taille(d.base))
        archive.unlink()
        prete = await asyncio.to_thread(restauration.preparer_copie, contenu.base, d.base)
        manifeste = contenu.manifeste
        apercu = {"jeton": jeton, "type": "fichier", "date": _texte(manifeste.get("cree_le")),
                  "version_colomb": _texte(manifeste.get("version_colomb"), 20),
                  "pigeons": prete.pigeons, "photos": contenu.nombre_photos, "migree": prete.migree,
                  "actuelles": _actuelles(d)}
    except SauvegardeRefusee as exc:
        _effacer(dossier)
        raise _refus(exc)
    except OSError as exc:
        _effacer(dossier)
        raise _refus(SauvegardeRefusee("ecriture", detail=str(exc)[:300]), 500)
    except BaseException:
        _effacer(dossier)
        raise
    PREPARATIONS[jeton] = Preparation(dossier, restauration.Source(contenu.base, contenu.photos, contenu.config))
    return apercu


class CopieDemandee(BaseModel):
    nom: str


@router.post("/verifier-copie")
async def verifier_copie(corps: CopieDemandee):
    """Copie automatique (base seule) : les photos actuelles sont conservées."""
    d = _donnees()
    copie = d.sauvegardes / corps.nom
    if not copies_auto.nom_de_copie_valide(corps.nom) or not copie.is_file():
        raise _refus(SauvegardeRefusee("copie_introuvable"), 404)
    jeton, dossier = _nouvelle_preparation(d)
    try:
        archive_colomb.verifier_espace(dossier, 2 * _taille(copie) + _taille(d.base))
        base = dossier / archive_colomb.BASE
        try:
            await asyncio.to_thread(copier_base, copie, base)
        except SauvegardeImpossible as exc:
            raise SauvegardeRefusee("base_endommagee", detail=str(exc)[:300]) from exc
        prete = await asyncio.to_thread(restauration.preparer_copie, base, d.base)
        manquantes = sum(1 for chemin in prete.photos_referencees if not (d.photos / chemin).is_file())
        quand = datetime.strptime(corps.nom[7:22], "%Y%m%d-%H%M%S")
        apercu = {"jeton": jeton, "type": "copie", "nom": corps.nom, "date": quand.isoformat(),
                  "pigeons": prete.pigeons, "migree": prete.migree, "photos_manquantes": manquantes,
                  "actuelles": _actuelles(d)}
    except SauvegardeRefusee as exc:
        _effacer(dossier)
        raise _refus(exc)
    except BaseException:
        _effacer(dossier)
        raise
    PREPARATIONS[jeton] = Preparation(dossier, restauration.Source(base))
    return apercu


@router.post("/verifier-copie-securite")
async def verifier_copie_securite(corps: CopieDemandee):
    """Copie d'avant restauration : base, photos et réglages qu'elle contient
    (copiés ; la copie elle-même reste intacte)."""
    d = _donnees()
    jeton, dossier = _nouvelle_preparation(d)
    try:
        retour = await asyncio.to_thread(restauration.preparer_retour, d, corps.nom, dossier)
        apercu = {"jeton": jeton, "type": "securite", "nom": corps.nom,
                  "date": restauration.date_copie_securite(corps.nom).isoformat(),
                  "pigeons": retour.copie.pigeons, "photos": retour.photos, "reglages": retour.reglages,
                  "migree": retour.copie.migree, "photos_manquantes": retour.photos_manquantes,
                  "actuelles": _actuelles(d)}
    except SauvegardeRefusee as exc:
        _effacer(dossier)
        raise _refus(exc, 404 if exc.motif == "copie_introuvable" else None)
    except OSError as exc:
        _effacer(dossier)
        raise _refus(SauvegardeRefusee("ecriture", detail=str(exc)[:300]), 500)
    except BaseException:
        _effacer(dossier)
        raise
    PREPARATIONS[jeton] = Preparation(dossier, retour.source)
    return apercu


@router.post("/supprimer-copie-securite", status_code=204)
async def supprimer_copie_securite(corps: CopieDemandee):
    d = _donnees()
    if GARDE.restauration_en_cours:
        raise _refus(SauvegardeRefusee("occupe"), 409)
    try:
        await asyncio.to_thread(restauration.supprimer_copie_securite, d, corps.nom)
        log.info("Copie d'avant restauration supprimée : %s", corps.nom)
    except SauvegardeRefusee as exc:
        raise _refus(exc, {"copie_introuvable": 404, "occupe": 409}.get(exc.motif))
    except OSError as exc:
        raise _refus(SauvegardeRefusee("ecriture", detail=str(exc)[:300]), 500)


class Jeton(BaseModel):
    jeton: str
    lang: Optional[str] = None


@router.post("/annuler", status_code=204)
async def annuler(corps: Jeton):
    preparation = PREPARATIONS.pop(corps.jeton, None)
    if preparation is not None:
        _effacer(preparation.dossier)


@router.post("/restaurer")
async def restaurer(corps: Jeton):
    d = _donnees()
    if GARDE.restauration_en_cours:
        raise _refus(SauvegardeRefusee("occupe"), 409)
    preparation = PREPARATIONS.pop(corps.jeton, None)
    if preparation is None or time.monotonic() - preparation.cree > VALIDITE:
        if preparation is not None:
            _effacer(preparation.dossier)
        raise _refus(SauvegardeRefusee("expiree"), 410)

    GARDE.restauration_en_cours, GARDE.ouvert = True, False
    try:
        if not await GARDE.attendre_seule(ATTENTE_MAX):
            raise _refus(SauvegardeRefusee("occupe"), 503)
        await engine.dispose()
        log.info("Restauration : début")
        try:
            copie = await asyncio.to_thread(restauration.appliquer, preparation.source, d)
        except SauvegardeRefusee as exc:
            raise _refus(exc, 507 if exc.motif == "espace_disque" else 500)
        except restauration.RecuperationImpossible as exc:
            log.critical("Restauration échouée, données d'avant non remises", exc_info=True)
            GARDE.hors_service = SauvegardeRefusee("echec_grave", detail=str(exc)[:300]).detail()
            raise HTTPException(status_code=500, detail=GARDE.hors_service)
        except restauration.RestaurationEchouee as exc:
            log.error("Restauration échouée, données d'avant remises", exc_info=True)
            raise _refus(SauvegardeRefusee("echec", detail=str(exc)[:300]), 500)
        # Sauvegarde sans réglages, restaurée au premier lancement : sans
        # config.json, l'assistant reviendrait. On garde la langue choisie.
        if not d.config.exists():
            lang = corps.lang if corps.lang in config_manager.SEED_MODULES else config_manager.DEFAULT_LANG
            config_manager.save_config({"lang": lang})
        _, pigeons = archive_colomb.compter_pigeons(d.base)
        log.info("Restauration terminée : %s pigeons (copie de sécurité %s)", pigeons, copie.name)
        return {"pigeons": pigeons, "copie_securite": str(copie),
                "lang": (config_manager.load_config() or {}).get("lang")}
    finally:
        await engine.dispose()
        GARDE.ouvert, GARDE.restauration_en_cours = True, False
        _effacer(preparation.dossier)
