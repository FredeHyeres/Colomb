"""copies_auto.py — Copie automatique quotidienne de la base (mode bureau).

Au démarrage, une fois par jour, Colomb copie la base dans le dossier
« sauvegardes » (API de sauvegarde de SQLite : cohérente, base seule, sans les
photos) : colomb-AAAAMMJJ-HHMMSS-quotidienne.db. Les 7 copies quotidiennes
les plus récentes sont gardées ; seules les copies quotidiennes plus anciennes
sont supprimées, jamais les autres copies (avant mise à jour, avant remise à
zéro, avant restauration) ni les sauvegardes complètes.

Si la copie échoue (disque plein, dossier protégé…), Colomb démarre quand
même : un avertissement est affiché dans la fenêtre et dans « Mon Élevage ».

Ces copies sont sur le même disque que Colomb : elles protègent d'une erreur
de manipulation, pas d'une panne de l'ordinateur. Elles ne remplacent pas une
sauvegarde complète copiée sur une clé USB.
"""
import re
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import List, Optional

from sauvegarde_sqlite import SauvegardeImpossible, dossier_sauvegardes, sauvegarder

MOTIF = "quotidienne"
A_GARDER = 7

_NOM_COPIE = re.compile(r"^colomb-(\d{8})-(\d{6})-(.+?)(?:-\d+)?\.db$")


@dataclass
class EtatCopieDuJour:
    statut: str                      # faite, deja_faite, echec, aucune
    fichier: Optional[Path] = None
    erreur: Optional[str] = None     # pour l'utilisateur
    resume: Optional[str] = None     # pour le journal : type et codes, sans message


ETAT = EtatCopieDuJour("aucune")


def _quotidiennes(dossier: Path) -> List[Path]:
    if not dossier.is_dir():
        return []
    return sorted(f for f in dossier.iterdir()
                  if f.is_file() and (m := _NOM_COPIE.match(f.name)) and m.group(3) == MOTIF)


def faire_tourner(dossier: Path, a_garder: int = A_GARDER) -> List[Path]:
    """Supprime les copies quotidiennes au-delà des a_garder plus récentes."""
    supprimees = []
    for fichier in _quotidiennes(dossier)[:-a_garder]:
        try:
            fichier.unlink()
            supprimees.append(fichier)
        except OSError:
            pass
    return supprimees


def copie_du_jour(fichier_base, aujourd_hui: Optional[date] = None) -> EtatCopieDuJour:
    """Fait la copie du jour si elle n'existe pas encore. N'échoue jamais :
    renvoie un état « echec » avec le message."""
    global ETAT
    fichier_base = Path(fichier_base)
    dossier = dossier_sauvegardes(fichier_base)
    jour = (aujourd_hui or date.today()).strftime("%Y%m%d")
    try:
        if any(f.name.startswith(f"colomb-{jour}-") for f in _quotidiennes(dossier)):
            ETAT = EtatCopieDuJour("deja_faite")
            return ETAT
        fichier = sauvegarder(fichier_base, MOTIF)
    except (SauvegardeImpossible, OSError, sqlite3.Error) as exc:
        import journal
        ETAT = EtatCopieDuJour("echec", erreur=str(exc), resume=journal.resume(exc))
        return ETAT
    faire_tourner(dossier)
    ETAT = EtatCopieDuJour("faite", fichier=fichier)
    return ETAT


def message_echec(etat: EtatCopieDuJour) -> str:
    return (
        "⚠️  La copie automatique de la base n'a pas pu être faite aujourd'hui :\n"
        f"    {etat.erreur}\n"
        "    Colomb démarre quand même. Vérifiez qu'il reste de la place sur le disque,\n"
        "    et faites une sauvegarde complète (Mon Élevage > Sauvegarde)."
    )


# ── Liste des copies, pour les restaurer depuis l'interface ──────────────────

def type_copie(motif: str) -> str:
    if motif == MOTIF:
        return "quotidienne"
    if motif.startswith("avant-migration"):
        return "avant_migration"
    if motif == "avant-reset":
        return "avant_reset"
    return "autre"


def nom_de_copie_valide(nom: str) -> bool:
    return bool(_NOM_COPIE.match(nom)) and "/" not in nom and "\\" not in nom


def lister(dossier: Path, version_app: int) -> List[dict]:
    """Copies de la base (fichiers colomb-*.db du dossier), les plus récentes
    d'abord : date, type, nombre de pigeons, restaurable ou non."""
    copies = []
    if not Path(dossier).is_dir():
        return copies
    for fichier in Path(dossier).iterdir():
        m = _NOM_COPIE.match(fichier.name)
        if not m or not fichier.is_file():
            continue
        quand = datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")
        copie = {"nom": fichier.name, "date": quand.isoformat(), "type": type_copie(m.group(3)),
                 "taille": fichier.stat().st_size, "pigeons": None, "etat": "ok"}
        try:
            conn = sqlite3.connect(fichier.resolve().as_uri() + "?mode=ro", uri=True, timeout=5)
            try:
                version = conn.execute("PRAGMA user_version").fetchone()[0]
                copie["pigeons"] = conn.execute("SELECT count(*) FROM pigeons").fetchone()[0]
            finally:
                conn.close()
            if version > version_app:
                copie["etat"] = "trop_recente"
        except sqlite3.Error:
            copie["etat"] = "illisible"
        copies.append(copie)
    return sorted(copies, key=lambda c: (c["date"], c["nom"]), reverse=True)
