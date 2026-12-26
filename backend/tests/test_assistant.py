"""Assistant de premier lancement (POST /api/config/setup).

Chaque scénario démarre la vraie application dans un processus séparé, sur un
dossier de données neuf (mode bureau) : config_manager calcule le chemin de
config.json à l'import.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
VARIABLES = (
    "COLOMB_MODE", "COLOMB_DATA_DIR", "DATABASE_URL", "LOCALAPPDATA", "UPLOAD_DIR", "CONFIG_DIR",
    "FRONTEND_DIR", "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST", "POSTGRES_PORT",
)

SAISIE = {
    "lang": "nl",
    "nom": "Lefèvre",
    "prenom": "Jean-François",
    "nom_colombier": "Hok « De Duif »",
    "ville": "Liège",
    "pays": "belgique",
    "federation": "KBDB",
    "email": "jf.lefevre@example.org",
}

SCRIPT = r'''
import asyncio, json, sys
from fastapi.testclient import TestClient
from sqlalchemy import text

import config_manager, database, main

scenario, saisie = sys.argv[1], json.loads(sys.argv[2])
r = {}
with TestClient(main.app, base_url="http://127.0.0.1:8770") as client:
    if scenario == "fiche_existante":
        r["avant"] = client.put("/api/eleveur/", json={
            "nom": "Ancien nom", "telephone": "04 12 34 56 78", "adresse": "Rue des Pigeons 3"}).status_code
    setup = client.post("/api/config/setup", json=saisie)
    r["setup"] = setup.status_code
    r["eleveur"] = client.get("/api/eleveur/").json()
    r["lang"] = client.get("/api/config/lang").json()["lang"]
    r["status"] = client.get("/api/config/status").json()

if scenario == "puis_demo":
    import seed_demo_fr
    asyncio.run(seed_demo_fr.main())


async def compter():
    async with database.engine.connect() as conn:
        lignes = (await conn.execute(text("SELECT nom, prenom FROM eleveur"))).all()
        pigeons = (await conn.execute(text("SELECT count(*) FROM pigeons"))).scalar()
    await database.engine.dispose()
    return [list(l) for l in lignes], pigeons

r["fiches"], r["pigeons"] = asyncio.run(compter())
r["config_json"] = json.loads(config_manager.CONFIG_PATH.read_text(encoding="utf-8"))
print("RESULTAT=" + json.dumps(r))
'''


def lancer(tmp_path, scenario):
    env = {k: v for k, v in os.environ.items() if k not in VARIABLES}
    env.update(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path / "Données"),
               PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8")
    sortie = subprocess.run([sys.executable, "-c", SCRIPT, scenario, json.dumps(SAISIE)],
                            cwd=tmp_path, env=env, capture_output=True, text=True,
                            encoding="utf-8", timeout=180)
    lignes = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert sortie.returncode == 0 and lignes, sortie.stdout[-2000:] + sortie.stderr[-4000:]
    return json.loads(lignes[0][len("RESULTAT="):])


def verifier_saisie(eleveur):
    """Champs de l'assistant qui ont une colonne dans la fiche éleveur."""
    assert eleveur["nom"] == "Lefèvre"
    assert eleveur["prenom"] == "Jean-François"
    assert eleveur["nom_colombier"] == "Hok « De Duif »"
    assert eleveur["ville"] == "Liège"
    assert eleveur["email"] == "jf.lefevre@example.org"
    assert eleveur["association"] == "KBDB"   # la fédération va dans « association »


def test_cree_la_fiche_eleveur_si_elle_n_existe_pas(tmp_path):
    r = lancer(tmp_path, "installation_neuve")
    assert r["setup"] == 200
    verifier_saisie(r["eleveur"])
    assert r["fiches"] == [["Lefèvre", "Jean-François"]]


def test_tous_les_champs_saisis_sont_conserves(tmp_path):
    """Le pays et la langue n'ont pas de colonne dans la fiche éleveur :
    ils sont conservés dans config.json (la langue est relue au démarrage)."""
    r = lancer(tmp_path, "installation_neuve")
    assert r["config_json"] == SAISIE
    assert r["status"] == {"first_launch": False, "config": SAISIE, "langue_installation": None}
    assert r["lang"] == "nl"


def test_met_a_jour_la_fiche_existante_sans_en_creer_une_autre(tmp_path):
    r = lancer(tmp_path, "fiche_existante")
    assert r["avant"] == 200 and r["setup"] == 200
    verifier_saisie(r["eleveur"])
    # Les champs que l'assistant ne demande pas ne sont pas effacés.
    assert r["eleveur"]["telephone"] == "04 12 34 56 78"
    assert r["eleveur"]["adresse"] == "Rue des Pigeons 3"
    assert r["fiches"] == [["Lefèvre", "Jean-François"]]


def test_la_demo_garde_la_fiche_de_l_assistant(tmp_path):
    r = lancer(tmp_path, "puis_demo")
    assert r["pigeons"] == 32
    assert r["fiches"] == [["Lefèvre", "Jean-François"]]
