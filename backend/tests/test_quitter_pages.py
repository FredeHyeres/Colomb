"""« Quitter Colomb » dans les pages (index.html et sport/index.html).

Test statique ; le parcours réel (clic, confirmation, arrêt, page « Colomb est
fermé », fenêtre fermée) a été vérifié dans le navigateur avec une vraie
fenêtre de Colomb. L'arrêt lui-même est testé dans test_lanceur.py.
"""
import json
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
QUITTER = FRONTEND / "js" / "quitter.js"
pytestmark = pytest.mark.skipif(not QUITTER.is_file(), reason="frontend absent (conteneur)")

PAGES = {"index.html": "js/quitter.js", "sport/index.html": "../js/quitter.js"}
CLES = ("menu", "titre", "message", "confirmer", "erreur", "ferme_titre", "ferme_message", "ferme_relancer")


def lire(chemin):
    return (FRONTEND / chemin).read_text(encoding="utf-8")


@pytest.mark.parametrize("page", PAGES)
def test_entree_cachee_par_defaut_et_script_charge(page):
    html = lire(page)
    entree = re.search(r'<a [^>]*id="nav-quitter"[^>]*>', html).group(0)
    assert 'style="display:none;' in entree          # visible seulement en mode bureau
    assert "data-page" not in entree                  # ce n'est pas une page de l'application
    assert 'data-i18n="quitter.menu"' in html
    assert f'<script src="{PAGES[page]}"></script>' in html
    # Chargé après i18n.js et config.js (t, echapperHtml, API_ROOT).
    assert html.index(f'src="{PAGES[page]}"') > html.index("i18n.js") > html.index("config.js")


def test_script():
    js = QUITTER.read_text(encoding="utf-8")
    assert "fetch(`${API_ROOT}/api/bureau/quitter`, { method: 'POST' })" in js
    assert ".mode === 'bureau'" in js
    assert "afficherColombFerme" in js and "document.body.innerHTML" in js


def test_menu_principal_ignore_l_entree():
    js = lire("js/app.js")
    assert "if (item.getAttribute('href') !== '#' || !item.dataset.page) return;" in js


@pytest.mark.parametrize("langue", ["fr", "nl", "en"])
def test_textes(langue):
    textes = json.loads(lire(f"locales/{langue}.json"))["quitter"]
    assert set(textes) == set(CLES) and all(textes.values())
    assert "{message}" in textes["erreur"]
