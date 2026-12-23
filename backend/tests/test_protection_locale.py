"""Mode bureau : une autre page que Colomb ne peut pas modifier les données.

Chaque scénario démarre la vraie application (mode bureau, base neuve) dans un
processus séparé et rejoue des requêtes telles qu'un navigateur les enverrait
depuis un autre site : en-tête Origin étranger, Host 127.0.0.1:8770.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from protection_locale import origines_autorisees

BACKEND = Path(__file__).resolve().parents[1]
VARIABLES = ("POSTGRES_", "COLOMB_", "DATABASE_URL", "UPLOAD_DIR", "CONFIG_DIR", "FRONTEND_DIR")

SCRIPT = r'''
import json, sys
from fastapi.testclient import TestClient
import database, main

mode, requetes = sys.argv[1], json.loads(sys.argv[2])
resultat = {}
client = TestClient(main.app, base_url="http://127.0.0.1:8770")
if mode == "bureau":
    client.__enter__()
for nom, methode, url, entetes, corps in requetes:
    options = {"headers": entetes}
    if "json" in corps:
        options["json"] = corps["json"]
    if "brut" in corps:          # corps sans Content-Type (Blob sans type, fetch « simple »)
        options["content"] = corps["brut"].encode("utf-8")
    if "csv" in corps:           # formulaire multipart, comme l'import CSV
        options["files"] = {"file": ("import.csv", corps["csv"].encode("utf-8"), "text/csv")}
    r = client.request(methode, url, **options)
    resultat[nom] = {"statut": r.status_code, "corps": r.text[:500],
                     "entetes": {k.lower(): v for k, v in r.headers.items()}}
if mode == "bureau":
    resultat["matricules"] = sorted(p["matricule"] for p in client.get("/api/pigeons/").json())
    client.__exit__(None, None, None)
print("RESULTAT=" + json.dumps(resultat))
'''

ETRANGER = {"origin": "https://site-quelconque.example"}
COLOMB = {"origin": "http://127.0.0.1:8770"}
CSV = "matricule;annee_naissance;sexe\nBE-2025-900001;2025;male\nBE-2025-900002;2025;femelle\n"


def pigeon(matricule):
    return {"matricule": matricule, "annee_naissance": 2025, "sexe": "male"}


def rejouer(tmp_path, requetes, mode="bureau"):
    env = {k: v for k, v in os.environ.items() if not k.startswith(VARIABLES)}
    env.update(PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8", COLOMB_MODE=mode,
               COLOMB_DATA_DIR=str(tmp_path / "donnees"))
    if mode != "bureau":   # aucune connexion : le démarrage (lifespan) n'est pas lancé
        env.update(DATABASE_URL="postgresql://colomb:x@127.0.0.1:1/aucune",
                   UPLOAD_DIR=str(tmp_path / "photos"), CONFIG_DIR=str(tmp_path / "config"))
    sortie = subprocess.run([sys.executable, "-c", SCRIPT, mode, json.dumps(requetes)],
                            cwd=tmp_path, env=env, capture_output=True, text=True,
                            encoding="utf-8", timeout=120)
    lignes = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert lignes, sortie.stdout[-2000:] + sortie.stderr[-3000:]
    return json.loads(lignes[0][len("RESULTAT="):])


def test_ecritures_d_un_autre_site_refusees(tmp_path):
    r = rejouer(tmp_path, [
        ("json_etranger", "POST", "/api/pigeons/", ETRANGER, {"json": pigeon("BE-2025-000001")}),
        ("json_sans_type_etranger", "POST", "/api/pigeons/", ETRANGER,
         {"brut": json.dumps(pigeon("BE-2025-000002"))}),
        ("csv_etranger", "POST", "/api/pigeons/import/csv", ETRANGER, {"csv": CSV}),
        ("origine_null", "POST", "/api/pigeons/", {"origin": "null"}, {"json": pigeon("BE-2025-000003")}),
        ("autre_port", "POST", "/api/pigeons/", {"origin": "http://127.0.0.1:8771"},
         {"json": pigeon("BE-2025-000004")}),
        ("autre_appli_locale", "POST", "/api/pigeons/", {"origin": "http://localhost:3000"},
         {"json": pigeon("BE-2025-000005")}),
        ("https", "POST", "/api/pigeons/", {"origin": "https://127.0.0.1:8770"},
         {"json": pigeon("BE-2025-000006")}),
        ("put_etranger", "PUT", "/api/eleveur/", ETRANGER, {"json": {"nom": "Pirate"}}),
        ("patch_etranger", "PATCH", "/api/couples/inconnu/dissoudre", ETRANGER, {}),
        ("delete_etranger", "DELETE", "/api/pigeons/inconnu", ETRANGER, {}),
        ("setup_etranger", "POST", "/api/config/setup", ETRANGER, {"json": {"lang": "fr", "nom": "Pirate"}}),
        ("lecture_etrangere", "GET", "/api/pigeons/", ETRANGER, {}),
        ("eleveur", "GET", "/api/eleveur/", {}, {}),
    ])
    for nom in ("json_etranger", "json_sans_type_etranger", "csv_etranger", "origine_null", "autre_port",
                "autre_appli_locale", "https", "put_etranger", "patch_etranger", "delete_etranger",
                "setup_etranger"):
        assert r[nom]["statut"] == 403, (nom, r[nom])
        assert "autre page que Colomb" in json.loads(r[nom]["corps"])["detail"]
    assert r["matricules"] == []                       # rien n'a été créé ni importé
    assert r["eleveur"]["statut"] == 200 and json.loads(r["eleveur"]["corps"])["nom"] is None
    assert r["lecture_etrangere"]["statut"] == 200     # lectures non concernées


def test_colomb_et_les_outils_locaux_ecrivent_normalement(tmp_path):
    r = rejouer(tmp_path, [
        ("meme_origine", "POST", "/api/pigeons/", COLOMB, {"json": pigeon("BE-2025-000001")}),
        ("autre_nom", "POST", "/api/pigeons/", {"origin": "http://localhost:8770"},
         {"json": pigeon("BE-2025-000002")}),
        ("majuscules", "POST", "/api/pigeons/", {"origin": "HTTP://LOCALHOST:8770"},
         {"json": pigeon("BE-2025-000003")}),
        ("sans_origine", "POST", "/api/pigeons/", {}, {"json": pigeon("BE-2025-000004")}),
        # Sans Content-Type, FastAPI (depuis 0.12x, strict_content_type) ne lit
        # plus le JSON : refusé (422), rien n'est créé. Les pages de Colomb
        # envoient toujours « Content-Type: application/json ».
        ("sans_type_ni_origine", "POST", "/api/pigeons/", {}, {"brut": json.dumps(pigeon("BE-2025-000005"))}),
        ("csv_meme_origine", "POST", "/api/pigeons/import/csv", COLOMB, {"csv": CSV}),
        ("put_meme_origine", "PUT", "/api/eleveur/", COLOMB, {"json": {"nom": "Lefèvre"}}),
    ])
    for nom in ("meme_origine", "autre_nom", "majuscules", "sans_origine"):
        assert r[nom]["statut"] == 201, (nom, r[nom])
    assert r["sans_type_ni_origine"]["statut"] == 422
    assert r["csv_meme_origine"]["statut"] == 200 and r["put_meme_origine"]["statut"] == 200
    assert r["matricules"] == ["BE-2025-000001", "BE-2025-000002", "BE-2025-000003", "BE-2025-000004",
                               "BE-2025-900001", "BE-2025-900002"]


def test_docker_inchange(tmp_path):
    """Docker : pas de contrôle de l'origine (le frontend est sur un autre port)."""
    pytest.importorskip("asyncpg", reason="mode Docker : asyncpg n'est pas dans le dossier installable")
    r = rejouer(tmp_path, [("etranger", "POST", "/api/route-absente", ETRANGER, {})], mode="docker")
    assert r["etranger"]["statut"] == 404


@pytest.mark.parametrize("host, attendu", [
    ("127.0.0.1:8770", {"http://127.0.0.1:8770", "http://localhost:8770"}),
    ("localhost:8771", {"http://127.0.0.1:8771", "http://localhost:8771"}),
    ("127.0.0.1", {"http://127.0.0.1", "http://localhost"}),
    ("127.0.0.1:80", {"http://127.0.0.1", "http://localhost"}),
])
def test_origines_autorisees(host, attendu):
    assert origines_autorisees(host, ["127.0.0.1", "localhost"]) == attendu


# --- « Quitter Colomb » : POST /api/bureau/quitter ---------------------------
# Arrêt réel par le lanceur : voir test_lanceur.py.

def test_quitter_mode_bureau_controle_origine(tmp_path):
    """Sans le lanceur (pas de fonction d'arrêt), Colomb répond 503 avec un
    message ; une autre page est refusée avant même d'arriver là."""
    r = rejouer(tmp_path, [
        ("etranger", "POST", "/api/bureau/quitter", ETRANGER, {}),
        ("origine_null", "POST", "/api/bureau/quitter", {"origin": "null"}, {}),
        ("get", "GET", "/api/bureau/quitter", COLOMB, {}),
        ("colomb", "POST", "/api/bureau/quitter", COLOMB, {}),
        ("sante", "GET", "/health", {}, {}),
    ])
    assert r["etranger"]["statut"] == 403 and r["origine_null"]["statut"] == 403
    assert r["get"]["statut"] in (404, 405)    # un GET n'arrête rien (pages web : 404)
    assert r["colomb"]["statut"] == 503 and "fermez la fenêtre" in r["colomb"]["corps"]
    assert json.loads(r["sante"]["corps"])["mode"] == "bureau"


def test_quitter_absent_sous_docker(tmp_path):
    pytest.importorskip("asyncpg", reason="mode Docker : asyncpg n'est pas dans le dossier installable")
    r = rejouer(tmp_path, [
        ("colomb", "POST", "/api/bureau/quitter", {"origin": "http://localhost:8080"}, {}),
        ("sante", "GET", "/health", {}, {}),
    ], mode="docker")
    assert r["colomb"]["statut"] == 404
    assert json.loads(r["sante"]["corps"])["mode"] == "docker"
