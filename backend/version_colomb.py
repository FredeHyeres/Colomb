"""Numéro de version de Colomb : une seule source, le fichier VERSION (à côté).

Lu par le serveur (/health, FastAPI, description des sauvegardes), les pages
(via /health), le lanceur et son journal ; plus tard par l'installateur et la
publication, dont le tag vX.Y.Z doit lui être identique. Le fichier est dans
backend/ pour être aussi dans le conteneur Docker (seul backend/ y est monté).
Aucun autre fichier ne doit écrire le numéro en dur (test_version.py).
"""
import re
from pathlib import Path

FICHIER = Path(__file__).with_name("VERSION")
FORMAT = re.compile(r"\d+\.\d+\.\d+")


def lire(fichier: Path = FICHIER) -> str:
    texte = fichier.read_text(encoding="utf-8").strip()
    if not FORMAT.fullmatch(texte):
        raise ValueError(f"{fichier} : numéro de version invalide ({texte!r}), attendu X.Y.Z")
    return texte


VERSION = lire()
