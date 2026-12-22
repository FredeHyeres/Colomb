"""Fiche PDF d'un pigeon (frontend/js/fiche-pdf.js) : libellés traduits.

Test statique : chaque clé utilisée existe en FR, NL et EN, et plus aucun
libellé français n'est écrit en dur dans le PDF (ils l'étaient sans accents :
« Annee », « Pere », « Sante »…). Le rendu réel a été vérifié dans le navigateur.
"""
import json
import re
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
FICHE = FRONTEND / "js" / "fiche-pdf.js"
pytestmark = pytest.mark.skipif(not FICHE.is_file(), reason="frontend absent (conteneur)")

LANGUES = ("fr", "nl", "en")
STATUTS = ("actif", "reproducteur", "concours", "perdu", "retraite", "decede", "ancetre")
CHAMPS = ("annee", "sexe", "statut", "case", "couleur", "lignee")


def source():
    return FICHE.read_text(encoding="utf-8")


def textes(langue):
    return json.loads((FRONTEND / "locales" / f"{langue}.json").read_text(encoding="utf-8"))


def valeur(d, cle):
    for partie in cle.split("."):
        d = d[partie]
    return d


def cles_utilisees():
    js = source()
    cles = set(re.findall(r"\bt\('([\w.]+)'", js))
    # Clés construites : champs de la grille et statuts.
    assert "t(`pigeons.detail.field.${cle}`)" in js and "status.${pigeon.statut}" in js
    cles |= {f"pigeons.detail.field.{c}" for c in CHAMPS}
    cles |= {f"status.{s}" for s in STATUTS}
    return cles


@pytest.mark.parametrize("langue", LANGUES)
def test_toutes_les_cles_existent(langue):
    d = textes(langue)
    cles = cles_utilisees()
    assert len(cles) > 25
    manquantes = []
    for cle in sorted(cles):
        try:
            v = valeur(d, cle)
        except (KeyError, TypeError):
            manquantes.append(cle)
            continue
        assert isinstance(v, str) or set(v) == {"one", "other"}, cle
    assert manquantes == []
    assert all("{count}" in v for v in d["fiche_pdf"]["autres"].values())
    assert "{date}" in d["fiche_pdf"]["fiche_du"] and "{numero}" in d["fiche_pdf"]["licence"]


def test_grille_couvre_tous_les_champs():
    js = source()
    for champ in CHAMPS:
        assert f"['{champ}'," in js


def test_francais_avec_accents():
    f = textes("fr")
    assert f["fiche_pdf"]["pere"] == "Père :" and f["fiche_pdf"]["mere"] == "Mère :"
    assert f["fiche_pdf"]["aucune_donnee"] == "Aucune donnée enregistrée"
    assert valeur(f, "pigeons.detail.field.annee") == "Année"
    assert valeur(f, "pigeons.detail.field.lignee") == "Lignée"
    assert valeur(f, "pedigree_pdf.sante") == "Santé"


def test_plus_de_libelle_en_dur():
    js = source()
    anciens = ["'Annee'", "'Lignee'", "'Pere :'", "'Mere :'", "'Sante'", "'Inconnu'", "'Inconnue'",
               "Aucune donnee", "'Vaccin'", "Visite vet.", "Fiche du ", "Imprimer en A5", "'Male'",
               "'Femelle'", "'Performances'", "'Concours'", "toLocaleDateString('fr-FR')",
               "Génération de la fiche", "Fiche PDF téléchargée", "Lic. ", "'2eme'", "'1er'"]
    assert [a for a in anciens if a in js] == []
    assert "ordinalLabel(cl)" in js        # rang dans la langue choisie, comme la page Performances
    # Aucune chaîne littérale française passée directement à doc.text().
    assert re.findall(r"doc\.text\(\s*'[A-Za-zÀ-ÿ][^']*'", js) == []
