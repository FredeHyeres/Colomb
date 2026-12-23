"""restauration.py — Remplacer les données de Colomb par une sauvegarde (mode bureau).

Deux sources possibles :
- un fichier de sauvegarde complète (archive_colomb.py) : base, photos et
  réglages sont remplacés ;
- une copie de la base seule (copies automatiques du dossier « sauvegardes ») :
  la base est remplacée, les photos et réglages actuels sont conservés.

1. Préparation, sans rien toucher aux données actuelles (preparer_copie) :
   la base de la source, déjà copiée dans un dossier de préparation, passe le
   contrôle d'intégrité complet, doit être une base de Colomb et ne pas venir
   d'une version plus récente. Une base plus ancienne est mise à jour ICI, sur
   la copie de préparation : si la migration échoue, rien n'a été touché.

2. Application (appliquer) :
   a. copie de sécurité des données actuelles dans
      sauvegardes/avant-restauration-AAAAMMJJ-HHMMSS/ (base par l'API de
      sauvegarde de SQLite, config.json) ; si elle échoue, on s'arrête là ;
   b. marqueur restauration-en-cours.json écrit sur le disque (écriture
      atomique) : il désigne la copie de sécurité ;
   c. base remplacée par l'API de sauvegarde de SQLite, sans supprimer le
      fichier (Windows ne peut pas remplacer un fichier ouvert) : tout ou rien ;
   d. photos : le dossier uploads actuel est déplacé dans la copie de
      sécurité, puis le dossier préparé prend sa place (deux renommages sur le
      même disque : aucune copie, rien à moitié écrit) ;
   e. config.json remplacé (écriture dans un fichier temporaire puis
      remplacement atomique) ;
   f. marqueur effacé : la restauration est terminée.
   Si une étape échoue, recuperer() remet aussitôt la copie de sécurité.

3. Coupure brutale (courant, processus tué) entre b et f : au démarrage
   suivant, avant toute autre chose, au_demarrage() trouve le marqueur et
   remet ensemble la base, les photos et les réglages de la copie de sécurité.
   recuperer() peut être interrompue et relancée sans dommage.

La copie de sécurité est conservée après une restauration réussie : c'est
l'état exact d'avant (base, photos remplacées et réglages). Elle n'est jamais
effacée automatiquement ; l'interface les liste, permet d'y revenir
(preparer_retour) et de les supprimer une à une (supprimer_copie_securite).

Revenir à une copie de sécurité est une restauration comme une autre (mêmes
contrôles, même mise à jour, nouvelle copie de sécurité, même reprise après une
coupure). La copie choisie n'est jamais modifiée ni déplacée : sa base, ses
photos et ses réglages sont COPIÉS dans le dossier de préparation, et c'est
cette préparation que les renommages de appliquer() déplacent.
"""
import json
import os
import re
import shutil
import sqlite3
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set

import version_base
from archive_colomb import (BASE, CONFIG, PHOTOS, SauvegardeRefusee, compter_pigeons, lister_photos,
                            verifier_espace)
from sauvegarde_sqlite import DOSSIER as DOSSIER_SAUVEGARDES
from sauvegarde_sqlite import SauvegardeImpossible, copier_base

MARQUEUR = "restauration-en-cours.json"
DOSSIER_TRAVAIL = "temporaire"          # préparations, fichiers à télécharger ; vidé au démarrage
PREFIXE_COPIE_SECURITE = "avant-restauration"
TABLES_COLOMB = {"pigeons", "eleveur"}


class RestaurationEchouee(RuntimeError):
    """Une étape a échoué ; les données d'avant ont été remises en place."""


class RecuperationImpossible(RuntimeError):
    """Les données d'avant n'ont pas pu être remises en place. Le marqueur est
    conservé : le prochain démarrage réessaie."""


@dataclass
class Donnees:
    """Emplacements des données de Colomb (mode bureau)."""
    dossier: Path
    base: Path
    photos: Path
    config: Path

    @property
    def sauvegardes(self) -> Path:
        return self.base.parent / DOSSIER_SAUVEGARDES

    @property
    def travail(self) -> Path:
        return self.dossier / DOSSIER_TRAVAIL

    @property
    def marqueur(self) -> Path:
        return self.dossier / MARQUEUR

    @classmethod
    def du_dossier(cls, dossier: Path) -> "Donnees":
        dossier = Path(dossier)
        return cls(dossier, dossier / BASE, dossier / PHOTOS, dossier / CONFIG)

    @classmethod
    def de_colomb(cls) -> "Donnees":
        import reglages
        s = reglages.settings
        base = Path(reglages.url_base(s).database)
        return cls(base.parent, base, reglages.dossier_photos(s), reglages.dossier_config(s) / CONFIG)


@dataclass
class Source:
    base: Path                       # base préparée (preparer_copie)
    photos: Optional[Path] = None    # dossier à mettre à la place de uploads ; None : photos conservées
    config: Optional[Path] = None    # config.json à mettre en place ; None : réglages conservés


@dataclass
class Recuperation:
    copie: Path
    debut: Optional[str]
    quand: str = field(default_factory=lambda: datetime.now().astimezone().isoformat(timespec="seconds"))


# Dernière remise en état faite au démarrage (affichée par l'interface).
DERNIERE_RECUPERATION: Optional[Recuperation] = None


def point_de_controle(etape: str) -> None:
    """Sans effet. Les tests le remplacent pour arrêter Colomb à une étape
    précise de la restauration (« marqueur », « apres_base »,
    « pendant_photos », « apres_photos », « avant_fin »)."""


# ── Préparation ──────────────────────────────────────────────────────────────

@dataclass
class CopiePreparee:
    version_avant: int
    migree: bool
    pigeons: int
    photos_referencees: Set[str]


def _connexion(fichier: Path) -> sqlite3.Connection:
    return sqlite3.connect(str(fichier), timeout=30)


def controler_base(fichier: Path, version_app: Optional[int] = None) -> int:
    """Contrôle d'intégrité complet, tables de Colomb, version. Renvoie la version."""
    version_app = version_base.VERSION_ACTUELLE if version_app is None else version_app
    try:
        conn = _connexion(fichier)
        try:
            integrite = [r[0] for r in conn.execute("PRAGMA integrity_check(5)").fetchall()]
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            version = conn.execute("PRAGMA user_version").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise SauvegardeRefusee("base_endommagee", detail=str(exc)) from exc
    if integrite != ["ok"]:
        raise SauvegardeRefusee("base_endommagee", detail="; ".join(integrite)[:300])
    if not TABLES_COLOMB <= tables:
        raise SauvegardeRefusee("base_pas_colomb")
    if version > version_app:
        raise SauvegardeRefusee("base_recente", version_base=version, version_app=version_app)
    return version


def _completer_tables(fichier: Path) -> None:
    """Tables apparues depuis la sauvegarde (comme create_all au démarrage)."""
    import models  # noqa: F401
    from database import Base
    moteur = version_base._moteur_transactionnel(fichier)
    try:
        with moteur.begin() as conn:
            Base.metadata.create_all(conn)
    finally:
        moteur.dispose()


def _taille_page(fichier: Path) -> int:
    conn = _connexion(fichier)
    try:
        return conn.execute("PRAGMA page_size").fetchone()[0]
    finally:
        conn.close()


def _aligner_taille_page(fichier: Path, modele: Path) -> None:
    """L'API de sauvegarde ne peut pas écrire dans une base en mode WAL dont la
    taille de page diffère : la copie préparée prend celle de la base actuelle."""
    try:
        taille = _taille_page(modele)
    except sqlite3.Error:
        return
    if _taille_page(fichier) == taille:
        return
    conn = _connexion(fichier)
    try:
        conn.execute("PRAGMA journal_mode = DELETE")
        conn.execute(f"PRAGMA page_size = {int(taille)}")
        conn.execute("VACUUM")
    finally:
        conn.close()


def photos_referencees(fichier: Path) -> Set[str]:
    """Chemins relatifs (dans uploads) des photos utilisées par la base."""
    conn = _connexion(fichier)
    try:
        lignes = conn.execute(
            "SELECT photo FROM pigeons WHERE photo LIKE '/uploads/%' "
            "UNION SELECT photo_colombier FROM eleveur WHERE photo_colombier LIKE '/uploads/%'").fetchall()
    finally:
        conn.close()
    return {r[0][len("/uploads/"):] for r in lignes if r[0]}


def preparer_copie(fichier: Path, base_actuelle: Optional[Path] = None, version_app: Optional[int] = None,
                   migrations: Optional[Dict[int, Callable]] = None) -> CopiePreparee:
    """Contrôle la base copiée dans le dossier de préparation et la met au
    niveau de l'application (migrations). Ne touche qu'à cette copie. Lève
    SauvegardeRefusee (base_endommagee, base_pas_colomb, base_recente, migration)."""
    fichier = Path(fichier)
    version_avant = controler_base(fichier, version_app)
    try:
        rapport = version_base.preparer(fichier, version_app, migrations)
    except version_base.BasePlusRecente as exc:
        raise SauvegardeRefusee("base_recente", version_base=exc.version_base,
                                version_app=exc.version_app) from exc
    except version_base.BaseIllisible as exc:
        raise SauvegardeRefusee("base_endommagee", detail=exc.detail) from exc
    except version_base.MigrationImpossible as exc:
        raise SauvegardeRefusee("migration", detail=str(exc.__cause__ or exc)[:300]) from exc
    _completer_tables(fichier)
    if base_actuelle is not None and Path(base_actuelle).is_file():
        _aligner_taille_page(fichier, Path(base_actuelle))
    _, pigeons = _compter(fichier)
    return CopiePreparee(version_avant=version_avant, migree=rapport.copie is not None,
                         pigeons=pigeons, photos_referencees=photos_referencees(fichier))


def _compter(fichier: Path):
    from archive_colomb import compter_pigeons
    return compter_pigeons(fichier)


# ── Petits outils de fichiers ────────────────────────────────────────────────

def _dossier_libre(parent: Path, prefixe: str) -> Path:
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S")
    cible, n = parent / f"{prefixe}-{horodatage}", 2
    while cible.exists():
        cible, n = parent / f"{prefixe}-{horodatage}-{n}", n + 1
    return cible


def _renommer(source: Path, cible: Path) -> None:
    """Renommage d'un dossier. Sous Windows, un antivirus ou l'indexation peut
    bloquer un instant un fichier du dossier : on réessaie pendant 10 s."""
    for essai in range(100):
        try:
            os.rename(source, cible)
            return
        except PermissionError:
            if essai == 99:
                raise
            time.sleep(0.1)


def _ecrire_fichier(contenu: bytes, cible: Path) -> None:
    """Écriture atomique : fichier temporaire, vidage sur le disque, remplacement."""
    temporaire = cible.with_name(cible.name + ".tmp")
    with open(temporaire, "wb") as f:
        f.write(contenu)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temporaire, cible)


def _copier_fichier(source: Path, cible: Path) -> None:
    _ecrire_fichier(Path(source).read_bytes(), cible)


def remplacer_base(source: Path, cible: Path) -> None:
    """Remplace le contenu de la base cible par celui de source, par l'API de
    sauvegarde de SQLite : une seule transaction sur la cible, donc tout ou
    rien, même si le processus est tué. Aucune connexion de Colomb ne doit être
    ouverte (moteur fermé par l'appelant)."""
    conn_source = _connexion(source)
    try:
        conn_cible = _connexion(cible)
        try:
            conn_source.backup(conn_cible)
            verification = conn_cible.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            conn_cible.close()
    finally:
        conn_source.close()
    if verification != "ok":
        raise sqlite3.DatabaseError(f"base remplacée non intègre : {verification}")


def _remettre_base(copie: Path, cible: Path) -> None:
    """Remet la base de la copie de sécurité. Si la base actuelle ne s'ouvre
    plus, le fichier est remplacé (au démarrage, rien ne l'utilise)."""
    try:
        remplacer_base(copie, cible)
        return
    except sqlite3.Error:
        pass
    temporaire = cible.with_name(cible.name + ".recuperation")
    shutil.copyfile(copie, temporaire)
    with open(temporaire, "rb+") as f:
        os.fsync(f.fileno())
    # Journaux d'abord : appliqués à la base remise, ils l'abîmeraient.
    for suffixe in ("-wal", "-shm", "-journal"):
        Path(f"{cible}{suffixe}").unlink(missing_ok=True)
    os.replace(temporaire, cible)


# ── Application ──────────────────────────────────────────────────────────────

def _ecrire_marqueur(d: Donnees, contenu: dict) -> None:
    _ecrire_fichier(json.dumps(contenu, ensure_ascii=False, indent=2).encode("utf-8"), d.marqueur)


def appliquer(source: Source, d: Donnees) -> Path:
    """Remplace les données de Colomb par la source préparée. Renvoie le
    dossier de la copie de sécurité. Lève SauvegardeRefusee (copie de sécurité
    impossible : rien n'a été modifié), RestaurationEchouee (données d'avant
    remises) ou RecuperationImpossible."""
    d.photos.mkdir(parents=True, exist_ok=True)
    copie = _dossier_libre(d.sauvegardes, PREFIXE_COPIE_SECURITE)
    config_existait = d.config.is_file()
    try:
        copie.mkdir(parents=True)
        copier_base(d.base, copie / BASE)
        if config_existait:
            _copier_fichier(d.config, copie / CONFIG)
        _ecrire_marqueur(d, {
            "copie": copie.relative_to(d.dossier).as_posix(),
            "photos": source.photos is not None,
            "config": source.config is not None,
            "config_existait": config_existait,
            "debut": datetime.now().astimezone().isoformat(timespec="seconds"),
        })
    except (SauvegardeImpossible, OSError) as exc:
        shutil.rmtree(copie, ignore_errors=True)
        try:
            d.marqueur.unlink(missing_ok=True)
        except OSError:
            pass
        raise SauvegardeRefusee("copie_securite", detail=str(exc)[:300]) from exc

    try:
        point_de_controle("marqueur")
        remplacer_base(source.base, d.base)
        point_de_controle("apres_base")
        if source.photos is not None:
            _renommer(d.photos, copie / PHOTOS)
            point_de_controle("pendant_photos")
            _renommer(source.photos, d.photos)
            (d.photos / "colombier").mkdir(exist_ok=True)
            point_de_controle("apres_photos")
        if source.config is not None:
            _copier_fichier(source.config, d.config)
        point_de_controle("avant_fin")
        d.marqueur.unlink()
    except Exception as exc:
        try:
            recuperer(d)
        except Exception as exc_recuperation:
            raise RecuperationImpossible(
                f"{exc} ; remise en état : {exc_recuperation}") from exc_recuperation
        raise RestaurationEchouee(str(exc)) from exc
    return copie


# ── Remise en état ───────────────────────────────────────────────────────────

def recuperer(d: Donnees) -> Optional[Recuperation]:
    """Si une restauration a été interrompue (marqueur présent), remet la base,
    les photos et les réglages de sa copie de sécurité, puis efface le marqueur.
    Sans marqueur, ne fait rien et renvoie None."""
    if not d.marqueur.exists():
        return None
    try:
        marqueur = json.loads(d.marqueur.read_text(encoding="utf-8"))
        copie = (d.dossier / marqueur["copie"]).resolve()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise RecuperationImpossible(f"marqueur illisible ({d.marqueur}) : {exc}") from exc
    if not copie.is_relative_to(d.sauvegardes.resolve()) or not (copie / BASE).is_file():
        raise RecuperationImpossible(f"copie de sécurité introuvable : {copie}")

    try:
        _remettre_base(copie / BASE, d.base)
        if marqueur.get("photos"):
            anciennes = copie / PHOTOS
            if anciennes.is_dir():
                if d.photos.exists():
                    d.travail.mkdir(parents=True, exist_ok=True)
                    _renommer(d.photos, _dossier_libre(d.travail, "photos-abandonnees"))
                _renommer(anciennes, d.photos)
            # Sinon, le dossier uploads n'a pas encore été déplacé : ce sont
            # toujours les photos d'avant.
            (d.photos / "colombier").mkdir(parents=True, exist_ok=True)
        if marqueur.get("config"):
            if (copie / CONFIG).is_file():
                _copier_fichier(copie / CONFIG, d.config)
            elif not marqueur.get("config_existait"):
                d.config.unlink(missing_ok=True)
        d.marqueur.unlink()
    except (OSError, sqlite3.Error) as exc:
        raise RecuperationImpossible(f"{exc} (copie de sécurité : {copie})") from exc
    return Recuperation(copie=copie, debut=marqueur.get("debut"))


def au_demarrage(d: Optional[Donnees] = None) -> Optional[Recuperation]:
    """À appeler au démarrage, avant d'ouvrir la base : termine une
    restauration interrompue, puis vide le dossier de travail."""
    global DERNIERE_RECUPERATION
    d = d or Donnees.de_colomb()
    rapport = recuperer(d)
    if rapport is not None:
        DERNIERE_RECUPERATION = rapport
    if d.travail.exists():
        _effacer_dossier(d.travail)
    return rapport


def message_recuperation(rapport: Recuperation) -> str:
    return (
        "⚠️  Une restauration de sauvegarde a été interrompue (Colomb arrêté brutalement ou "
        "coupure de courant).\n"
        "    Colomb a remis les données d'avant la restauration : base, photos et réglages.\n"
        f"    (copie de sécurité conservée : {rapport.copie})"
    )


def compter_photos(dossier: Path) -> int:
    return len(lister_photos(dossier))


# ── Copies de sécurité : liste, retour, suppression ──────────────────────────

_NOM_COPIE_SECURITE = re.compile(rf"{PREFIXE_COPIE_SECURITE}-(\d{{8}})-(\d{{6}})(?:-\d+)?")


def date_copie_securite(nom: str) -> Optional[datetime]:
    """Date d'une copie de sécurité d'après son nom, ou None si ce n'en est pas une."""
    m = _NOM_COPIE_SECURITE.fullmatch(nom)
    if not m:
        return None
    try:
        return datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
    except ValueError:
        return None


def _est_un_lien(chemin: Path) -> bool:
    return chemin.is_symlink() or os.path.isjunction(chemin)


def copie_securite(d: Donnees, nom: str) -> Path:
    """Dossier de la copie de sécurité désignée par son nom seul (jamais un
    chemin) : sous-dossier direct de « sauvegardes », pas un lien."""
    chemin = d.sauvegardes / nom
    if (date_copie_securite(nom) is None or _est_un_lien(chemin) or not chemin.is_dir()
            or chemin.resolve().parent != d.sauvegardes.resolve()):
        raise SauvegardeRefusee("copie_introuvable")
    return chemin


def taille_dossier(dossier: Path) -> int:
    total = 0
    for racine, _, fichiers in os.walk(dossier, followlinks=False):
        for nom in fichiers:
            try:
                total += os.lstat(os.path.join(racine, nom)).st_size
            except OSError:
                pass
    return total


def lister_copies_securite(d: Donnees, version_app: Optional[int] = None) -> List[dict]:
    """Copies d'avant restauration, les plus récentes d'abord : date, taille,
    pigeons, photos (None : la copie n'en contient pas, les photos actuelles
    seraient gardées), réglages, état (ok, trop_recente, illisible)."""
    version_app = version_base.VERSION_ACTUELLE if version_app is None else version_app
    copies = []
    if not d.sauvegardes.is_dir():
        return copies
    for chemin in d.sauvegardes.iterdir():
        quand = date_copie_securite(chemin.name)
        if quand is None or _est_un_lien(chemin) or not chemin.is_dir():
            continue
        photos = chemin / PHOTOS
        copie = {"nom": chemin.name, "date": quand.isoformat(), "taille": taille_dossier(chemin),
                 "pigeons": None, "photos": compter_photos(photos) if photos.is_dir() else None,
                 "reglages": (chemin / CONFIG).is_file(), "etat": "ok"}
        try:
            if not (chemin / BASE).is_file():
                raise sqlite3.DatabaseError("base absente")
            version, copie["pigeons"] = compter_pigeons(chemin / BASE)
            if version > version_app:
                copie["etat"] = "trop_recente"
        except sqlite3.Error:
            copie["etat"] = "illisible"
        copies.append(copie)
    return sorted(copies, key=lambda c: (c["date"], c["nom"]), reverse=True)


@dataclass
class RetourPrepare:
    source: Source
    copie: CopiePreparee
    photos: Optional[int]          # photos de la copie ; None : elle n'en contient pas
    reglages: bool                 # la copie contient config.json
    photos_manquantes: int         # sans photos dans la copie : photos utilisées mais absentes


def _copier_base_lecture_seule(source: Path, cible: Path) -> None:
    """Copie par l'API de sauvegarde, la source ouverte en lecture seule."""
    try:
        conn_source = sqlite3.connect(Path(source).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
        try:
            conn_cible = sqlite3.connect(str(cible))
            try:
                conn_source.backup(conn_cible)
                conn_cible.execute("PRAGMA journal_mode = DELETE")
            finally:
                conn_cible.close()
        finally:
            conn_source.close()
    except sqlite3.Error as exc:
        raise SauvegardeRefusee("base_endommagee", detail=str(exc)[:300]) from exc


def preparer_retour(d: Donnees, nom: str, dossier: Path, version_app: Optional[int] = None,
                    migrations: Optional[Dict[int, Callable]] = None) -> RetourPrepare:
    """Prépare, dans « dossier » (zone de préparation), le retour aux données
    d'une copie de sécurité, sans rien toucher aux données actuelles ni à la
    copie. Mêmes contrôles qu'une restauration (intégrité, base de Colomb,
    version, mise à jour, espace disque). Lève SauvegardeRefusee."""
    copie = copie_securite(d, nom)
    if not (copie / BASE).is_file():
        raise SauvegardeRefusee("base_absente")
    photos_copie = lister_photos(copie / PHOTOS) if (copie / PHOTOS).is_dir() else None
    taille_photos = sum(chemin.stat().st_size for _, chemin in photos_copie or [])
    # Base copiée (et sa copie d'avant mise à jour), photos copiées, puis la
    # nouvelle copie de sécurité de la base actuelle (appliquer).
    taille_actuelle = d.base.stat().st_size if d.base.is_file() else 0
    verifier_espace(dossier, 2 * (copie / BASE).stat().st_size + taille_photos + taille_actuelle)

    base = dossier / BASE
    _copier_base_lecture_seule(copie / BASE, base)
    photos = None
    if photos_copie is not None:
        photos = dossier / PHOTOS
        photos.mkdir()
        for nom_photo, chemin in photos_copie:          # « uploads/… »
            cible = dossier / nom_photo
            cible.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(chemin, cible)
    config = None
    if (copie / CONFIG).is_file():
        config = dossier / CONFIG
        shutil.copy2(copie / CONFIG, config)
    prete = preparer_copie(base, d.base, version_app, migrations)
    manquantes = 0 if photos is not None else sum(
        1 for chemin in prete.photos_referencees if not (d.photos / chemin).is_file())
    return RetourPrepare(Source(base, photos, config), prete,
                         None if photos_copie is None else len(photos_copie), config is not None, manquantes)


def _effacer_dossier(dossier: Path) -> None:
    """Efface un dossier, fichiers en lecture seule compris ; ce qui reste
    bloqué part au prochain démarrage (dossier de travail)."""
    def lecture_seule(fonction, chemin, _exc):
        try:
            os.chmod(chemin, 0o700)
            fonction(chemin)
        except OSError:
            pass
    shutil.rmtree(dossier, onexc=lecture_seule)


def supprimer_copie_securite(d: Donnees, nom: str) -> None:
    """Supprime une copie de sécurité, à la demande de l'utilisateur. Jamais
    pendant une restauration (marqueur présent). Le dossier est d'abord
    déplacé dans le dossier de travail : il quitte la liste d'un seul coup, et
    s'il ne peut pas l'être, rien n'est effacé."""
    if d.marqueur.exists():
        raise SauvegardeRefusee("occupe")
    copie = copie_securite(d, nom)
    d.travail.mkdir(parents=True, exist_ok=True)
    corbeille = _dossier_libre(d.travail, "suppression")
    _renommer(copie, corbeille)
    _effacer_dossier(corbeille)
