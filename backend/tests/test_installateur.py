"""Dossier installable (installateur/) : mêmes versions partout, tout figé
avec empreintes, rien de ce qui ne sert qu'à Docker ou aux tests chez
l'utilisateur. La construction elle-même : installateur/construire.py
(--essai lance toute la suite avec le Python embarqué).
"""
import ast
import importlib.util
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


def test_meme_python_partout():
    construire = (INSTALLATEUR / "construire.py").read_text(encoding="utf-8")
    version = re.search(r'^PYTHON_VERSION = "(\d+\.\d+\.\d+)"$', construire, re.M)[1]
    assert re.search(r'^PYTHON_SHA256 = "[0-9a-f]{64}"$', construire, re.M)
    dockerfile = next(BACKEND.glob("[Dd]ockerfile")).read_text(encoding="utf-8")
    assert f"FROM python:{version}-slim" in dockerfile
    assert f"Python {version}" in (BACKEND / "requirements.txt").read_text(encoding="utf-8")
    mineure = ".".join(version.split(".")[:2])
    assert f'"--python-version", "{mineure}"' in construire
    assert f'"--python-version", "{mineure}"' in (INSTALLATEUR / "figer.py").read_text(encoding="utf-8")
    assert f"py -{mineure} -m venv .venv" in (DEPOT / "README.md").read_text(encoding="utf-8")


def test_rien_de_docker_ni_des_tests_dans_le_dossier():
    construire = (INSTALLATEUR / "construire.py").read_text(encoding="utf-8")
    for exclu in ("backend/tests/", "backend/alembic/", "backend/uploads/", "backend/requirements.txt", "backend/.env"):
        assert f'"{exclu}"' in construire
    # Chemins du Python embarqué : les siens seulement, sans « import site »
    # (qui ajouterait les paquets « pip install --user » de l'utilisateur).
    assert '"python314.zip\\n.\\n..\\\\backend\\nLib\\\\site-packages\\n"' in construire
    assert "import site" not in construire.split("python314._pth")[1].split("\n")[0]


def charger_construire():
    spec = importlib.util.spec_from_file_location("construire", INSTALLATEUR / "construire.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def noms_importes(fichier):
    """Modules importés par un fichier, et chaînes qui ressemblent à un nom
    de module (imports dynamiques : importlib, SEED_MODULES…)."""
    noms = set()
    for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(noeud, ast.Import):
            noms |= {a.name.split(".")[0] for a in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            noms.add(noeud.module.split(".")[0])
        elif isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
            noms.add(noeud.value)
    return noms


def test_scripts_retires_que_rien_n_importe():
    """Les scripts ponctuels retirés du dossier installable : aucun module qui y
    reste ne les importe, même par leur nom en chaîne."""
    exclus = charger_construire().EXCLUS
    retires = {Path(e).stem for e in exclus if e.startswith("backend/") and e.endswith(".py")}
    assert {"seed", "seed_sport", "seed_nutrition", "seed_nutrition_v2", "verify_seed", "check_structure",
            "migrate_ingredient_nutrition", "migrate_plan_days_to_text"} <= retires
    for fichier in BACKEND.rglob("*.py"):
        relatif = fichier.relative_to(DEPOT).as_posix()
        if "__pycache__" in fichier.parts or relatif.startswith(exclus):
            continue
        assert not noms_importes(fichier) & retires, relatif
    for indispensable in ("colomb_bureau.py", "main.py", "seed_outils.py", "seed_fr.py", "migrate_statut_ancetre.py"):
        assert not f"backend/{indispensable}".startswith(exclus), indispensable
