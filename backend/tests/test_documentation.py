"""Documentation publique de Colomb : page GitHub (docs/), README, notes de
version.

- aucune mesure d'audience ni traceur chargé sans l'accord du visiteur sur
  les pages de docs/ ;
- page GitHub : bouton principal vers la dernière version publiée, installation
  Windows avant Docker, aucune affirmation « seul logiciel » ;
- pas d'« intelligence artificielle » dans les présentations (page GitHub,
  accroche du README, manuel) : les conseils viennent de règles écrites d'avance ;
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


@pytest.mark.skipif(not (DOCS / "index.html").is_file(), reason="docs/ absent (conteneur, dossier installé)")
def test_presentations_sans_intelligence_artificielle():
    """Les conseils de Colomb viennent de règles écrites d'avance : la page
    GitHub et l'accroche du README ne parlent pas d'IA (le logo, lui, est
    bien « créé avec une intelligence artificielle »)."""
    page = (DOCS / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"\bI\.?A\b|\bAI\b|AI-|intelligen|XAI", page), "mention d'IA sur la page GitHub"
    readme = (RACINE / "README.md").read_text(encoding="utf-8")
    accroche = next(ligne for ligne in readme.splitlines() if ligne.startswith("> "))
    assert not re.search(r"intelligence artificielle|\bIA\b", accroche), accroche
    manuel = (RACINE / "MANUEL_UTILISATION.md").read_text(encoding="utf-8")
    assert "recommandations par intelligence artificielle" not in manuel
    assert "par intelligence artificielle" not in manuel


@pytest.mark.skipif(not (DOCS / "index.html").is_file(), reason="docs/ absent (conteneur, dossier installé)")
def test_page_github_neerlandais_adviezen_met_uitleg():
    page = (DOCS / "index.html").read_text(encoding="utf-8")
    assert page.count('data-lang="nl">Adviezen met uitleg</span>') == 2      # carte et tableau
    assert "uitgelegde" not in page.lower()
