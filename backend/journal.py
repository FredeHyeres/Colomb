"""journal.py — Journal de Colomb en mode bureau.

Fichier : <dossier de données>\\journaux\\colomb.log (%LOCALAPPDATA%\\Colomb\\
journaux\\colomb.log par défaut). Sans fenêtre noire, c'est là que l'on retrouve
ce qui s'est passé :
- démarrage et arrêt : version de Colomb, de Python et de Windows, port ;
- base créée ou mise à jour, restauration interrompue réparée, copie du jour,
  sauvegardes, restaurations et copies d'avant restauration (début, fin,
  résultat) ;
- avertissements, et erreurs avec leur trace complète (jamais montrée à
  l'utilisateur), y compris celles d'un fil d'exécution ou d'une requête.
Au plus cinq fichiers de 1 Mo : colomb.log, puis colomb.log.1 à .4 (les plus
anciens sont effacés). Un plantage brutal de Python (faulthandler) est noté
dans plantage.log, à côté.

Aucune donnée personnelle : ni contenu des requêtes, ni noms, ni coordonnées.
Le dossier de l'utilisateur est remplacé par %USERPROFILE% dans tout le
journal. Le journal n'est jamais mis dans une sauvegarde (archive_colomb.py
n'y prend que la base, les photos et les réglages).

Si le dossier de données n'est pas accessible, le journal va dans
%TEMP%\\Colomb\\journaux ; s'il ne peut aller nulle part, Colomb démarre quand
même, sans journal.

Docker : rien de tout cela (journal de Docker, comme avant).
"""
import faulthandler
import logging
import logging.handlers
import os
import sys
import tempfile
import threading
from pathlib import Path
from typing import Optional

DOSSIER = "journaux"
FICHIER = "colomb.log"
PLANTAGE = "plantage.log"
TAILLE_MAX = 1_000_000
ANCIENS = 4
FORMAT = "%(asctime)s %(levelname)-8s %(name)s : %(message)s"

# Messages du lanceur : déjà affichés dans la fenêtre (print) ; seulement
# écrits dans le fichier.
LANCEUR = "colomb.lanceur"

_ETAT = {"dossier": None, "plantage": None, "gestionnaires": []}


def _profil() -> Optional[str]:
    profil = os.environ.get("USERPROFILE") or os.environ.get("HOME")
    return profil.rstrip("\\/") if profil else None


def masquer(texte: str) -> str:
    """Remplace le dossier de l'utilisateur (qui contient son nom) par %USERPROFILE%."""
    profil = _profil()
    if not profil or len(profil) < 4:
        return texte
    resultat, minuscule, cible = [], texte.lower(), profil.lower()
    debut = 0
    while True:
        i = minuscule.find(cible, debut)
        if i < 0:
            resultat.append(texte[debut:])
            return "".join(resultat)
        resultat.append(texte[debut:i])
        resultat.append("%USERPROFILE%")
        debut = i + len(cible)


class _FormatFichier(logging.Formatter):
    def format(self, record):
        return masquer(super().format(record))


class _FormatConsole(logging.Formatter):
    """Fenêtre de Colomb.bat : avertissements et erreurs, sans trace Python."""

    def format(self, record):
        copie = logging.makeLogRecord(record.__dict__)
        copie.exc_info = copie.exc_text = copie.stack_info = None
        return super().format(copie)


def dossier() -> Optional[Path]:
    """Dossier du journal, ou None s'il n'y en a pas."""
    return _ETAT["dossier"]


def fichier() -> Optional[Path]:
    return _ETAT["dossier"] / FICHIER if _ETAT["dossier"] else None


def _ouvrir(candidat: Path) -> logging.Handler:
    candidat.mkdir(parents=True, exist_ok=True)
    gestionnaire = logging.handlers.RotatingFileHandler(
        candidat / FICHIER, maxBytes=TAILLE_MAX, backupCount=ANCIENS, encoding="utf-8")
    gestionnaire.setFormatter(_FormatFichier(FORMAT))
    return gestionnaire


def configurer(dossier_donnees: Path, console: bool) -> Optional[Path]:
    """Installe le journal (une seule fois). Renvoie son dossier, ou None.
    Ne lève jamais d'exception."""
    if _ETAT["gestionnaires"]:
        return _ETAT["dossier"]
    racine = logging.getLogger()
    racine.setLevel(logging.INFO)
    # Fichier momentanément inaccessible (autre Colomb qui le fait tourner,
    # antivirus) : la ligne est perdue, sans message ni trace à l'écran.
    logging.raiseExceptions = False

    for candidat in (Path(dossier_donnees) / DOSSIER, Path(tempfile.gettempdir()) / "Colomb" / DOSSIER):
        try:
            gestionnaire = _ouvrir(candidat)
        except OSError:
            continue
        racine.addHandler(gestionnaire)
        _ETAT["gestionnaires"].append(gestionnaire)
        _ETAT["dossier"] = candidat
        try:
            _ETAT["plantage"] = open(candidat / PLANTAGE, "a", encoding="utf-8")
            faulthandler.enable(file=_ETAT["plantage"], all_threads=True)
        except OSError:
            pass
        break

    if console and sys.stderr is not None:
        ecran = logging.StreamHandler(sys.stderr)
        ecran.setLevel(logging.WARNING)
        ecran.setFormatter(_FormatConsole("%(levelname)s : %(message)s"))
        ecran.addFilter(lambda record: not record.name.startswith(LANCEUR))
        racine.addHandler(ecran)
        _ETAT["gestionnaires"].append(ecran)

    # Moins de bruit : seuls les avertissements du serveur web et des
    # bibliothèques ; les requêtes elles-mêmes ne sont pas notées.
    for nom in ("uvicorn", "uvicorn.error", "sqlalchemy", "aiosqlite", "PIL", "multipart"):
        logging.getLogger(nom).setLevel(logging.WARNING)
    logging.getLogger("uvicorn.access").disabled = True
    logging.captureWarnings(True)

    sys.excepthook = _exception_non_geree
    threading.excepthook = _exception_fil
    return _ETAT["dossier"]


def _exception_non_geree(type_, valeur, trace):
    if issubclass(type_, KeyboardInterrupt):
        sys.__excepthook__(type_, valeur, trace)
        return
    logging.getLogger("colomb").critical("Erreur non gérée", exc_info=(type_, valeur, trace))
    if sys.stderr is not None:
        sys.__excepthook__(type_, valeur, trace)


def _exception_fil(args):
    if args.exc_type is SystemExit:
        return
    nom = args.thread.name if args.thread is not None else "?"
    logging.getLogger("colomb").error("Erreur non gérée dans le fil %s", nom,
                                      exc_info=(args.exc_type, args.exc_value, args.exc_traceback))


def fermer() -> None:
    """Fin du programme : vide et ferme les fichiers du journal."""
    racine = logging.getLogger()
    for gestionnaire in _ETAT["gestionnaires"]:
        racine.removeHandler(gestionnaire)
        gestionnaire.close()
    _ETAT["gestionnaires"].clear()
    if _ETAT["plantage"] is not None:
        try:
            faulthandler.disable()
            _ETAT["plantage"].close()
        except OSError:
            pass
        _ETAT["plantage"] = None
