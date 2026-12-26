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

Aucune donnée personnelle : ni contenu des requêtes, ni noms, ni coordonnées,
ni matricules. Le message d'une erreur peut en contenir : une erreur
SQLAlchemy recopie les paramètres de la requête, PostgreSQL cite la valeur
refusée (« Key (matricule)=(…) »), un pigeon s'affiche avec son matricule
(<Pigeon BE-…>), int('…') cite ce qu'il n'a pas pu lire. Dans le journal, une
erreur garde donc sa trace (fichiers, lignes, fonctions), son type et ses
codes (SQLITE_CONSTRAINT_UNIQUE, 23505…), mais pas son message : seulement
pour les erreurs dont le message ne vient que du code (_MESSAGES_SURS) et
pour les erreurs du système (code et nom du fichier, sans son dossier). Même
chose pour une erreur passée en paramètre d'un message, et pour les
avertissements (sauf ceux d'obsolescence, qui parlent du code). Le dossier
de l'utilisateur est remplacé par %USERPROFILE% dans tout le journal. Le
journal n'est jamais mis dans une sauvegarde (archive_colomb.py n'y prend
que la base, les photos et les réglages).

Si le dossier de données n'est pas accessible, le journal va dans
%TEMP%\\Colomb\\journaux ; s'il ne peut aller nulle part, Colomb démarre quand
même, sans journal.

Docker : rien de tout cela (journal de Docker, comme avant).
"""
import faulthandler
import logging
import logging.handlers
import os
import re
import sys
import tempfile
import threading
import traceback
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


# ── Erreurs sans données saisies ─────────────────────────────────────────────

# Erreurs dont le message ne vient que du code de Colomb ou de Python (noms
# de types, d'attributs, de modules), jamais de ce que l'utilisateur a saisi.
_MESSAGES_SURS = (AttributeError, NameError, ImportError, IndexError, TypeError, ZeroDivisionError,
                  RecursionError, NotImplementedError, MemoryError, UnicodeError)
# Codes d'erreur à garder (énumérations, jamais des valeurs saisies) :
# motif et code des erreurs de Colomb, SQLSTATE de PostgreSQL, nom de
# l'erreur SQLite, code de SQLAlchemy, statut HTTP.
_PRECISIONS = ("motif", "code", "sqlstate", "pgcode", "sqlite_errorname", "status_code")
_CODE = re.compile(r"[A-Za-z0-9_]{1,40}")        # sans tiret : rien d'un matricule ni d'un e-mail
MASQUE = "message masqué"


def _nom(exc: BaseException) -> str:
    type_ = type(exc)
    return type_.__qualname__ if type_.__module__ == "builtins" else f"{type_.__module__}.{type_.__qualname__}"


def _precisions(exc: BaseException) -> list:
    morceaux = []
    for attribut in _PRECISIONS:
        try:
            valeur = getattr(exc, attribut, None)
        except Exception:
            continue
        if isinstance(valeur, int) and not isinstance(valeur, bool):
            morceaux.append(f"{attribut} {valeur}")
        elif isinstance(valeur, str) and _CODE.fullmatch(valeur):
            morceaux.append(f"{attribut} {valeur}")
    return morceaux


def resume(exc: BaseException) -> str:
    """Type d'une erreur et ses codes ; son message seulement s'il ne peut
    pas contenir de données saisies (voir en tête du fichier)."""
    nom = _nom(exc)
    try:
        if isinstance(exc, OSError):
            code = (f"WinError {exc.winerror}" if getattr(exc, "winerror", None)
                    else f"Errno {exc.errno}" if exc.errno is not None else None)
            texte = f"[{code}] {exc.strerror}" if code and exc.strerror else f"[{MASQUE}]"
            fichiers = [Path(str(f)).name for f in (exc.filename, exc.filename2) if f not in (None, "")]
            return f"{nom}: {texte}" + (f" ({', '.join(fichiers)})" if fichiers else "")
        if isinstance(exc, _MESSAGES_SURS):
            message = str(exc)
            return f"{nom}: {message}" if message else nom
    except Exception:
        pass
    precisions = _precisions(exc)
    origine = getattr(exc, "orig", None)               # erreur SQLAlchemy : celle du pilote
    if isinstance(origine, BaseException):
        precisions.insert(0, " ".join([_nom(origine)] + _precisions(origine)))
    return f"{nom}: [{MASQUE}]" + (f" ({', '.join(precisions)})" if precisions else "")


_CAUSE = "L'erreur ci-dessus a directement causé la suivante :"
_PENDANT = "Pendant le traitement de l'erreur ci-dessus, une autre erreur s'est produite :"


def trace(exc_info) -> str:
    """Comme traceback.format_exception (erreurs enchaînées et groupes
    compris), avec resume() à la place du message de chaque erreur."""
    exc = exc_info[1] if isinstance(exc_info, tuple) else exc_info
    return "".join(_lignes(exc, set())).rstrip("\n") if exc is not None else ""


def _lignes(exc: BaseException, vues: set) -> list:
    chaine = []                                   # de la plus récente à la plus ancienne
    while exc is not None and id(exc) not in vues:
        vues.add(id(exc))
        chaine.append(exc)
        exc = exc.__cause__ if exc.__cause__ is not None else (
            None if exc.__suppress_context__ else exc.__context__)
    lignes = []
    for rang, erreur in enumerate(reversed(chaine)):
        if rang:
            lignes.append(f"\n{_CAUSE if erreur.__cause__ is not None else _PENDANT}\n\n")
        lignes.append("Traceback (most recent call last):\n")
        lignes.extend(traceback.format_tb(erreur.__traceback__))
        lignes.append(resume(erreur) + "\n")
        if isinstance(erreur, BaseExceptionGroup):
            for numero, sous in enumerate(erreur.exceptions, 1):
                lignes.append(f"+---------------- {numero} ----------------\n")
                texte = "".join(_lignes(sous, vues)).rstrip("\n")
                lignes.extend(f"| {ligne}\n" for ligne in texte.split("\n"))
    return lignes


_AVERTISSEMENT = re.compile(r"^(?P<lieu>.*?:\d+): (?P<categorie>\w+): ", re.S)


def _avertissement(texte: str) -> str:
    """Avertissement de Python (logging.captureWarnings) : lieu et catégorie ;
    le message seulement pour l'obsolescence (il parle du code)."""
    m = _AVERTISSEMENT.match(texte)
    if m is None:
        return f"Avertissement ({MASQUE})"
    if m["categorie"].endswith("DeprecationWarning") or m["categorie"] == "FutureWarning":
        return texte.rstrip()
    return f"{m['lieu']}: {m['categorie']} ({MASQUE})"


def _sans_donnees(record: logging.LogRecord) -> logging.LogRecord:
    """Copie de l'enregistrement, sans message d'erreur ni d'avertissement."""
    copie = logging.makeLogRecord(record.__dict__)
    # Trace déjà mise en forme (avec les messages) par un autre gestionnaire : refaite.
    copie.exc_text = None
    if record.name == "py.warnings":
        copie.msg, copie.args = _avertissement(record.getMessage()), None
        return copie
    if isinstance(record.msg, BaseException):
        copie.msg = resume(record.msg)
    if isinstance(record.args, tuple):
        copie.args = tuple(resume(a) if isinstance(a, BaseException) else a for a in record.args)
    elif isinstance(record.args, dict):
        copie.args = {k: resume(v) if isinstance(v, BaseException) else v for k, v in record.args.items()}
    return copie


class _FormatFichier(logging.Formatter):
    def format(self, record):
        return masquer(super().format(_sans_donnees(record)))

    def formatException(self, exc_info):
        return trace(exc_info)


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
