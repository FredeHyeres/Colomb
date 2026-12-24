"""Documentation publique de Colomb : page GitHub (docs/), README, notes de
version.

- aucune mesure d'audience ni traceur chargé sans l'accord du visiteur sur
  les pages de docs/ ;
- page GitHub : bouton principal vers la dernière version publiée, installation
  Windows avant Docker, aucune affirmation « seul logiciel » ;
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


@pytest.mark.skipif(not (DOCS / "index.html").is_file(), reason="docs/ absent (conteneur, dossier installé)")
def test_page_github_windows_d_abord_et_sans_affirmation_inverifiable():
    page = (DOCS / "index.html").read_text(encoding="utf-8")
    bouton = re.search(r'<a class="cta" href="([^"]+)"', page)
    assert bouton and bouton.group(1) == "https://github.com/FredeHyeres/Colomb/releases/latest"
    assert "https://github.com/FredeHyeres/Colomb/archive/refs/heads/main.zip" in page
    # Installation : Windows avant Docker, dans les trois langues.
    for windows, docker in (("Sous Windows", "Avec Docker"), ("Onder Windows", "Met Docker"),
                            ("On Windows", "With Docker")):
        assert page.index(windows) < page.index(docker)
    # Plus de « seul logiciel » (impossible à prouver).
    assert not re.search(r"seul logiciel|de enige gratis|the only free", page, re.IGNORECASE)
