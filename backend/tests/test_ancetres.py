"""Tests de l'ajout d'un parent depuis l'arbre (routers/pigeons.py, livrable 6).

La base est remplacée par des pigeons en mémoire et une session factice :
seuls les contrôles, les codes d'erreur et la forme des réponses sont
vérifiés ici. Lancement depuis backend/ (dans le conteneur) : python -m pytest
"""
from types import SimpleNamespace

import pytest

try:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from database import get_db
    from routers import pigeons
except Exception as exc:  # configuration de la base absente (hors Docker)
    pytest.skip(f"API non importable hors Docker : {exc}", allow_module_level=True)

from models.pigeon import Sexe, Statut  # noqa: E402  (après le skip hors Docker)
from services.consanguinite import Genealogie  # noqa: E402


def pigeon(nom, sexe, pere=None, mere=None, statut=Statut.reproducteur):
    return SimpleNamespace(
        id=nom, matricule=nom.upper(), annee_naissance=2020, sexe=sexe,
        statut=statut, pere_id=pere, mere_id=mere, couleur_plumage=None,
        colombier_case=None, notes=None, lignee_id=None, photo=None, date_creation=None,
    )


class SessionFactice:
    def __init__(self):
        self.ajoutes, self.commits = [], 0

    def add(self, objet):
        self.ajoutes.append(objet)

    async def flush(self):
        pass

    async def commit(self):
        self.commits += 1

    async def refresh(self, objet):
        pass


@pytest.fixture
def env(monkeypatch):
    stock = {p.id: p for p in [
        pigeon("Champion", Sexe.male),
        pigeon("Diamant", Sexe.femelle),
        pigeon("Eclair", Sexe.male, "Champion", "Diamant"),
        pigeon("Hermes", Sexe.male),
        pigeon("Zephyr", Sexe.femelle),
    ]}
    session = SessionFactice()

    async def par_id(db, pid):
        return stock.get(pid)

    async def par_matricule(db, matricule):
        return next((p for p in stock.values() if p.matricule.lower() == matricule.lower()), None)

    async def charger(db):
        parents = {p.id: (p.pere_id, p.mere_id) for p in stock.values()}
        return Genealogie(parents, {p.id: p.matricule for p in stock.values()})

    async def fournir_session():
        yield session

    monkeypatch.setattr(pigeons, "_pigeon_par_id", par_id)
    monkeypatch.setattr(pigeons, "_pigeon_par_matricule", par_matricule)
    monkeypatch.setattr(pigeons, "charger_genealogie", charger)
    app = FastAPI()
    app.include_router(pigeons.router)
    app.dependency_overrides[get_db] = fournir_session
    return SimpleNamespace(client=TestClient(app), stock=stock, session=session)


def ajouter(env, enfant, **corps):
    return env.client.post(f"/pigeons/{enfant}/parent", json=corps)


def test_creation_du_pere(env):
    r = ajouter(env, "Hermes", role="pere", matricule="  BE-1998-0042 ", annee_naissance=1998)
    assert r.status_code == 200
    corps = r.json()
    assert corps["cree"] is True
    parent = corps["parent"]
    assert parent["matricule"] == "BE-1998-0042"
    assert parent["sexe"] == "male"
    assert parent["statut"] == "ancetre"
    assert parent["annee_naissance"] == 1998
    assert env.stock["Hermes"].pere_id == parent["id"]
    assert [p.id for p in env.session.ajoutes] == [parent["id"]]
    assert env.session.commits == 1


def test_creation_de_la_mere_imposee_femelle(env):
    r = ajouter(env, "Hermes", role="mere", matricule="NL-1999-7", annee_naissance=1999)
    assert r.status_code == 200
    assert r.json()["parent"]["sexe"] == "femelle"
    assert env.stock["Hermes"].mere_id == r.json()["parent"]["id"]


def test_lien_vers_un_pigeon_existant(env):
    r = ajouter(env, "Hermes", role="mere", matricule="zephyr")
    assert r.status_code == 200
    corps = r.json()
    assert corps["cree"] is False
    assert corps["parent"]["id"] == "Zephyr"
    assert corps["parent"]["statut"] == "reproducteur"
    assert env.stock["Hermes"].mere_id == "Zephyr"
    assert env.session.ajoutes == []


def test_parent_deja_connu(env):
    r = ajouter(env, "Eclair", role="pere", matricule="BE-1998-0042", annee_naissance=1998)
    assert r.status_code == 409
    assert env.stock["Eclair"].pere_id == "Champion"
    assert env.session.commits == 0


def test_mauvais_sexe(env):
    r = ajouter(env, "Hermes", role="pere", matricule="ZEPHYR")
    assert r.status_code == 400
    assert "ZEPHYR" in r.json()["detail"]
    assert env.stock["Hermes"].pere_id is None


def test_boucle_refusee(env):
    # Éclair est le fils de Champion : il ne peut pas devenir son père.
    r = ajouter(env, "Champion", role="pere", matricule="ECLAIR")
    assert r.status_code == 400
    assert "Boucle" in r.json()["detail"]
    assert env.stock["Champion"].pere_id is None


def test_propre_parent_refuse(env):
    r = ajouter(env, "Hermes", role="pere", matricule="HERMES")
    assert r.status_code == 400


def test_annee_requise_pour_creer(env):
    r = ajouter(env, "Hermes", role="pere", matricule="BE-1998-0042")
    assert r.status_code == 422
    assert env.session.ajoutes == []


def test_enfant_inconnu(env):
    assert ajouter(env, "Personne", role="pere", matricule="X", annee_naissance=2000).status_code == 404


@pytest.mark.parametrize("corps", [
    {"role": "oncle", "matricule": "X", "annee_naissance": 2000},
    {"role": "pere", "matricule": "   ", "annee_naissance": 2000},
    {"role": "pere", "matricule": "X", "annee_naissance": 1700},
])
def test_requete_invalide(env, corps):
    assert ajouter(env, "Hermes", **corps).status_code == 422


def test_statut_ancetre():
    assert Statut("ancetre") is Statut.ancetre
