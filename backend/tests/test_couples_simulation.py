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
