"""Licence de Colomb : GNU AGPL v3 ou ultérieure (AGPL-3.0-or-later).

- LICENSE est le texte officiel de la FSF, octet pour octet ;
- plus aucune trace de l'ancienne licence (CC BY-NC-ND, « non commercial »,
  interdiction de vente ou de modification) dans le README, les manuels et
  le site ;
- l'application montre la licence et le lien vers le code (« À propos »,
  en FR/NL/EN), sur les deux pages qui ont un menu.

Test statique, sauté dans le conteneur (pas de LICENSE ni de frontend).
L'affichage de « À propos » a été vérifié dans le navigateur.
"""
import hashlib
import json
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
FRONTEND = RACINE / "frontend"
pytestmark = pytest.mark.skipif(not (RACINE / "LICENSE").is_file() or not FRONTEND.is_dir(),
                                reason="dépôt complet absent (conteneur)")

# https://www.gnu.org/licenses/agpl-3.0.txt
EMPREINTE_AGPL = "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0"
COPYRIGHT = "Copyright (C) 2025-2026 Fred Tourneur"
CODE_SOURCE = "https://github.com/FredeHyeres/Colomb"
MENTIONS = ["README.md", "MANUEL_UTILISATION.md", "MANUEL_UTILISATION.html",
            "frontend/MANUEL_UTILISATION.html", "docs/index.html", "docs/consanguinite/index.html"]
ANCIENNE_LICENCE = re.compile(
    r"BY-NC-ND|BY--NC--ND|creativecommons|non[ -]commerci|non--commercial|niet-commercieel|"
    r"usage commercial interdit|revente|à titre onéreux|tous droits réservés|"
    r"œuvres dérivées interdite|modification .{0,40}interdite", re.IGNORECASE)
CLES = ("menu", "titre", "version", "libre", "garantie", "licence_lien", "licence_fichier", "code_lien", "composants",
        "mises_a_jour", "mises_a_jour_note")
PAGES = {"index.html": "js/apropos.js", "sport/index.html": "../js/apropos.js"}


def lire(chemin):
    return (RACINE / chemin).read_text(encoding="utf-8")


def test_texte_officiel_sans_modification():
    contenu = (RACINE / "LICENSE").read_bytes()
    assert hashlib.sha256(contenu).hexdigest() == EMPREINTE_AGPL
    assert contenu.startswith(b"                    GNU AFFERO GENERAL PUBLIC LICENSE\n")
    # Gardé tel quel à l'extraction, même sous Windows (pas de conversion en CRLF).
    assert "LICENSE -text" in lire(".gitattributes").splitlines()


@pytest.mark.parametrize("chemin", MENTIONS)
def test_plus_d_ancienne_licence(chemin):
    texte = lire(chemin)
    assert not ANCIENNE_LICENCE.findall(texte)
    assert "AGPL" in texte
    assert COPYRIGHT in texte
    assert "©" not in texte


def test_readme():
    readme = lire("README.md")
    assert "img.shields.io/badge/Licence-AGPL--3.0--or--later" in readme
    assert "version 3 ou (à votre choix) toute version ultérieure" in readme
    assert "sans aucune garantie" in readme
    assert "y compris à titre commercial" in readme
    contribution = readme.split("## 🤝 Contribution", 1)[1].split("\n## ", 1)[0]
    assert "même licence" in contribution


@pytest.mark.parametrize("manuel", ["MANUEL_UTILISATION.md", "MANUEL_UTILISATION.html", "frontend/MANUEL_UTILISATION.html"])
def test_manuels(manuel):
    texte = lire(manuel)
    assert "GNU Affero General Public License" in texte
    assert "toute version ultérieure" in texte and "sans aucune garantie" in texte
    assert CODE_SOURCE in texte


def test_composants_gardent_leur_licence():
    lisezmoi = lire("frontend/vendor/LISEZMOI.md")
    assert "Chaque composant garde sa licence" in lisezmoi
    for licence in ("jspdf/LICENSE", "chart.js/LICENSE.md", "polices/inter/LICENSE",
                    "polices/playfair-display/LICENSE"):
        assert (FRONTEND / "vendor" / licence).is_file()


@pytest.mark.parametrize("page", PAGES)
def test_entree_a_propos(page):
    html = lire(f"frontend/{page}")
    entree = re.search(r'<a [^>]*id="nav-apropos"[^>]*>', html).group(0)
    assert 'href="#"' in entree and "data-page" not in entree and "display:none" not in entree
    assert 'data-i18n="apropos.menu"' in html
    assert f'<script src="{PAGES[page]}"></script>' in html
    # Chargé après i18n.js et config.js (t, echapperHtml, API_ROOT).
    assert html.index(f'src="{PAGES[page]}"') > html.index("i18n.js") > html.index("config.js")


def test_script_a_propos():
    js = lire("frontend/js/apropos.js")
    assert f"const COPYRIGHT = '{COPYRIGHT}';" in js
    assert f"const CODE_SOURCE = '{CODE_SOURCE}';" in js
    assert "const LICENCE = 'https://www.gnu.org/licenses/agpl-3.0.html';" in js
    for cle in CLES:
        if cle != "menu":
            assert f"apropos.{cle}" in js
    assert 'rel="noopener noreferrer"' in js


@pytest.mark.parametrize("langue", ["fr", "nl", "en"])
def test_textes(langue):
    textes = json.loads(lire(f"frontend/locales/{langue}.json"))["apropos"]
    assert set(textes) == set(CLES) and all(textes.values())
    assert "GNU Affero General Public License" in textes["libre"]
    assert "3" in textes["libre"] and "{version}" in textes["version"]
    assert "LICENSE" in textes["licence_fichier"]
    assert "MIT" in textes["composants"] and "SIL Open Font License 1.1" in textes["composants"]
