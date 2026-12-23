"""Pages : carte « Sauvegarde » de Mon Élevage (js/sauvegarde.js) et textes
dans les trois langues."""
import json
import re
from pathlib import Path

import pytest

import copies_auto

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
pytestmark = pytest.mark.skipif(not FRONTEND.is_dir(), reason="pages web absentes (conteneur Docker)")


def lire(chemin):
    return (FRONTEND / chemin).read_text(encoding="utf-8")


def locales():
    return {lang: json.loads(lire(f"locales/{lang}.json")) for lang in ("fr", "nl", "en")}


def cherche(dictionnaire, cle):
    for partie in cle.split("."):
        if not isinstance(dictionnaire, dict) or partie not in dictionnaire:
            return None
        dictionnaire = dictionnaire[partie]
    return dictionnaire


def test_script_charge_avant_mon_elevage():
    page = lire("index.html")
    ordre = [page.index(f'src="js/{nom}.js"') for nom in ("config", "i18n", "sauvegarde", "eleveur")]
    assert ordre == sorted(ordre)
    assert 'id="carte-sauvegarde"' in lire("js/eleveur.js")
    assert "Sauvegarde.afficherCarte" in lire("js/eleveur.js")


def test_carte_seulement_en_mode_bureau():
    script = lire("js/sauvegarde.js")
    assert "if (!conteneur || !(await modeBureau())) return;" in script
    assert "mode === 'bureau'" in script


def test_toutes_les_cles_existent_dans_les_trois_langues():
    script = lire("js/sauvegarde.js")
    cles = set(re.findall(r"t\('(sauvegarde\.[a-z_.]+)'", script)) | {"sauvegarde.rien_modifie"}
    cles |= {f"sauvegarde.type_copie.{t}" for t in ("quotidienne", "avant_migration", "avant_reset", "autre")}
    cles |= {f"sauvegarde.etat_copie.{e}" for e in ("illisible", "trop_recente")}
    assert len(cles) > 30
    for lang, textes in locales().items():
        manquantes = sorted(c for c in cles if cherche(textes, c) is None)
        assert not manquantes, (lang, manquantes)
    # Mêmes clés partout, mêmes paramètres {…} dans chaque texte
    fr = locales()["fr"]["sauvegarde"]
    for lang in ("nl", "en"):
        autre = locales()[lang]["sauvegarde"]

        def parcourir(a, b, chemin=""):
            assert set(a) == set(b), (lang, chemin)
            for k in a:
                if isinstance(a[k], dict):
                    parcourir(a[k], b[k], f"{chemin}.{k}")
                else:
                    assert set(re.findall(r"\{\w+\}", a[k])) == set(re.findall(r"\{\w+\}", b[k])), (lang, chemin, k)
        parcourir(fr, autre)


def test_types_de_copies_tous_traduits():
    textes = locales()["fr"]["sauvegarde"]["type_copie"]
    for motif in ("quotidienne", "avant-migration-v1-vers-v2", "avant-reset", "inconnu"):
        assert copies_auto.type_copie(motif) in textes


def test_erreurs_traduites_par_l_interface():
    i18n = lire("js/i18n.js")
    assert "detail.code === 'sauvegarde'" in i18n and "sauvegarde.erreurs." in i18n


def test_assistant_propose_de_restaurer_en_mode_bureau():
    page = lire("setup.html")
    # Lien caché par défaut, dans l'étape 1, textes traduits
    bloc = page[page.index('id="setup-step-1"'):page.index('id="setup-step-2"')]
    assert 'id="setup-restaurer" hidden' in bloc
    assert 'data-i18n="sauvegarde.assistant_question"' in bloc
    assert 'data-i18n="sauvegarde.assistant_lien"' in bloc
    assert 'id="setup-restaurer-fichier"' in bloc and 'type="file"' in bloc
    ordre = [page.index(f'src="js/{nom}.js"') for nom in ("i18n", "sauvegarde", "setup")]
    assert ordre == sorted(ordre)
    script = lire("js/setup.js")
    assert "Sauvegarde.modeBureau().then(bureau => { blocRestaurer.hidden = !bureau; })" in script
    assert "Sauvegarde.restaurer(" in script and "'index.html'" in script
