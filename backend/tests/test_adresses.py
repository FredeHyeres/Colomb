"""Adresses : plus d'adresse en dur dans les pages ; en mode bureau, une seule
adresse (pages et API servies par FastAPI) réservée à 127.0.0.1 et localhost.

Les tests d'application tournent dans un processus séparé : main.py lit le
mode de lancement à l'import.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"
PAGES = ["index.html", "setup.html", "sport/index.html", "sport.html", "ai_widget.html"]

pytestmark = pytest.mark.skipif(not FRONTEND.is_dir(), reason="dossier frontend absent (conteneur)")


def fichiers_web():
    for chemin in sorted(FRONTEND.rglob("*")):
        if chemin.suffix in (".html", ".js") and "vendor" not in chemin.parts:
            yield chemin


def test_plus_aucune_adresse_en_dur():
    # Seules exceptions : config.js (qui choisit l'adresse de l'API) et le
    # manuel, volontairement laissé tel quel.
    motif = re.compile(r"https?://(localhost|127\.0\.0\.1)|localhost:\d|:800[01]\b")
    trouves = []
    for chemin in fichiers_web():
        if chemin.name in ("config.js", "MANUEL_UTILISATION.html"):
            continue
        for n, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
            if motif.search(ligne):
                trouves.append(f"{chemin.relative_to(FRONTEND)}:{n}: {ligne.strip()[:100]}")
    assert trouves == []


def src_du_script(attributs):
    """Adresse d'un <script src="…">, ou "" pour un script en ligne."""
    trouve = re.search(r'\bsrc="([^"]*)"', attributs)
    return trouve.group(1) if trouve else ""


@pytest.mark.parametrize("page", PAGES)
def test_config_js_charge_avant_les_scripts_de_la_page(page):
    html = (FRONTEND / page).read_text(encoding="utf-8")
    scripts = [src_du_script(attributs) for attributs in re.findall(r"<script\b([^>]*)>", html)]
    config = [i for i, src in enumerate(scripts) if src.endswith("js/config.js")]
    assert len(config) == 1, scripts
    # Tous les scripts de l'application (et les scripts en ligne) viennent
    # après ; les bibliothèques tierces (vendor/) n'utilisent pas l'API.
    propres = [i for i, src in enumerate(scripts)
               if "vendor/" not in src and not src.endswith("config.js")]
    assert all(i > config[0] for i in propres)


SCRIPT = r'''
import json, sys
from fastapi.testclient import TestClient
import main

base = sys.argv[1]
resultat = {}
client = TestClient(main.app, base_url=base)
avec_demarrage = sys.argv[2] == "oui"
if avec_demarrage:
    client.__enter__()
for nom, url, entetes in json.loads(sys.argv[3]):
    r = client.get(url, headers=entetes)
    resultat[nom] = {"statut": r.status_code, "type": r.headers.get("content-type", ""),
                     "debut": r.text[:4000]}
if avec_demarrage:
    client.__exit__(None, None, None)
print("RESULTAT=" + json.dumps(resultat))
'''


def interroger(tmp_path, mode, requetes, base="http://127.0.0.1:8770"):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("POSTGRES_", "COLOMB_", "DATABASE_URL", "UPLOAD_DIR",
                                "CONFIG_DIR", "FRONTEND_DIR"))}
    env.update(PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8", COLOMB_MODE=mode,
               UPLOAD_DIR=str(tmp_path / "photos"), CONFIG_DIR=str(tmp_path / "config"))
    if mode == "bureau":
        env["COLOMB_DATA_DIR"] = str(tmp_path / "donnees")
    else:   # aucune connexion : le démarrage (lifespan) n'est pas lancé
        env["DATABASE_URL"] = "postgresql://colomb:x@127.0.0.1:1/aucune"
    sortie = subprocess.run(
        [sys.executable, "-c", SCRIPT, base, "oui" if mode == "bureau" else "non", json.dumps(requetes)],
        cwd=tmp_path, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    lignes = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert lignes, sortie.stdout[-2000:] + sortie.stderr[-3000:]
    return json.loads(lignes[0][len("RESULTAT="):])


def test_bureau_pages_et_api_a_la_meme_adresse(tmp_path):
    r = interroger(tmp_path, "bureau", [
        ("accueil", "/", {}),
        ("assistant", "/setup.html", {}),
        ("sport", "/sport/", {}),
        ("config", "/js/config.js", {}),
        ("style", "/style.css", {}),
        ("traductions", "/locales/nl.json", {}),
        ("api", "/api/pigeons/", {}),
        ("sante", "/health", {}),
        ("docs", "/docs", {}),
        ("absent", "/api/route-absente", {}),
    ])
    assert r["accueil"]["statut"] == 200 and r["accueil"]["type"].startswith("text/html")
    assert 'src="js/config.js"' in r["accueil"]["debut"]
    assert r["assistant"]["statut"] == 200 and r["sport"]["statut"] == 200
    assert r["config"]["statut"] == 200 and r["config"]["type"].startswith("text/javascript")
    assert "API_ROOT" in r["config"]["debut"]
    assert r["style"]["type"].startswith("text/css")
    assert r["traductions"]["type"].startswith("application/json")
    assert r["api"]["statut"] == 200 and json.loads(r["api"]["debut"]) == []
    assert json.loads(r["sante"]["debut"])["application"] == "Colomb"
    assert r["docs"]["statut"] == 200
    assert r["absent"]["statut"] == 404


@pytest.mark.parametrize("hote, attendu", [
    ("127.0.0.1:8770", 200), ("localhost:8770", 200), ("127.0.0.1", 200), ("localhost", 200),
    ("colomb.example.com", 400), ("192.168.1.20:8770", 400), ("localhost.example.com:8770", 400),
    ("[::1]:8770", 400),
])
def test_bureau_refuse_les_autres_noms_d_hote(tmp_path, hote, attendu):
    r = interroger(tmp_path, "bureau", [("api", "/api/pigeons/", {"host": hote}),
                                        ("page", "/", {"host": hote})])
    assert r["api"]["statut"] == attendu and r["page"]["statut"] == attendu


def test_docker_inchange(tmp_path):
    """Docker : pas de pages servies par FastAPI (nginx s'en charge), racine
    JSON comme avant, aucun contrôle de l'en-tête Host."""
    pytest.importorskip("asyncpg", reason="mode Docker : asyncpg n'est pas dans le dossier installable")
    r = interroger(tmp_path, "docker", [
        ("racine", "/", {}),
        ("page", "/index.html", {}),
        ("autre_hote", "/health", {"host": "colombo_backend:8000"}),
    ], base="http://localhost:8001")
    assert json.loads(r["racine"]["debut"])["message"] == "Colombophilie API"
    assert r["page"]["statut"] == 404
    assert r["autre_hote"]["statut"] == 200
