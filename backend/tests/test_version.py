"""Un seul numéro de version : backend/VERSION.

Lu par version_colomb.py ; le serveur (/health, FastAPI) et les pages (via
/health) n'en ont pas d'autre copie. Les sauvegardes l'enregistrent via
l'application FastAPI (routers/sauvegarde.py).
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

import version_colomb

BACKEND = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND.parent / "frontend"


def test_format_et_lecture():
    brut = (BACKEND / "VERSION").read_text(encoding="utf-8")
    assert brut == version_colomb.VERSION + "\n"
    assert re.fullmatch(r"\d+\.\d+\.\d+", version_colomb.VERSION)


@pytest.mark.parametrize("contenu", ["", "4.0", "v4.0.0", "4.0.0-beta", "4.0.0\n4.0.1"])
def test_numero_invalide_refuse(tmp_path, contenu):
    fichier = tmp_path / "VERSION"
    fichier.write_text(contenu, encoding="utf-8")
    with pytest.raises(ValueError, match="numéro de version invalide"):
        version_colomb.lire(fichier)


def test_serveur(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("COLOMB_")}
    env.update(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path / "donnees"))
    script = ("import json; from fastapi.testclient import TestClient; import main; "
              "print('RESULTAT=' + json.dumps([main.app.version, TestClient(main.app, base_url='http://127.0.0.1').get('/health').json()]))")
    sortie = subprocess.run([sys.executable, "-c", script], cwd=BACKEND, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=60)
    ligne = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert ligne, sortie.stdout + sortie.stderr
    version_app, sante = json.loads(ligne[0][len("RESULTAT="):])
    assert version_app == sante["version"] == version_colomb.VERSION


def _fichiers_de_code():
    for chemin in BACKEND.rglob("*.py"):
        if "tests" not in chemin.relative_to(BACKEND).parts and ".venv" not in chemin.parts:
            yield chemin
    if FRONTEND.is_dir():
        for motif in ("*.html", "*.js"):
            for chemin in FRONTEND.rglob(motif):
                if "vendor" not in chemin.relative_to(FRONTEND).parts:
                    yield chemin


def test_aucun_numero_en_dur():
    numero = re.compile(rf"(?<![\d.]){re.escape(version_colomb.VERSION)}(?![\d.])")
    trouves = [str(c) for c in _fichiers_de_code() if numero.search(c.read_text(encoding="utf-8"))]
    assert trouves == []


@pytest.mark.skipif(not FRONTEND.is_dir(), reason="frontend absent (conteneur)")
def test_pages():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    assert re.search(r'<span id="version-colomb"[^>]*></span>', html)
    js = (FRONTEND / "js" / "apropos.js").read_text(encoding="utf-8")
    assert "zone.textContent = `v${version}`;" in js
