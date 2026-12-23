"""Dossiers des photos et de la configuration (reglages.py).

Docker garde ses chemins (/app/uploads et /data, montés en volumes) ; le mode
bureau range tout dans le dossier de données de l'utilisateur. Le dernier test
démarre la vraie application dans un processus séparé, avec un nom
d'utilisateur Windows contenant des espaces et des accents.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from reglages import Settings, creer_dossiers, dossier_config, dossier_frontend, dossier_photos

BACKEND = Path(__file__).resolve().parents[1]

VARIABLES = (
    "COLOMB_MODE", "COLOMB_DATA_DIR", "DATABASE_URL", "LOCALAPPDATA", "UPLOAD_DIR", "CONFIG_DIR",
    "FRONTEND_DIR", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST", "POSTGRES_PORT",
)


@pytest.fixture
def env(monkeypatch):
    for nom in VARIABLES:
        monkeypatch.delenv(nom, raising=False)

    def definir(**valeurs):
        for nom, valeur in valeurs.items():
            monkeypatch.setenv(nom, str(valeur))
    return definir


def lire():
    return Settings(_env_file=None)


def test_docker_garde_ses_chemins(env):
    env(COLOMB_MODE="docker")
    assert dossier_photos(lire()) == Path("/app/uploads")
    assert dossier_config(lire()) == Path("/data")


def test_bureau_range_tout_dans_le_dossier_de_donnees(env, tmp_path):
    env(COLOMB_MODE="bureau", LOCALAPPDATA=tmp_path)
    assert dossier_photos(lire()) == tmp_path / "Colomb" / "uploads"
    assert dossier_config(lire()) == tmp_path / "Colomb"


def test_docker_upload_dir_config_dir_et_frontend_dir_ont_priorite(env, tmp_path):
    env(COLOMB_MODE="docker", UPLOAD_DIR=tmp_path / "photos", CONFIG_DIR=tmp_path / "conf",
        FRONTEND_DIR=tmp_path / "pages")
    assert dossier_photos(lire()) == tmp_path / "photos"
    assert dossier_config(lire()) == tmp_path / "conf"
    assert dossier_frontend(lire()) == tmp_path / "pages"


def test_docker_sans_frontend_dir_ne_sert_pas_les_pages(env):
    env(COLOMB_MODE="docker")
    assert dossier_frontend(lire()) is None


def test_bureau_ignore_upload_dir_config_dir_et_frontend_dir(env, tmp_path):
    """Noms trop génériques : seule COLOMB_DATA_DIR déplace les données."""
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=tmp_path / "donnees",
        UPLOAD_DIR=tmp_path / "photos", CONFIG_DIR=tmp_path / "conf", FRONTEND_DIR=tmp_path / "pages")
    assert dossier_photos(lire()) == tmp_path / "donnees" / "uploads"
    assert dossier_config(lire()) == tmp_path / "donnees"
    depot = Path(__file__).resolve().parents[2] / "frontend"
    assert dossier_frontend(lire()) == (depot if depot.is_dir() else None)


def test_bureau_ignore_aussi_le_fichier_env(env, tmp_path, monkeypatch):
    """Un .env de développement dans le dossier courant ne déplace rien non plus."""
    (tmp_path / ".env").write_text(f"UPLOAD_DIR={tmp_path / 'photos'}\nCONFIG_DIR={tmp_path / 'conf'}\n"
                                   f"FRONTEND_DIR={tmp_path / 'pages'}\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=tmp_path / "donnees")
    s = Settings()
    assert s.upload_dir == str(tmp_path / "photos")      # bien lu…
    assert dossier_photos(s) == tmp_path / "donnees" / "uploads"   # … mais ignoré
    assert dossier_config(s) == tmp_path / "donnees"


def test_creer_dossiers(env, tmp_path):
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=tmp_path / "Mes données")
    creer_dossiers(lire())
    creer_dossiers(lire())   # sans erreur s'ils existent déjà
    assert (tmp_path / "Mes données" / "uploads" / "colombier").is_dir()


SCRIPT = r'''
import json, sys
from fastapi.testclient import TestClient

import config_manager, database, main, reglages

PNG = bytes.fromhex("89504e470d0a1a0a0000000d4948445200000001000000010806000000"
                    "1f15c4890000000d49444154789c6360000002000154a24f5d0000000049454e44ae426082")

with TestClient(main.app, base_url="http://127.0.0.1:8770") as client:
    # L'assistant ne charge le catalogue que si la base n'a encore aucun pigeon.
    setup = client.post("/api/config/setup", json={"lang": "fr", "nom": "Lefèvre", "prenom": "Jean-François"})
    pigeon = client.post("/api/pigeons/", json={
        "matricule": "BE-2024-1234567", "annee_naissance": 2024, "sexe": "male"}).json()
    photo = client.post(f"/api/pigeons/{pigeon['id']}/photo",
                        files={"file": ("été.png", PNG, "image/png")}).json()["photo"]
    colombier = client.post("/api/eleveur/photo",
                            files={"file": ("colombier.png", PNG, "image/png")}).json()["photo_colombier"]
    resultat = {
        "base": database.engine.url.database,
        "photos": str(reglages.dossier_photos(reglages.settings)),
        "config": str(config_manager.CONFIG_PATH),
        "photo": photo,
        "photo_servie": client.get(photo).content == PNG,
        "colombier": colombier,
        "colombier_servi": client.get(colombier).content == PNG,
        "setup": setup.status_code,
        "ingredients": len(client.get("/api/sport/nutrition/ingredients").json()),
    }
database.engine.sync_engine.dispose()
print("RESULTAT=" + json.dumps(resultat))
'''


def test_application_demarre_avec_un_nom_d_utilisateur_accentue(tmp_path):
    """Mode bureau, aucun dossier existant, profil « Jean-François Lefèvre » :
    l'application démarre, crée ses dossiers, enregistre et sert les photos,
    et écrit config.json au bon endroit."""
    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    env = {k: v for k, v in os.environ.items() if k not in VARIABLES}
    env.update(COLOMB_MODE="bureau", LOCALAPPDATA=str(local), PYTHONPATH=str(BACKEND),
               PYTHONIOENCODING="utf-8")
    sortie = subprocess.run([sys.executable, "-c", SCRIPT], cwd=tmp_path, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=120)
    lignes = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert sortie.returncode == 0 and lignes, sortie.stdout[-2000:] + sortie.stderr[-4000:]
    r = json.loads(lignes[0][len("RESULTAT="):])

    donnees = local / "Colomb"
    assert Path(r["base"]) == donnees / "colomb.db" and (donnees / "colomb.db").is_file()
    assert Path(r["photos"]) == donnees / "uploads"
    assert r["photo"].startswith("/uploads/") and r["photo_servie"]
    assert (donnees / "uploads" / Path(r["photo"]).name).is_file()
    assert r["colombier"] == "/uploads/colombier/colombier.png" and r["colombier_servi"]
    assert (donnees / "uploads" / "colombier" / "colombier.png").is_file()
    assert r["setup"] == 200 and r["ingredients"] == 14
    assert Path(r["config"]) == donnees / "config.json"
    config = json.loads((donnees / "config.json").read_text(encoding="utf-8"))
    assert config["lang"] == "fr"
