"""Tests du calcul de consanguinité (services/consanguinite.py).

Lancement depuis backend/ : python -m pytest
"""
import time

import pytest

from services.consanguinite import (
    CycleGenealogique,
    Genealogie,
    niveau_alerte,
)


def genealogie(**filiations):
    """genealogie(X=("P", "M"), P=(None, None), ...) ; un nom absent des
    clés mais cité comme parent est ajouté comme fondateur."""
    parents = {k: tuple(v) for k, v in filiations.items()}
    for pere, mere in list(parents.values()):
        for x in (pere, mere):
            if x is not None and x not in parents:
                parents[x] = (None, None)
    return Genealogie(parents, {k: k for k in parents})


def somme_contributions(analyse):
    return sum(a.contribution for a in analyse.ancetres_communs)


def resume(analyse):
    return {a.id: (a.contribution, a.chemins) for a in analyse.ancetres_communs}


# ── Cas de référence ─────────────────────────────────────────────────────────

def test_frere_soeur_donne_25_pourcent():
    g = genealogie(S=("A", "B"), D=("A", "B"), X=("S", "D"))
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == pytest.approx(0.25)
    assert analyse.niveau == "tres_elevee"
    assert resume(analyse) == {
        "A": (pytest.approx(0.125), [(2, 2)]),
        "B": (pytest.approx(0.125), [(2, 2)]),
    }


def test_demi_freres_donne_12_5_pourcent():
    g = genealogie(S=("A", "B"), D=("A", "C"), X=("S", "D"))
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == pytest.approx(0.125)
    assert analyse.niveau == "elevee"
    assert resume(analyse) == {"A": (pytest.approx(0.125), [(2, 2)])}


def test_cousins_germains_donne_6_25_pourcent():
    g = genealogie(
        C1=("A", "B"), C2=("A", "B"),
        S=("C1", "E"), D=("G", "C2"),
        X=("S", "D"),
    )
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == pytest.approx(0.0625)
    assert analyse.niveau == "moderee"
    assert resume(analyse) == {
        "A": (pytest.approx(0.03125), [(3, 3)]),
        "B": (pytest.approx(0.03125), [(3, 3)]),
    }


def test_pere_fille_donne_25_pourcent():
    g = genealogie(D=("A", "B"), X=("A", "D"))
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == pytest.approx(0.25)
    # Le père est lui-même l'ancêtre commun : génération 1 côté père,
    # génération 2 côté mère.
    assert resume(analyse) == {"A": (pytest.approx(0.25), [(1, 2)])}


def test_ancetre_lui_meme_consanguin():
    # Z est issu de frère × sœur (F = 25 %), puis Z est l'ancêtre commun
    # de deux demi-frères : F(X) = (1/2)^3 × (1 + 0,25) = 15,625 %.
    g = genealogie(
        C=("A", "B"), D=("A", "B"), Z=("C", "D"),
        S=("Z", "E"), M=("Z", "G"),
        X=("S", "M"),
    )
    assert g.consanguinite("Z") == pytest.approx(0.25)
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == pytest.approx(0.15625)
    # A et B n'apparaissent que via Z : ce ne sont pas des ancêtres communs
    # au sens de Wright (les chemins passeraient deux fois par Z).
    assert resume(analyse) == {"Z": (pytest.approx(0.15625), [(2, 2)])}


def test_lignees_croisees_donne_zero():
    g = genealogie(S=("A", "B"), D=("C", "E"), X=("S", "D"))
    analyse = g.analyser_pigeon("X")
    assert analyse.coefficient == 0
    assert analyse.niveau == "faible"
    assert analyse.ancetres_communs == []


# ── Données de démonstration ─────────────────────────────────────────────────

def demo():
    return genealogie(
        Champion=("Sultan", "Perle"), Diamant=("Sultan", "Perle"),
        Eclair=("Champion", "Diamant"), Comete=("Champion", "Diamant"),
        Aquilon=("Kronos", "Mistrale"),
    )


def test_demo_eclair_25_pourcent_et_completude_43():
    analyse = demo().analyser_pigeon("Eclair")
    assert analyse.coefficient == pytest.approx(0.25)
    assert (analyse.completude.connus, analyse.completude.total) == (6, 14)
    assert round(analyse.completude.pourcentage) == 43
    assert analyse.completude.fiable is False
    assert set(resume(analyse)) == {"Sultan", "Perle"}


def test_demo_accouplement_eclair_comete_37_5_pourcent():
    analyse = demo().analyser_accouplement("Eclair", "Comete")
    assert analyse.coefficient == pytest.approx(0.375)
    assert resume(analyse) == {
        "Champion": (pytest.approx(0.125), [(2, 2)]),
        "Diamant": (pytest.approx(0.125), [(2, 2)]),
        "Sultan": (pytest.approx(0.0625), [(3, 3), (3, 3)]),
        "Perle": (pytest.approx(0.0625), [(3, 3), (3, 3)]),
    }


def test_demo_aquilon_zero_et_pedigree_peu_complet():
    analyse = demo().analyser_pigeon("Aquilon")
    assert analyse.coefficient == 0
    assert (analyse.completude.connus, analyse.completude.total) == (2, 14)


# ── Parents inconnus ─────────────────────────────────────────────────────────

def test_parents_inconnus():
    g = genealogie(X=(None, None), Y=("A", None))
    for pid in ("X", "Y"):
        analyse = g.analyser_pigeon(pid)
        assert analyse.coefficient == 0
        assert analyse.ancetres_communs == []
    assert g.analyser_pigeon("X").completude.connus == 0
    assert g.analyser_pigeon("Y").completude.connus == 1


def test_parent_absent_du_graphe_est_inconnu():
    g = Genealogie({"X": ("fantome", None)})
    assert g.parents("X") == (None, None)
    assert g.analyser_pigeon("X").coefficient == 0


def test_accouplement_avec_un_parent_inconnu():
    g = demo()
    assert g.analyser_accouplement("Eclair", None).coefficient == 0


# ── Cohérence entre les deux méthodes ────────────────────────────────────────

@pytest.mark.parametrize("pid", ["Eclair", "Comete", "Champion", "Aquilon"])
def test_somme_des_contributions_egale_coefficient(pid):
    analyse = demo().analyser_pigeon(pid)
    assert analyse.chemins_tronques is False
    assert somme_contributions(analyse) == pytest.approx(analyse.coefficient)


def lignee_freres_soeurs(generations):
    """Accouplements frère × sœur répétés : M_t et F_t sont issus de M_(t-1) × F_(t-1)."""
    filiations = {"M0": (None, None), "F0": (None, None)}
    for t in range(1, generations + 1):
        filiations[f"M{t}"] = (f"M{t-1}", f"F{t-1}")
        filiations[f"F{t}"] = (f"M{t-1}", f"F{t-1}")
    return Genealogie(filiations)


def test_freres_soeurs_repetes_suit_la_recurrence_connue():
    # F_t = (1 + 2 F_(t-1) + F_(t-2)) / 4 : 0 ; 0,25 ; 0,375 ; 0,5 ; 0,59375…
    g = lignee_freres_soeurs(6)
    attendus = [0, 0, 0.25, 0.375, 0.5, 0.59375]
    for t, attendu in enumerate(attendus):
        assert g.consanguinite(f"M{t}") == pytest.approx(attendu)
    analyse = g.analyser_pigeon("M5")
    assert analyse.chemins_tronques is False
    assert somme_contributions(analyse) == pytest.approx(analyse.coefficient)


def test_ascendance_tres_profonde_reste_rapide_et_exacte():
    g = lignee_freres_soeurs(40)
    debut = time.perf_counter()
    analyse = g.analyser_pigeon("M40")
    duree = time.perf_counter() - debut
    assert duree < 5
    # Le total reste exact même quand la liste des chemins est tronquée.
    f = [0.0, 0.0]
    for _ in range(2, 41):
        f.append((1 + 2 * f[-1] + f[-2]) / 4)
    assert analyse.coefficient == pytest.approx(f[40])
    assert analyse.chemins_tronques is True


# ── Boucles et filiation ─────────────────────────────────────────────────────

def test_boucle_detectee():
    g = Genealogie({"A": ("B", None), "B": ("A", None), "C": ("A", "B")})
    with pytest.raises(CycleGenealogique):
        g.analyser_pigeon("C")


def test_boucle_ailleurs_ne_gene_pas_les_autres_pigeons():
    g = Genealogie({
        "A": ("B", None), "B": ("A", None),
        "P": (None, None), "M": (None, None), "X": ("P", "M"),
    })
    assert g.analyser_pigeon("X").coefficient == 0


def test_est_ancetre():
    g = demo()
    assert g.est_ancetre("Sultan", "Eclair") is True
    assert g.est_ancetre("Eclair", "Sultan") is False
    assert g.est_ancetre("Kronos", "Eclair") is False
    assert g.est_ancetre("Eclair", "Eclair") is False


def test_est_ancetre_tolere_une_boucle_existante():
    g = Genealogie({"A": ("B", None), "B": ("A", None), "C": (None, None)})
    assert g.est_ancetre("C", "A") is False
    assert g.est_ancetre("A", "A") is True


# ── Lien direct entre le mâle et la femelle d'un couple ──────────────────────

@pytest.mark.parametrize("male, femelle, attendu", [
    ("Eclair", "Comete", "freres"),
    ("Champion", "Comete", "pere_fille"),
    ("Eclair", "Diamant", "mere_fils"),
    ("Sultan", "Comete", "ancetre"),      # grand-père × petite-fille
    ("Eclair", "Perle", "ancetre"),       # petit-fils × grand-mère
    ("Champion", "Diamant", "freres"),
    ("Aquilon", "Comete", None),
    ("Eclair", None, None),
    ("Eclair", "Eclair", None),
])
def test_lien(male, femelle, attendu):
    assert demo().lien(male, femelle) == attendu


def test_lien_demi_freres():
    g = genealogie(A=("P", "M1"), B=("P", "M2"), C=("P2", "M1"), D=("P", None), E=("P", None))
    assert g.lien("A", "B") == "demi_freres"
    assert g.lien("A", "C") == "demi_freres"
    # Mère inconnue des deux côtés : seul le père est un parent commun connu.
    assert g.lien("D", "E") == "demi_freres"


def test_lien_tolere_une_boucle_existante():
    g = Genealogie({"A": ("B", None), "B": ("A", None), "C": (None, None)})
    assert g.lien("C", "A") is None


# ── Niveaux d'alerte ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("coefficient, attendu", [
    (0, "faible"),
    (0.0624, "faible"),
    (0.0625, "moderee"),
    (0.1249, "moderee"),
    (0.125, "elevee"),
    (0.2499, "elevee"),
    (0.25, "tres_elevee"),
    (0.375, "tres_elevee"),
])
def test_niveaux_alerte(coefficient, attendu):
    assert niveau_alerte(coefficient) == attendu
