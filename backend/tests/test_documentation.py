"""Documentation publique de Colomb : page GitHub (docs/), README, notes de
version.

- aucune mesure d'audience ni traceur chargé sans l'accord du visiteur sur
  les pages de docs/ ;
- aucun chemin d'un dossier personnel Windows dans la documentation : seuls
  celui des machines de GitHub (runneradmin) et l'exemple C:\\Users\\<nom>
  sont cités ;

Test statique, sauté là où le dépôt complet manque (conteneur, dossier
installé).
"""
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
DOCS = RACINE / "docs"
PAGES_DOCS = sorted(DOCS.rglob("*.html")) if DOCS.is_dir() else []

TRACEURS = re.compile(r"googletagmanager|google-analytics|gtag\(|dataLayer|G-[A-Z0-9]{8,}|matomo|plausible|"
                      r"hotjar|facebook\.net|fbq\(|clarity\.ms", re.IGNORECASE)


@pytest.mark.skipif(not PAGES_DOCS, reason="docs/ absent (conteneur, dossier installé)")
def test_pages_de_docs_sans_mesure_d_audience():
    assert len(PAGES_DOCS) >= 2
    for page in PAGES_DOCS:
        texte = page.read_text(encoding="utf-8")
        trouve = TRACEURS.search(texte)
        assert not trouve, f"{page.relative_to(RACINE)} : {trouve.group(0)}"


def documentation():
    fichiers = [RACINE / "README.md", RACINE / "MANUEL_UTILISATION.md", RACINE / "installateur" / "LISEZMOI.md"]
    fichiers += sorted(DOCS.rglob("*.md")) + PAGES_DOCS
    fichiers += sorted((RACINE / "notes-de-version").glob("*.md"))
    return [f for f in fichiers if f.is_file()]


@pytest.mark.skipif(not DOCS.is_dir(), reason="docs/ absent (conteneur, dossier installé)")
def test_documentation_sans_chemin_personnel():
    chemin = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]+(?!runneradmin\b|<)[^\\/\s`|]+", re.IGNORECASE)
    for fichier in documentation():
        trouve = chemin.search(fichier.read_text(encoding="utf-8"))
        assert not trouve, f"{fichier.relative_to(RACINE)} : {trouve.group(0)}"
