"""archive_colomb.py — Fichier de sauvegarde complète de Colomb (mode bureau).

Un seul fichier zip, à copier sur une clé USB ou dans un espace en ligne :

    manifeste.json  format, date, versions de Colomb et de la base, nombres
                    de pigeons et de photos, et pour chaque fichier sa taille
                    et son empreinte SHA-256 ;
    colomb.db       la base, copiée par l'API de sauvegarde de SQLite :
                    cohérente même pendant que Colomb tourne ;
    config.json     langue et réponses de l'assistant (s'il existe) ;
    uploads/…       les photos (pigeons, et colombier/).

La base enregistre les photos par un chemin relatif (/uploads/…) : le fichier
peut être restauré sur un autre ordinateur. Il n'est pas chiffré.

creer() écrit le fichier. extraire() le vérifie entièrement puis l'extrait
dans un dossier de préparation, sans jamais toucher aux données de Colomb. Elle
lève SauvegardeRefusee, avec un motif que l'interface traduit, si :
- ce n'est pas un zip, ou pas une sauvegarde de Colomb (manifeste) ;
- le format vient d'une version plus récente de Colomb ;
- un nom de fichier est dangereux (« .. », chemin absolu, lecteur, nom réservé
  de Windows…), un fichier est chiffré ou est un lien, ou un nom apparaît deux
  fois (Windows ne distingue pas majuscules et minuscules) ;
- le contenu ne correspond pas au manifeste (fichier en trop ou manquant,
  taille ou empreinte différente) ;
- l'espace disque ne suffit pas.

Aucune limite de taille fixe : une sauvegarde créée par Colomb n'est jamais
refusée à cause de sa taille. La limite est l'espace disque disponible,
contrôlé avant de commencer avec la taille une fois décompressée (déclarée
dans le zip ; zipfile n'écrit jamais plus que cette taille, et l'empreinte
est vérifiée).

La base extraite est contrôlée ensuite par restauration.preparer_copie().
"""
import hashlib
import json
import os
import shutil
import sqlite3
import stat
import zipfile
import zlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from sauvegarde_sqlite import SauvegardeImpossible, copier_base

FORMAT = "colomb-sauvegarde"
VERSION_FORMAT = 1
MANIFESTE = "manifeste.json"
BASE = "colomb.db"
CONFIG = "config.json"
PHOTOS = "uploads"

MIO = 1024 * 1024
MARGE_DISQUE = 100 * MIO               # toujours laisser au moins 100 Mo libres
TAILLE_MAX_MANIFESTE = 64 * MIO        # un manifeste de Colomb fait quelques Ko par millier de photos
_MORCEAU = MIO
_DEJA_COMPRESSES = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".avif"}

# Textes français : identiques à frontend/locales/fr.json, sauvegarde.erreurs
# (vérifié par les tests). L'interface affiche la traduction du motif.
MESSAGES = {
    "pas_un_zip": "Ce fichier n'est pas une sauvegarde de Colomb (ce n'est pas un fichier zip).",
    "pas_colomb": "Ce fichier n'est pas une sauvegarde de Colomb.",
    "vide": "Le fichier envoyé est vide.",
    "format_recent": "Cette sauvegarde a été créée par une version plus récente de Colomb. "
                     "Installez la dernière version de Colomb pour la restaurer.",
    "chemin_interdit": "Sauvegarde refusée : elle contient un fichier au nom non autorisé ({nom}).",
    "chiffre": "Sauvegarde refusée : elle contient un fichier chiffré ({nom}).",
    "compression": "Sauvegarde refusée : elle utilise une compression inconnue ({nom}).",
    "doublon": "Sauvegarde refusée : le fichier {nom} y figure deux fois.",
    "contenu_inattendu": "Sauvegarde refusée : son contenu ne correspond pas à son manifeste ({nom}).",
    "fichier_altere": "Sauvegarde endommagée : le fichier {nom} est abîmé. "
                      "Essayez une autre copie de cette sauvegarde.",
    "base_absente": "Sauvegarde refusée : elle ne contient pas de base de données.",
    "base_endommagee": "Sauvegarde endommagée : sa base de données ne passe pas le contrôle "
                       "d'intégrité ({detail}). Essayez une autre copie.",
    "base_pas_colomb": "Sauvegarde refusée : sa base de données n'est pas celle de Colomb.",
    "base_recente": "Cette sauvegarde vient d'une version plus récente de Colomb (base en version "
                    "{version_base}, cette version de Colomb va jusqu'à la version {version_app}). "
                    "Installez la dernière version de Colomb pour la restaurer.",
    "migration": "Cette sauvegarde vient d'une version précédente de Colomb et n'a pas pu être "
                 "mise à jour ({detail}).",
    "espace_disque": "Espace disque insuffisant : il faut au moins {necessaire_mo} Mo libres, "
                     "il en reste {libre_mo} Mo.",
    "ecriture": "Impossible d'écrire dans le dossier de Colomb ({detail}).",
    "expiree": "Cette vérification a expiré : choisissez de nouveau la sauvegarde.",
    "copie_introuvable": "Cette copie n'existe plus.",
    "occupe": "Colomb est occupé (un téléchargement est peut-être en cours) : réessayez dans un instant.",
    "copie_securite": "Restauration annulée : la copie de sécurité des données actuelles a échoué "
                      "({detail}).",
    "echec": "La restauration a échoué ({detail}). Les données d'avant ont été remises en place : "
             "rien n'est perdu.",
    "echec_grave": "La restauration a échoué et Colomb n'a pas pu remettre les données d'avant "
                   "({detail}). Fermez Colomb puis relancez-le : il terminera la remise en état "
                   "au démarrage.",
}

# Motifs après lesquels les données actuelles sont intactes.
RIEN_MODIFIE = set(MESSAGES) - {"echec", "echec_grave"}


class SauvegardeRefusee(Exception):
    """Sauvegarde ou restauration refusée ; motif et paramètres pour l'interface."""

    def __init__(self, motif: str, **params):
        self.motif, self.params = motif, params
        super().__init__(MESSAGES[motif].format(**params))

    def detail(self) -> dict:
        return {"code": "sauvegarde", "motif": self.motif, "params": self.params,
                "rien_modifie": self.motif in RIEN_MODIFIE, "message": str(self)}


# ── Espace disque ────────────────────────────────────────────────────────────

def _dossier_existant(dossier: Path) -> Path:
    dossier = Path(dossier)
    while not dossier.exists() and dossier.parent != dossier:
        dossier = dossier.parent
    return dossier


def espace_libre(dossier: Path) -> int:
    return shutil.disk_usage(_dossier_existant(dossier)).free


def verifier_espace(dossier: Path, necessaire: int) -> None:
    """Refuse (espace_disque) s'il ne restera pas MARGE_DISQUE après avoir
    écrit « necessaire » octets dans ce dossier."""
    libre = espace_libre(dossier)
    if libre < necessaire + MARGE_DISQUE:
        raise SauvegardeRefusee("espace_disque", necessaire_mo=-(-(necessaire + MARGE_DISQUE) // MIO),
                                libre_mo=libre // MIO)


# ── Noms de fichiers ─────────────────────────────────────────────────────────

_CARACTERES_INTERDITS = set('<>:"|?*\\')
_NOMS_RESERVES = {"con", "prn", "aux", "nul", *(f"com{i}" for i in range(1, 10)),
                  *(f"lpt{i}" for i in range(1, 10))}


def _partie_valide(partie: str) -> bool:
    if partie in ("", ".", "..") or len(partie) > 255:
        return False
    if any(c in _CARACTERES_INTERDITS or ord(c) < 32 for c in partie):
        return False
    if partie[-1] in ". ":
        return False
    return partie.split(".")[0].strip().lower() not in _NOMS_RESERVES


def nom_autorise(nom: str, dossier: bool = False) -> bool:
    """Noms admis dans une sauvegarde : manifeste.json, colomb.db, config.json,
    et uploads/<chemin relatif sans danger>. dossier : entrée de dossier du zip."""
    if dossier:
        nom = nom[:-1] if nom.endswith("/") else nom
        if nom == PHOTOS:
            return True
    elif nom in (MANIFESTE, BASE, CONFIG):
        return True
    parties = nom.split("/")
    return len(parties) >= 2 and parties[0] == PHOTOS and all(_partie_valide(p) for p in parties[1:])


def _nom_affiche(nom: str) -> str:
    nom = "".join(c if ord(c) >= 32 else "?" for c in nom)
    return nom if len(nom) <= 80 else nom[:77] + "…"


# ── Lecture d'une base ───────────────────────────────────────────────────────

def compter_pigeons(fichier: Path) -> Tuple[int, int]:
    """(version de la base, nombre de pigeons), en lecture seule."""
    conn = sqlite3.connect(Path(fichier).resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        existe = conn.execute(
            "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name = 'pigeons'").fetchone()[0]
        pigeons = conn.execute("SELECT count(*) FROM pigeons").fetchone()[0] if existe else 0
    finally:
        conn.close()
    return version, pigeons


def lister_photos(dossier: Path) -> List[Tuple[str, Path]]:
    """(nom dans la sauvegarde, chemin) de chaque photo, liens exclus."""
    dossier = Path(dossier)
    photos = []
    if not dossier.is_dir():
        return photos
    for racine, sous_dossiers, fichiers in os.walk(dossier, followlinks=False):
        sous_dossiers.sort()
        for nom in sorted(fichiers):
            chemin = Path(racine) / nom
            if chemin.is_symlink() or not chemin.is_file():
                continue
            photos.append((f"{PHOTOS}/{chemin.relative_to(dossier).as_posix()}", chemin))
    return photos


# ── Création ─────────────────────────────────────────────────────────────────

@dataclass
class Resume:
    cree_le: str
    version_colomb: str
    version_base: int
    pigeons: int
    photos: int
    config: bool
    taille: int        # taille du fichier de sauvegarde (création) ou décompressée (extraction)


def _date_zip(horodatage: float):
    date = datetime.fromtimestamp(max(horodatage, 315532800))     # le zip commence en 1980
    return date.timetuple()[:6]


def _ajouter(zf: zipfile.ZipFile, nom: str, chemin: Path) -> Dict:
    with open(chemin, "rb") as source:
        infos = os.fstat(source.fileno())
        entree = zipfile.ZipInfo(nom, date_time=_date_zip(infos.st_mtime))
        entree.compress_type = (zipfile.ZIP_STORED if Path(nom).suffix.lower() in _DEJA_COMPRESSES
                                else zipfile.ZIP_DEFLATED)
        entree.external_attr = 0o644 << 16
        empreinte, taille = hashlib.sha256(), 0
        with zf.open(entree, "w", force_zip64=infos.st_size > 1024 * MIO) as cible:
            while morceau := source.read(_MORCEAU):
                empreinte.update(morceau)
                taille += len(morceau)
                cible.write(morceau)
    return {"taille": taille, "sha256": empreinte.hexdigest()}


def _taille(chemin: Path) -> int:
    try:
        return chemin.stat().st_size
    except OSError:
        return 0


def creer(fichier_base: Path, dossier_photos: Path, fichier_config: Path, destination: Path,
          version_colomb: str) -> Resume:
    """Écrit la sauvegarde complète dans destination (qui ne doit pas exister).

    Lève SauvegardeRefusee (espace_disque, ecriture) ; aucun fichier n'est
    alors laissé à moitié écrit."""
    fichier_base, destination = Path(fichier_base), Path(destination)
    fichier_config = Path(fichier_config)
    photos = [(nom, chemin) for nom, chemin in lister_photos(dossier_photos) if nom_autorise(nom)]
    taille_base = _taille(fichier_base) + _taille(Path(f"{fichier_base}-wal"))
    # Copie de la base, puis le fichier (au pire non compressé).
    verifier_espace(destination.parent,
                    2 * taille_base + sum(_taille(c) for _, c in photos) + _taille(fichier_config))
    copie_base = destination.with_name(destination.name + ".colomb.db")
    try:
        copier_base(fichier_base, copie_base)
        version, pigeons = compter_pigeons(copie_base)
        fichiers = {}
        with zipfile.ZipFile(destination, "x", allowZip64=True) as zf:
            fichiers[BASE] = _ajouter(zf, BASE, copie_base)
            if fichier_config.is_file():
                fichiers[CONFIG] = _ajouter(zf, CONFIG, fichier_config)
            for nom, chemin in photos:
                try:
                    fichiers[nom] = _ajouter(zf, nom, chemin)
                except FileNotFoundError:      # photo remplacée entre-temps
                    continue
            resume = Resume(
                cree_le=datetime.now().astimezone().isoformat(timespec="seconds"),
                version_colomb=version_colomb, version_base=version, pigeons=pigeons,
                photos=sum(1 for nom in fichiers if nom.startswith(PHOTOS + "/")),
                config=CONFIG in fichiers, taille=0)
            manifeste = {
                "format": FORMAT, "version_format": VERSION_FORMAT,
                "cree_le": resume.cree_le, "version_colomb": version_colomb,
                "version_base": version, "pigeons": pigeons, "photos": resume.photos,
                "fichiers": fichiers,
            }
            zf.writestr(MANIFESTE, json.dumps(manifeste, ensure_ascii=False, indent=2),
                        compress_type=zipfile.ZIP_DEFLATED)
    except SauvegardeImpossible as exc:
        _effacer(destination)
        raise SauvegardeRefusee("ecriture", detail=str(exc)) from exc
    except OSError as exc:
        _effacer(destination)
        raise SauvegardeRefusee("ecriture", detail=str(exc)) from exc
    except BaseException:
        _effacer(destination)
        raise
    finally:
        _effacer(copie_base)
    resume.taille = destination.stat().st_size
    return resume


def _effacer(fichier: Path) -> None:
    for chemin in (fichier, Path(f"{fichier}-wal"), Path(f"{fichier}-shm"), Path(f"{fichier}-journal")):
        try:
            chemin.unlink(missing_ok=True)
        except OSError:
            pass


# ── Vérification et extraction ───────────────────────────────────────────────

@dataclass
class Contenu:
    dossier: Path
    base: Path
    photos: Path              # dossier uploads extrait (créé même vide, avec colombier/)
    config: Optional[Path]
    manifeste: dict
    taille: int               # taille décompressée

    @property
    def nombre_photos(self) -> int:
        return len(lister_photos(self.photos))


def _sha256_valide(valeur) -> bool:
    return isinstance(valeur, str) and len(valeur) == 64 and all(c in "0123456789abcdef" for c in valeur)


def _lire_manifeste(zf: zipfile.ZipFile, entree: zipfile.ZipInfo) -> dict:
    if entree.file_size > TAILLE_MAX_MANIFESTE:
        raise SauvegardeRefusee("pas_colomb")
    try:
        manifeste = json.loads(zf.read(entree).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, zipfile.BadZipFile, zlib.error, EOFError, OSError):
        raise SauvegardeRefusee("pas_colomb")
    if not isinstance(manifeste, dict) or manifeste.get("format") != FORMAT:
        raise SauvegardeRefusee("pas_colomb")
    version = manifeste.get("version_format")
    if not isinstance(version, int) or isinstance(version, bool) or version < 1:
        raise SauvegardeRefusee("pas_colomb")
    if version > VERSION_FORMAT:
        raise SauvegardeRefusee("format_recent")
    fichiers = manifeste.get("fichiers")
    if not isinstance(fichiers, dict) or not all(
            isinstance(f, dict) and isinstance(f.get("taille"), int) and _sha256_valide(f.get("sha256"))
            for f in fichiers.values()):
        raise SauvegardeRefusee("pas_colomb")
    return manifeste


def _extraire_un(zf: zipfile.ZipFile, entree: zipfile.ZipInfo, cible: Path, empreinte_attendue: str):
    empreinte = hashlib.sha256()
    try:
        with zf.open(entree) as source, open(cible, "xb") as destination:
            while morceau := source.read(_MORCEAU):
                empreinte.update(morceau)
                destination.write(morceau)
    except (zipfile.BadZipFile, zlib.error, EOFError):
        raise SauvegardeRefusee("fichier_altere", nom=_nom_affiche(entree.filename))
    except OSError as exc:
        raise SauvegardeRefusee("ecriture", detail=str(exc)) from exc
    if empreinte.hexdigest() != empreinte_attendue:
        raise SauvegardeRefusee("fichier_altere", nom=_nom_affiche(entree.filename))


def extraire(archive: Path, dossier: Path, reserve: int = 0) -> Contenu:
    """Vérifie la sauvegarde puis l'extrait dans dossier (qui ne doit pas
    exister). reserve : octets à garder libres en plus (copie de sécurité de la
    base actuelle). Ne touche à rien d'autre que dossier. En cas de refus,
    dossier peut rester à moitié rempli : à effacer par l'appelant."""
    archive, dossier = Path(archive), Path(dossier)
    if _taille(archive) == 0:
        raise SauvegardeRefusee("vide")
    try:
        zf = zipfile.ZipFile(archive)
    except (zipfile.BadZipFile, zlib.error, EOFError, ValueError, OSError):
        raise SauvegardeRefusee("pas_un_zip")
    with zf:
        entrees: Dict[str, zipfile.ZipInfo] = {}
        vus = set()
        for entree in zf.infolist():
            nom = entree.filename
            if not nom_autorise(nom, dossier=entree.is_dir()):
                raise SauvegardeRefusee("chemin_interdit", nom=_nom_affiche(nom))
            if stat.S_ISLNK(entree.external_attr >> 16):
                raise SauvegardeRefusee("chemin_interdit", nom=_nom_affiche(nom))
            if entree.flag_bits & 0x1:
                raise SauvegardeRefusee("chiffre", nom=_nom_affiche(nom))
            if entree.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise SauvegardeRefusee("compression", nom=_nom_affiche(nom))
            cle = nom.rstrip("/").lower()
            if cle in vus:
                raise SauvegardeRefusee("doublon", nom=_nom_affiche(nom))
            vus.add(cle)
            if not entree.is_dir():
                entrees[nom] = entree

        if MANIFESTE not in entrees:
            raise SauvegardeRefusee("pas_colomb")
        manifeste = _lire_manifeste(zf, entrees.pop(MANIFESTE))
        fichiers = manifeste["fichiers"]
        differents = sorted(set(fichiers) ^ set(entrees))
        if differents:
            raise SauvegardeRefusee("contenu_inattendu", nom=_nom_affiche(differents[0]))
        for nom, entree in entrees.items():
            if fichiers[nom]["taille"] != entree.file_size:
                raise SauvegardeRefusee("contenu_inattendu", nom=_nom_affiche(nom))
        if BASE not in entrees:
            raise SauvegardeRefusee("base_absente")

        taille = sum(e.file_size for e in entrees.values())
        verifier_espace(dossier, taille + reserve)

        try:
            dossier.mkdir(parents=True)
            (dossier / PHOTOS / "colombier").mkdir(parents=True)
        except OSError as exc:
            raise SauvegardeRefusee("ecriture", detail=str(exc)) from exc
        racine = dossier.resolve()
        ordre = [BASE] + ([CONFIG] if CONFIG in entrees else []) + sorted(
            n for n in entrees if n.startswith(PHOTOS + "/"))
        for nom in ordre:
            cible = dossier.joinpath(*nom.split("/"))
            if not cible.resolve().is_relative_to(racine):          # double sécurité
                raise SauvegardeRefusee("chemin_interdit", nom=_nom_affiche(nom))
            try:
                cible.parent.mkdir(parents=True, exist_ok=True)
            except OSError as exc:
                raise SauvegardeRefusee("ecriture", detail=str(exc)) from exc
            _extraire_un(zf, entrees[nom], cible, fichiers[nom]["sha256"])

    return Contenu(dossier=dossier, base=dossier / BASE, photos=dossier / PHOTOS,
                   config=(dossier / CONFIG) if CONFIG in entrees else None,
                   manifeste=manifeste, taille=taille)
