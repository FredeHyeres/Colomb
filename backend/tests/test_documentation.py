"""Documentation publique de Colomb : page GitHub (docs/), README, notes de
version.

- aucune mesure d'audience ni traceur chargé sans l'accord du visiteur sur
  les pages de docs/ ;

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
