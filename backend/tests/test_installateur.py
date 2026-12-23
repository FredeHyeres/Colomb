"""Dossier installable (installateur/) : mêmes versions partout, tout figé
avec empreintes, rien de ce qui ne sert qu'à Docker ou aux tests chez
l'utilisateur.
"""
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
DEPOT = BACKEND.parent
INSTALLATEUR = DEPOT / "installateur"
pytestmark = pytest.mark.skipif(not INSTALLATEUR.is_dir(), reason="dossier installateur/ absent (conteneur, dossier installé)")

PIN = re.compile(r"^(?P<nom>[A-Za-z0-9_.-]+)(\[[^\]]+\])?==(?P<version>\S+)")
VERROU = re.compile(r"^(?P<nom>[a-z0-9-]+)==(?P<version>\S+) --hash=sha256:[0-9a-f]{64}$")
JAMAIS_CHEZ_L_UTILISATEUR = {"asyncpg", "psycopg2", "psycopg2-binary", "alembic", "pytest", "httpx", "httpx2"}


def normaliser(nom):
    return re.sub(r"[-_.]+", "-", nom).lower()


def versions(fichier, motif=PIN):
    resultat = {}
    for ligne in Path(fichier).read_text(encoding="utf-8").splitlines():
        ligne = ligne.split("#")[0].strip() if motif is PIN else ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        m = motif.match(ligne)
        assert m, f"{Path(fichier).name} : ligne inattendue « {ligne} »"
        resultat[normaliser(m["nom"])] = m["version"]
    return resultat


def test_memes_versions_que_requirements():
    developpement = versions(BACKEND / "requirements.txt")
    for entree in ("dependances-bureau.in", "dependances-essai.in"):
        for nom, version in versions(INSTALLATEUR / entree).items():
            assert developpement.get(nom) == version, (entree, nom, version, developpement.get(nom))


def test_tout_est_fige_avec_empreintes():
    bureau = versions(INSTALLATEUR / "dependances-bureau.txt", VERROU)
    essai = versions(INSTALLATEUR / "dependances-essai.txt", VERROU)
    for entree, verrou in (("dependances-bureau.in", bureau), ("dependances-essai.in", essai)):
        for nom, version in versions(INSTALLATEUR / entree).items():
            assert verrou.get(nom) == version, (entree, nom)
    assert not set(bureau) & set(essai)                       # les tests ne remplacent rien
    assert not set(bureau) & JAMAIS_CHEZ_L_UTILISATEUR
    assert {"pytest", "httpx2"} <= set(essai)

