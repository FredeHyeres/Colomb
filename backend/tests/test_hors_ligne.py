"""Hors ligne : les pages ne chargent plus rien depuis Internet.

jsPDF, Chart.js et les polices sont dans frontend/vendor/, avec leur licence.
"""
import hashlib
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
VENDOR = FRONTEND / "vendor"

pytestmark = pytest.mark.skipif(not FRONTEND.is_dir(), reason="dossier frontend absent (conteneur)")

EMPREINTES = {
    "jspdf/jspdf.umd.min.js": "98ccf17aa10c20bb1301762618fcc9b6ab3a4e7f26b6071d64d0b41154df3875",
    "chart.js/chart.umd.js": "fed6a739f8d0f0687174de6cd14745fc0fc7809144ab113d22908a26bf0d7fea",
    "polices/inter/inter-latin-wght-normal.woff2": "7607354f1c7c3affaa83d5efbc70b35528d5f4a9d2976f5537c21a5ffc9caa90",
    "polices/inter/inter-latin-ext-wght-normal.woff2": "8bfb02595f5ea5b0869793008207c2b3cd9f8bebb4760c53f761c23c5d80b110",
    "polices/playfair-display/playfair-display-latin-wght-normal.woff2": "e0c764a8e9e1cce92163c55bac4b2ad6cd4cf8c696ce2289ab5c41565e65b7e2",
    "polices/playfair-display/playfair-display-latin-ext-wght-normal.woff2": "42898ad49a6b23f32b109243e1df596edf831015ed685f429e4dafbb181d599d",
}


def ressources_externes(texte):
    """Adresses http(s) chargées par la page : src, href de feuilles de style,
    @import et url() CSS (les simples liens <a href> ne comptent pas)."""
    motifs = [
        r'<script\b[^>]*\bsrc="(https?://[^"]+)"',
        r'<link\b[^>]*\bhref="(https?://[^"]+)"',
        r'<(?:img|iframe|audio|video|source)\b[^>]*\bsrc="(https?://[^"]+)"',
        r'@import\s+(?:url\()?["\']?(https?://[^"\')\s]+)',
        r'url\(\s*["\']?(https?://[^"\')\s]+)',
        r'fetch\(\s*[`"\'](https?://[^`"\']+)',
    ]
    return [m for motif in motifs for m in re.findall(motif, texte)]


def test_aucune_ressource_chargee_depuis_internet():
    trouves = {}
    for chemin in sorted(FRONTEND.rglob("*")):
        if (chemin.suffix not in (".html", ".js", ".css") or "vendor" in chemin.parts
                or chemin.name == "MANUEL_UTILISATION.html"):   # manuel : non modifié
            continue
        externes = ressources_externes(chemin.read_text(encoding="utf-8"))
        if externes:
            trouves[str(chemin.relative_to(FRONTEND))] = externes
    assert trouves == {}


def test_le_detecteur_voit_bien_les_anciennes_adresses():
    # Garde-fou : le test précédent passerait à tort si le détecteur ne voyait rien.
    ancien = ('<link href="https://fonts.googleapis.com/css2?family=Inter" rel="stylesheet">'
              '<script src="https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js"></script>')
    assert len(ressources_externes(ancien)) == 2


@pytest.mark.parametrize("fichier, empreinte", sorted(EMPREINTES.items()))
def test_fichiers_tiers_inchanges(fichier, empreinte):
    assert hashlib.sha256((VENDOR / fichier).read_bytes()).hexdigest() == empreinte


@pytest.mark.parametrize("licence, mention", [
    ("jspdf/LICENSE", "MIT"), ("chart.js/LICENSE.md", "MIT"),
    ("polices/inter/LICENSE", "SIL Open Font License"),
    ("polices/playfair-display/LICENSE", "SIL Open Font License"),
])
def test_licences_presentes(licence, mention):
    assert mention in (VENDOR / licence).read_text(encoding="utf-8")


def test_polices_css_pointe_vers_des_fichiers_presents():
    css = (VENDOR / "polices" / "polices.css").read_text(encoding="utf-8")
    fichiers = re.findall(r"url\(\./([^)]+)\)", css)
    assert len(fichiers) == 4
    assert all((VENDOR / "polices" / f).is_file() for f in fichiers)
    assert set(re.findall(r"font-family: '([^']+)'", css)) == {"Inter", "Playfair Display"}


@pytest.mark.parametrize("page, attendus", [
    ("index.html", ["vendor/polices/polices.css", "vendor/jspdf/jspdf.umd.min.js"]),
    ("setup.html", ["vendor/polices/polices.css"]),
    ("sport/index.html", ["../vendor/polices/polices.css", "../vendor/chart.js/chart.umd.js"]),
    ("sport.html", ["vendor/polices/polices.css"]),
    ("ai_widget.html", ["vendor/polices/polices.css"]),
])
def test_pages_chargent_les_copies_locales(page, attendus):
    html = (FRONTEND / page).read_text(encoding="utf-8")
    for adresse in attendus:
        assert f'"{adresse}"' in html
        assert (FRONTEND / page).parent.joinpath(adresse).resolve().is_file()
