"""Catalogue de base (ingrédients, suppléments, mélanges, plans alimentaires) :
rechargé au démarrage seulement s'il est ENTIÈREMENT vide, jamais parce qu'il
n'y a aucun pigeon. Ce que l'utilisateur en a supprimé ne revient pas.

Sur main, le démarrage relançait le seed dès que la base n'avait aucun
pigeon : un ingrédient, un mélange ou un plan supprimé revenait au démarrage
suivant. SQLite, et PostgreSQL si COLOMB_TEST_PG_URL est défini.
"""
import asyncio
import json
import sqlite3
from contextlib import closing

import pytest
from sqlalchemy import delete, func, insert, select

import config_manager
import models  # noqa: F401
from database import Base
from test_seeds import CATALOGUE

T = Base.metadata.tables


def run(coro):
    return asyncio.run(coro)


async def comptes(moteur):
    async with moteur.connect() as conn:
        return {nom: await conn.scalar(select(func.count()).select_from(T[nom])) for nom in CATALOGUE}


async def noms(moteur, table):
    async with moteur.connect() as conn:
        return set((await conn.scalars(select(T[table].c.name))).all())


async def supprimer(moteur, table, *noms_a_supprimer):
    async with moteur.begin() as conn:
        requete = delete(T[table])
        if noms_a_supprimer:
            requete = requete.where(T[table].c.name.in_(noms_a_supprimer))
        await conn.execute(requete)


async def vider_le_catalogue(moteur, sauf=()):
    async with moteur.begin() as conn:
        await conn.execute(delete(T["nutrition_assignments"]))
        await conn.execute(delete(T["feed_mix_ingredients"]))
        for nom in ("nutrition_plans", "feed_mixes", "feed_ingredients", "supplements"):
            if nom not in sauf:
                await conn.execute(delete(T[nom]))


def test_base_vide_catalogue_charge(moteur_base):
    assert run(config_manager.catalogue_vide(moteur_base))
    assert run(config_manager.charger_catalogue_si_vide("fr", moteur_base)) is True
    assert run(comptes(moteur_base)) == CATALOGUE
    assert not run(config_manager.catalogue_vide(moteur_base))


def test_ce_qui_a_ete_supprime_ne_revient_pas(moteur_base):
    run(config_manager.charger_catalogue_si_vide("fr", moteur_base))
    supplement = sorted(run(noms(moteur_base, "supplements")))[0]
    plan = sorted(run(noms(moteur_base, "nutrition_plans")))[0]
    run(supprimer(moteur_base, "supplements", supplement))
    run(supprimer(moteur_base, "nutrition_plans", plan))
    avant = run(comptes(moteur_base))

    # Aucun pigeon dans la base : sur main, le seed était relancé ici.
    for _ in range(2):
        assert run(config_manager.charger_catalogue_si_vide("fr", moteur_base)) is False
    assert run(comptes(moteur_base)) == avant
    assert supplement not in run(noms(moteur_base, "supplements"))
    assert plan not in run(noms(moteur_base, "nutrition_plans"))


@pytest.mark.parametrize("reste", ["feed_ingredients", "supplements", "feed_mixes", "nutrition_plans"])
def test_une_seule_partie_restante_suffit(moteur_base, reste):
    """Tout est supprimé sauf une partie du catalogue : rien n'est rechargé."""
    run(config_manager.charger_catalogue_si_vide("fr", moteur_base))
    sauf = {reste} | ({"feed_ingredients"} if reste == "feed_mixes" else set())
    if reste == "nutrition_plans":
        sauf |= {"feed_mixes", "feed_ingredients"}      # un plan peut désigner un mélange
    run(vider_le_catalogue(moteur_base, sauf=sauf))
    avant = run(comptes(moteur_base))
    assert run(config_manager.charger_catalogue_si_vide("fr", moteur_base)) is False
    assert run(comptes(moteur_base)) == avant


def test_entierement_vide_recharge_meme_avec_des_pigeons(moteur_base):
    run(config_manager.charger_catalogue_si_vide("nl", moteur_base))

    async def ajouter_pigeon():
        async with moteur_base.begin() as conn:
            await conn.execute(insert(T["pigeons"]).values(id="P1", matricule="BE-25-1", annee_naissance=2025,
                                                           sexe="male"))
    run(ajouter_pigeon())
    run(vider_le_catalogue(moteur_base))
    assert run(config_manager.catalogue_vide(moteur_base))
    assert run(config_manager.charger_catalogue_si_vide("nl", moteur_base)) is True
    assert run(comptes(moteur_base)) == CATALOGUE


# --- Avec le vrai lanceur (mode bureau) -----------------------------------------

def test_au_demarrage_de_colomb(tmp_path):
    """Base sans pigeon, configuration existante : le catalogue est chargé au
    premier démarrage, puis ce que l'utilisateur supprime ne revient pas."""
    from donnees_essai import creer_donnees
    from test_lanceur import arreter, attendre_colomb, lancer, port_libre

    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    d = creer_donnees(local / "Colomb", nom="Lefèvre", pigeons=0, photos=0, lang="fr", graine=1, catalogue=False)

    def demarrer_puis_arreter():
        port = port_libre()
        colomb = lancer(local, port, tmp_path)
        try:
            attendre_colomb(port, colomb)
        finally:
            code, sortie = arreter(colomb)
        assert code == 0, sortie

    def lire(requete):
        with closing(sqlite3.connect(d.base)) as c:
            return c.execute(requete).fetchall()

    demarrer_puis_arreter()
    assert lire("SELECT count(*) FROM pigeons") == [(0,)]
    assert lire("SELECT count(*) FROM nutrition_plans") == [(CATALOGUE["nutrition_plans"],)]

    with closing(sqlite3.connect(d.base)) as c, c:
        c.execute("DELETE FROM supplements WHERE name = (SELECT min(name) FROM supplements)")
        c.execute("DELETE FROM nutrition_plans WHERE name = (SELECT min(name) FROM nutrition_plans)")
    restants = lire("SELECT (SELECT count(*) FROM supplements), (SELECT count(*) FROM nutrition_plans)")
    assert restants == [(CATALOGUE["supplements"] - 1, CATALOGUE["nutrition_plans"] - 1)]
    assert json.loads(d.config.read_text(encoding="utf-8"))["lang"] == "fr"

    demarrer_puis_arreter()
    assert lire("SELECT (SELECT count(*) FROM supplements), (SELECT count(*) FROM nutrition_plans)") == restants
