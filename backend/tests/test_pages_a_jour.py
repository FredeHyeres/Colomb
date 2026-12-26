"""Mode bureau : « Cache-Control: no-cache » sur les pages, scripts,
traductions, photos et réponses de l'API (pages_a_jour.py), avec réponse 304
quand le fichier n'a pas changé. Docker : inchangé.

Le serveur est essayé dans un processus à part (le mode est lu à l'import).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"

SCRIPT = r'''
import json, sys
from pathlib import Path
from fastapi.testclient import TestClient
import main, reglages
photos = reglages.dossier_photos(reglages.settings)
(photos / "essai.jpg").write_bytes(b"photo")
client = TestClient(main.app, base_url="http://127.0.0.1")
resultat = {}
for url in json.loads(sys.argv[1]):
    r = client.get(url)
    etag = r.headers.get("etag")
    r2 = client.get(url, headers={"If-None-Match": etag}) if etag else None
    resultat[url] = {"statut": r.status_code, "cache": r.headers.get("cache-control"),
                     "statut_si_inchange": r2.status_code if r2 is not None else None,
                     "cache_si_inchange": r2.headers.get("cache-control") if r2 is not None else None}
print("RESULTAT=" + json.dumps(resultat))
'''


def essayer(tmp_path, mode, urls):
    env = {k: v for k, v in os.environ.items() if not k.startswith("COLOMB_")}
    env["COLOMB_MODE"] = mode
    if mode == "bureau":
        env["COLOMB_DATA_DIR"] = str(tmp_path / "donnees")
    else:
        env["UPLOAD_DIR"] = str(tmp_path / "uploads")
        env.setdefault("DATABASE_URL", "postgresql+asyncpg://essai:essai@127.0.0.1:1/essai")
    sortie = subprocess.run([sys.executable, "-c", SCRIPT, json.dumps(urls)], cwd=BACKEND, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=60)
    ligne = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert ligne, sortie.stdout + sortie.stderr
    return json.loads(ligne[0][len("RESULTAT="):])


@pytest.mark.skipif(not FRONTEND.is_dir(), reason="frontend absent (conteneur)")
def test_mode_bureau(tmp_path):
    fichiers = ["/", "/index.html", "/js/app.js", "/locales/fr.json", "/style.css", "/uploads/essai.jpg"]
    resultat = essayer(tmp_path, "bureau", fichiers + ["/health"])
    for url in fichiers:
        assert resultat[url]["statut"] == 200, url
        assert resultat[url]["cache"] == "no-cache", url
        assert resultat[url]["statut_si_inchange"] == 304, url          # rien de rechargé
        assert resultat[url]["cache_si_inchange"] == "no-cache", url
    assert resultat["/health"]["cache"] == "no-cache"


def test_docker_inchange(tmp_path):
    pytest.importorskip("asyncpg", reason="mode Docker : asyncpg n'est pas dans le dossier installable")
    resultat = essayer(tmp_path, "docker", ["/health", "/uploads/essai.jpg"])
    assert resultat["/health"]["statut"] == 200 and resultat["/health"]["cache"] is None
    assert resultat["/uploads/essai.jpg"]["cache"] is None
