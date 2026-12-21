"""Tests de l'API de consanguinité des couples (routers/couples.py).

La base est remplacée par une généalogie en mémoire : seuls l'ordre des
routes, les codes d'erreur et la forme des réponses sont vérifiés ici.
Lancement depuis backend/ (dans le conteneur) : python -m pytest
"""
from types import SimpleNamespace

import pytest

try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from database import get_db
    from routers import couples
except Exception as exc:  # configuration de la base absente (hors Docker)
    pytest.skip(f"API non importable hors Docker : {exc}", allow_module_level=True)

from services.consanguinite import Genealogie


def demo():
    parents = {
        "Sultan": (None, None), "Perle": (None, None),
        "Champion": ("Sultan", "Perle"), "Diamant": ("Sultan", "Perle"),
        "Eclair": ("Champion", "Diamant"), "Comete": ("Champion", "Diamant"),
        "Hermes": (None, None), "Zephyr": (None, None),
        "Boucle1": ("Boucle2", None), "Boucle2": ("Boucle1", None),
    }
    return Genealogie(parents, {k: k.upper() for k in parents})


@pytest.fixture
def client(monkeypatch):
    async def charger(db):
        return demo()

    async def pas_de_base():
        yield None

    monkeypatch.setattr(couples, "charger_genealogie", charger)
    app = FastAPI()
    app.include_router(couples.router)
    app.dependency_overrides[get_db] = pas_de_base
    return TestClient(app)


def simuler(client, male, femelle):
    return client.get("/couples/simulation", params={"male_id": male, "femelle_id": femelle})


def test_simulation_eclair_comete(client):
    r = simuler(client, "Eclair", "Comete")
    assert r.status_code == 200
    corps = r.json()
    assert corps["coefficient"] == pytest.approx(0.375)
    assert corps["niveau"] == "tres_elevee"
    assert corps["lien"] == "freres"
    assert {a["matricule"] for a in corps["ancetres_communs"]} == {
        "CHAMPION", "DIAMANT", "SULTAN", "PERLE",
    }
    # Parents, grands-parents et arrière-grands-parents tous connus.
    assert (corps["completude"]["connus"], corps["completude"]["total"]) == (14, 14)


def test_simulation_hermes_zephyr(client):
    corps = simuler(client, "Hermes", "Zephyr").json()
    assert corps["coefficient"] == 0
    assert corps["niveau"] == "faible"
    assert corps["lien"] is None
    assert corps["ancetres_communs"] == []


def test_simulation_pigeon_inconnu(client):
    assert simuler(client, "Fantome", "Comete").status_code == 404
    assert simuler(client, "Eclair", "Fantome").status_code == 404


def test_simulation_parametre_manquant(client):
    assert client.get("/couples/simulation", params={"male_id": "Eclair"}).status_code == 422


def test_simulation_boucle(client):
    r = simuler(client, "Boucle1", "Boucle2")
    assert r.status_code == 409
    assert "BOUCLE" in r.json()["detail"]


def couple(male, femelle):
    return SimpleNamespace(male_id=male, femelle_id=femelle)


def test_consanguinite_jeunes_pour_la_liste():
    g = demo()
    assert couples._consanguinite_jeunes(couple("Champion", "Diamant"), g) == {
        "coefficient": pytest.approx(0.25), "niveau": "tres_elevee",
    }
    assert couples._consanguinite_jeunes(couple("Hermes", "Zephyr"), g) == {
        "coefficient": 0, "niveau": "faible",
    }
    assert couples._consanguinite_jeunes(couple("Fantome", "Zephyr"), g) is None
    assert couples._consanguinite_jeunes(couple("Boucle1", "Boucle2"), g) == {"erreur": "boucle"}


# ── Matrice d'accouplement ────────────────────────────────────────────────────

from models.pigeon import Sexe, Statut  # noqa: E402  (après le skip hors Docker)


def candidat(nom, sexe, statut=Statut.reproducteur):
    return SimpleNamespace(
        id=nom, matricule=nom.upper(), sexe=sexe, statut=statut, couleur_plumage=None,
    )


@pytest.fixture
def matrice(client, monkeypatch):
    """Client dont la base propose 3 mâles, 3 femelles et un couple actif.
    `appels` garde la valeur du filtre « reproducteurs seulement »."""
    appels = []

    async def candidats(db, reproducteurs):
        appels.append(reproducteurs)
        males = [candidat(n, Sexe.male) for n in ("Eclair", "Hermes", "Boucle1")]
        femelles = [candidat(n, Sexe.femelle) for n in ("Comete", "Zephyr", "Boucle2")]
        return males, femelles

    async def couples_actifs(db):
        return {("Hermes", "Zephyr"): "couple-hz"}

    monkeypatch.setattr(couples, "_candidats_matrice", candidats)
    monkeypatch.setattr(couples, "_couples_actifs", couples_actifs)
    return client, appels


def test_matrice_forme(matrice):
    client, appels = matrice
    r = client.get("/couples/matrice")
    assert r.status_code == 200  # et non capté par /couples/{couple_id}
    corps = r.json()
    assert [m["matricule"] for m in corps["males"]] == ["ECLAIR", "HERMES", "BOUCLE1"]
    assert [f["matricule"] for f in corps["femelles"]] == ["COMETE", "ZEPHYR", "BOUCLE2"]
    assert corps["males"][0]["statut"] == "reproducteur"
    assert len(corps["cellules"]) == 3 and all(len(ligne) == 3 for ligne in corps["cellules"])
    assert appels == [False]


def test_matrice_cellules(matrice):
    client, _ = matrice
    cellules = client.get("/couples/matrice").json()["cellules"]
    eclair_comete = cellules[0][0]
    assert eclair_comete["coefficient"] == pytest.approx(0.375)
    assert eclair_comete["niveau"] == "tres_elevee"
    assert eclair_comete["fiable"] is True
    assert "couple_id" not in eclair_comete
    # Hermès et Zéphyr sans ascendance : pedigree des jeunes connu à 2/14.
    assert cellules[1][1] == {
        "coefficient": 0, "niveau": "faible", "fiable": False, "couple_id": "couple-hz",
    }
    # Une boucle ne touche que les paires qui la contiennent.
    assert cellules[2][2] == {"erreur": "boucle"}
    assert cellules[2][1]["erreur"] == "boucle"
    assert cellules[1][2] == {"erreur": "boucle"}
    assert cellules[0][1]["niveau"] == "faible"


def test_matrice_filtre_reproducteurs(matrice):
    client, appels = matrice
    assert client.get("/couples/matrice", params={"reproducteurs": "true"}).status_code == 200
    assert appels == [True]


def test_matrice_statuts_exclus():
    assert set(couples.STATUTS_HORS_MATRICE) == {Statut.perdu, Statut.decede, Statut.ancetre}
