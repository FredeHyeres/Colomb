"""Titre de la page et bouton « Ajouter » après un changement de langue.

Bug présent sur main : index.html porte data-i18n="nav.dashboard" sur le titre
et data-i18n="common.add" sur le bouton. Au changement de langue,
applyTranslations() les remettait, quelle que soit la page affichée : sur la
page Pigeons en néerlandais, le titre devenait « Dashboard » et le bouton
« + Toevoegen ». La page introuvable (404) était aussi remplacée par le
contenu de la page précédente.

Test statique (pas d'outil de test JavaScript dans le projet) ; le
comportement a été vérifié dans le navigateur, page par page, en FR/NL/EN.
"""
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
APP = FRONTEND / "js" / "app.js"
pytestmark = pytest.mark.skipif(not APP.is_file(), reason="frontend absent (conteneur)")


def fonction(js, nom):
    debut = js.index(f"function {nom}(")
    suite = re.search(r"\n}\n", js[debut:])
    return js[debut:debut + suite.end()]


def app():
    return APP.read_text(encoding="utf-8").replace("\r\n", "\n")


def test_la_cle_du_titre_suit_la_page():
    js = app()
    assert "el.setAttribute('data-i18n', cle)" in fonction(js, "afficherLibelle")
    nav = fonction(js, "navigateTo")
    assert "afficherLibelle(document.getElementById('page-title'), pages[page].titleKey)" in nav
    assert "afficherLibelle(btnAdd, pages[page].addLabelKey)" in nav
    assert ".textContent = t(" not in nav          # plus de texte posé sans sa clé
    assert "afficherLibelle(document.getElementById('page-title'), 'error.not_found_title')" in fonction(js, "show404")


def test_changement_de_langue_sur_la_page_introuvable():
    js = app()
    gestion = js[js.index("document.addEventListener('i18n:changed'"):]
    gestion = gestion[:gestion.index("});") + 3]
    assert "if (pageIntrouvable) show404();" in gestion
    assert "pageIntrouvable = true;" in fonction(js, "show404")
    assert "pageIntrouvable = false;" in fonction(js, "navigateTo")
