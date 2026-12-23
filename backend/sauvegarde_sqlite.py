"""sauvegarde_sqlite.py — Copie de sauvegarde de la base SQLite (mode bureau).

Passe par l'API de sauvegarde de SQLite, jamais par une simple copie de
colomb.db : en mode WAL, les dernières écritures peuvent encore se trouver
dans colomb.db-wal, et une copie de fichier prise pendant que Colomb tourne
peut être incomplète ou incohérente. L'API de sauvegarde lit la base comme une
connexion ordinaire (WAL compris) et produit un fichier unique et cohérent,
même si l'application est ouverte.

Les copies vont dans le sous-dossier « sauvegardes » à côté de la base :
colomb-AAAAMMJJ-HHMMSS-<motif>.db. Rien n'est jamais supprimé automatiquement.
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Optional

DOSSIER = "sauvegardes"


class SauvegardeImpossible(RuntimeError):
    pass


def dossier_sauvegardes(fichier_base) -> Path:
    return Path(fichier_base).parent / DOSSIER


def _cible_libre(dossier: Path, motif: str) -> Path:
    horodatage = datetime.now().strftime("%Y%m%d-%H%M%S")
    cible = dossier / f"colomb-{horodatage}-{motif}.db"
    n = 2
    while cible.exists():
        cible = dossier / f"colomb-{horodatage}-{motif}-{n}.db"
        n += 1
    return cible


def sauvegarder(fichier_base, motif: str, dossier: Optional[Path] = None) -> Path:
    """Copie la base dans un nouveau fichier et renvoie son chemin.

    Lève SauvegardeImpossible si la base n'existe pas ou si la copie relue
    n'est pas intègre (PRAGMA quick_check). Dans ce cas, aucune copie n'est
    laissée à moitié écrite.
    """
    fichier_base = Path(fichier_base)
    if not fichier_base.is_file():
        raise SauvegardeImpossible(f"Base introuvable : {fichier_base}")
    dossier = Path(dossier) if dossier else dossier_sauvegardes(fichier_base)
    try:
        dossier.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise SauvegardeImpossible(f"Dossier des sauvegardes impossible à créer ({dossier}) : {exc}") from exc
    cible = _cible_libre(dossier, motif)
    copier_base(fichier_base, cible)
    return cible


def copier_base(fichier_base, cible) -> None:
    """Copie la base dans le fichier cible (qui ne doit pas exister) par l'API
    de sauvegarde de SQLite, puis relit la copie (PRAGMA quick_check).

    La copie quitte le mode WAL : elle tient en un seul fichier, que l'on peut
    déplacer ou copier sans ses fichiers -wal et -shm. Lève
    SauvegardeImpossible ; aucune copie n'est alors laissée à moitié écrite."""
    fichier_base, cible = Path(fichier_base), Path(cible)
    if not fichier_base.is_file():
        raise SauvegardeImpossible(f"Base introuvable : {fichier_base}")
    try:
        source = sqlite3.connect(str(fichier_base), timeout=30)
    except sqlite3.Error as exc:
        raise SauvegardeImpossible(f"Sauvegarde de {fichier_base} impossible : {exc}") from exc
    try:
        destination = sqlite3.connect(str(cible))
        try:
            source.backup(destination)
            destination.execute("PRAGMA journal_mode = DELETE")
            verification = destination.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            destination.close()
    except Exception as exc:
        _effacer_copie(cible)
        raise SauvegardeImpossible(f"Sauvegarde de {fichier_base} impossible : {exc}") from exc
    finally:
        source.close()

    if verification != "ok":
        _effacer_copie(cible)
        raise SauvegardeImpossible(f"Copie de sauvegarde non intègre : {verification}")


def _effacer_copie(cible: Path) -> None:
    for fichier in (cible, Path(f"{cible}-wal"), Path(f"{cible}-shm"), Path(f"{cible}-journal")):
        try:
            fichier.unlink(missing_ok=True)
        except OSError:
            pass
