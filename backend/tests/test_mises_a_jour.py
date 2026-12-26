"""« Vérifier les mises à jour » (fenêtre « À propos ») : un simple lien vers la
page des versions sur GitHub, que l'utilisateur clique. Colomb ne contacte
jamais Internet de lui-même :
- les pages ne chargent rien depuis Internet (ni script, ni style, ni police,
  ni image) et n'y envoient aucune requête ; les seules adresses extérieures
  sont des liens à cliquer ;
- le serveur n'ouvre aucune connexion vers l'extérieur, ni au démarrage, ni
  quand les pages l'interrogent.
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
PAGE_VERSIONS = "https://github.com/FredeHyeres/Colomb/releases"
# Liens à cliquer (fenêtre « À propos » et manuel), jamais chargés tout seuls.
LIENS = {PAGE_VERSIONS, "https://github.com/FredeHyeres/Colomb", "https://www.gnu.org/licenses/agpl-3.0.html"}
# Espaces de noms SVG/XML : des identifiants, jamais téléchargés.
ESPACES_DE_NOMS = ("http://www.w3.org/",)
LOCAUX = ("localhost", "127.0.0.1")

sans_frontend = pytest.mark.skipif(not FRONTEND.is_dir(), reason="frontend absent (conteneur)")
ADRESSE = re.compile(r"https?://[^\s\"'`<>)\\]+")


def pages():
    """Pages, scripts et styles de Colomb (bibliothèques de vendor/ exclues)."""
    for chemin in sorted(FRONTEND.rglob("*")):
        if chemin.suffix in (".js", ".html", ".css") and "vendor" not in chemin.relative_to(FRONTEND).parts:
            yield chemin


@sans_frontend
def test_lien_vers_la_page_des_versions():
    code = (FRONTEND / "js" / "apropos.js").read_text(encoding="utf-8")
    assert f"const MISES_A_JOUR = '{PAGE_VERSIONS}';" in code
    assert "lien(MISES_A_JOUR, t('apropos.mises_a_jour'))" in code
    # lien() : nouvel onglet, sans transmettre l'adresse de Colomb au site.
    assert 'target="_blank" rel="noopener noreferrer"' in code
    textes = {}
    for langue in ("fr", "nl", "en"):
        apropos = json.loads((FRONTEND / "locales" / f"{langue}.json").read_text(encoding="utf-8"))["apropos"]
        textes[langue] = (apropos["mises_a_jour"], apropos["mises_a_jour_note"])
        assert all(textes[langue])
    assert textes["fr"][0] == "Vérifier les mises à jour"
    assert len({textes[langue] for langue in textes}) == 3           # vraiment traduit


@sans_frontend
def test_les_pages_ne_chargent_rien_depuis_internet():
    trouvees = {}
    for chemin in pages():
        texte = chemin.read_text(encoding="utf-8")
        for adresse in ADRESSE.findall(texte):
            adresse = adresse.rstrip(".,;")
            hote = re.match(r"https?://([^/:]+)", adresse).group(1).lower()
            if hote in LOCAUX or adresse.startswith(ESPACES_DE_NOMS):
                continue
            trouvees.setdefault(adresse, set()).add(chemin.relative_to(FRONTEND).as_posix())
            # Jamais chargée : ni src=, ni fetch(), ni @import, ni url(…).
            for chargement in (rf"src\s*=\s*[\"']?{re.escape(adresse)}", rf"fetch\(\s*[\"'`]{re.escape(adresse)}",
                               rf"@import\s+[\"']?{re.escape(adresse)}", rf"url\(\s*[\"']?{re.escape(adresse)}"):
                assert not re.search(chargement, texte), (chemin, adresse)
    assert set(trouvees) <= LIENS, trouvees
    assert PAGE_VERSIONS in trouvees


@sans_frontend
def test_les_appels_des_pages_restent_sur_colomb():
    """Toutes les requêtes des pages partent de API_ROOT, construit à partir
    de l'adresse de la page elle-même (js/config.js)."""
    config = (FRONTEND / "js" / "config.js").read_text(encoding="utf-8")
    assert "window.location.hostname" in config and "http" not in config.replace("${window.location.protocol}", "")
    for chemin in pages():
        texte = chemin.read_text(encoding="utf-8")
        for interdit in ("XMLHttpRequest", "sendBeacon", "new WebSocket", "new EventSource", "serviceWorker"):
            assert interdit not in texte, (chemin, interdit)


ESSAI = r'''
import json, socket
TENTATIVES = []
LOCAUX = {"127.0.0.1", "localhost", "::1", "testserver", "", None}

def _hote(adresse):
    return adresse[0] if isinstance(adresse, tuple) else adresse

_getaddrinfo = socket.getaddrinfo
def getaddrinfo(hote, *args, **kwargs):
    if hote not in LOCAUX:
        TENTATIVES.append(str(hote))
        raise OSError("Internet interdit pendant ce test")
    return _getaddrinfo(hote, *args, **kwargs)
socket.getaddrinfo = getaddrinfo

for nom in ("connect", "connect_ex"):
    origine = getattr(socket.socket, nom)
    def remplacant(self, adresse, _origine=origine):
        if _hote(adresse) not in LOCAUX:
            TENTATIVES.append(str(_hote(adresse)))
            raise OSError("Internet interdit pendant ce test")
        return _origine(self, adresse)
    setattr(socket.socket, nom, remplacant)

from fastapi.testclient import TestClient
import main
# Description OpenAPI : toutes les adresses de l'API (FastAPI 0.168 ne met
# plus les routes des routeurs inclus directement dans app.routes).
chemins = sorted(chemin for chemin, methodes in main.app.openapi()["paths"].items()
                 if "get" in methodes and "{" not in chemin)
statuts = {}
with TestClient(main.app, base_url="http://127.0.0.1") as client:      # avec le démarrage
    client.post("/api/config/setup", json={"lang": "fr", "eleveur": {"nom": "Essai"}})
    for chemin in chemins + ["/", "/index.html", "/sport/index.html", "/js/app.js", "/locales/fr.json"]:
        statuts[chemin] = client.get(chemin).status_code
print("RESULTAT=" + json.dumps({"tentatives": TENTATIVES, "statuts": statuts}))
'''


def test_le_serveur_ne_se_connecte_jamais_a_internet(tmp_path):
    """Démarrage du serveur (copie du jour, catalogue…), puis toutes les
    adresses GET de l'API sans paramètre et les pages : aucune connexion,
    aucune résolution de nom vers l'extérieur."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("COLOMB_")}
    env.update(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path / "donnees"), PYTHONIOENCODING="utf-8")
    sortie = subprocess.run([sys.executable, "-c", ESSAI], cwd=BACKEND, env=env, capture_output=True,
                            text=True, encoding="utf-8", timeout=120)
    ligne = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert ligne, sortie.stdout + sortie.stderr
    resultat = json.loads(ligne[0][len("RESULTAT="):])
    assert resultat["tentatives"] == []
    assert len(resultat["statuts"]) > 30                       # l'API a bien été parcourue
    assert resultat["statuts"]["/health"] == 200
