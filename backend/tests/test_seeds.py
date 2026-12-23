"""Seeds de catalogue (seed_fr/nl/en) et de démo (seed_demo_fr/nl/en) sur une
vraie base : SQLite, et PostgreSQL si COLOMB_TEST_PG_URL est défini.

- chargement complet, puis relance sans doublon ni modification ;
- valeurs par défaut remplies (created_at, date_creation, titre_propriete) ;
- une seule transaction : une erreur en cours de route n'enregistre rien ;
- moteur passé en paramètre, y compris avec schema_translate_map (branche demo).
"""
import asyncio
import importlib

import pytest
from sqlalchemy import event, func, select, text

import models  # noqa: F401  (peuple Base.metadata avec tous les modèles)
from database import Base

LANGUES = ["fr", "nl", "en"]

CATALOGUE = {"feed_ingredients": 14, "supplements": 9, "feed_mixes": 7, "nutrition_plans": 15}
DEMO = {
    "eleveur": 1, "lignees": 6, "pigeons": 32, "couples": 5, "nichees": 8, "sante": 51,
    "performances": 122, "training_sessions": 10, "pigeon_training_results": 60,
    "nutrition_assignments": 14,
}


def run(coro):
    return asyncio.run(coro)


def seed(nom):
    return importlib.import_module(nom)


async def compter_tout(moteur):
    async with moteur.connect() as conn:
        return {nom: await conn.scalar(select(func.count()).select_from(t))
                for nom, t in Base.metadata.tables.items()}


def non_vides(comptes):
    return {nom: n for nom, n in comptes.items() if n}


@pytest.mark.parametrize("langue", LANGUES)
def test_catalogue_charge_deux_fois_sans_doublon(moteur_base, langue):
    run(seed(f"seed_{langue}").main(moteur_base))
    premier = run(compter_tout(moteur_base))
    assert non_vides(premier) == CATALOGUE

    run(seed(f"seed_{langue}").main(moteur_base))
    assert run(compter_tout(moteur_base)) == premier


@pytest.mark.parametrize("langue", LANGUES)
def test_demo_chargee_deux_fois_sans_doublon(moteur_base, langue, capsys):
    run(seed(f"seed_{langue}").main(moteur_base))
    run(seed(f"seed_demo_{langue}").main(moteur_base))
    premier = run(compter_tout(moteur_base))
    # La démo réutilise les ingrédients, mélanges et plans de même nom du catalogue.
    assert non_vides(premier) == {**CATALOGUE, **DEMO}

    capsys.readouterr()
    run(seed(f"seed_demo_{langue}").main(moteur_base))
    assert "BE-2018-101010" in capsys.readouterr().out   # « démo déjà chargée »
    assert run(compter_tout(moteur_base)) == premier


@pytest.mark.parametrize("langue", LANGUES)
def test_demo_seule_sur_base_vide(moteur_base, langue):
    run(seed(f"seed_demo_{langue}").main(moteur_base))
    comptes = non_vides(run(compter_tout(moteur_base)))
    assert comptes == {**DEMO, "feed_ingredients": 12, "supplements": 5,
                       "feed_mixes": 5, "nutrition_plans": 2}


@pytest.mark.parametrize("langue", LANGUES)
def test_valeurs_par_defaut_remplies_dans_la_demo(moteur_base, langue):
    run(seed(f"seed_{langue}").main(moteur_base))
    run(seed(f"seed_demo_{langue}").main(moteur_base))

    async def vides():
        resultats = {}
        async with moteur_base.connect() as conn:
            for nom, t in Base.metadata.tables.items():
                for colonne in ("created_at", "date_creation", "titre_propriete"):
                    if colonne in t.c:
                        n = await conn.scalar(select(func.count()).select_from(t)
                                              .where(t.c[colonne].is_(None)))
                        resultats[f"{nom}.{colonne}"] = n
            pigeons = Base.metadata.tables["pigeons"]
            resultats["pigeons sans titre de propriété"] = await conn.scalar(
                select(func.count()).select_from(pigeons).where(pigeons.c.titre_propriete.is_not(True)))
        return resultats
    resultats = run(vides())
    assert "pigeons.titre_propriete" in resultats and "nutrition_assignments.created_at" in resultats
    assert {k: n for k, n in resultats.items() if n} == {}


def test_demo_garde_la_fiche_eleveur_existante(moteur_base):
    eleveur = Base.metadata.tables["eleveur"]

    async def creer_fiche():
        async with moteur_base.begin() as conn:
            await conn.execute(eleveur.insert().values(id="moi", nom="Ma fiche"))
    run(creer_fiche())
    run(seed("seed_demo_fr").main(moteur_base))

    async def fiches():
        async with moteur_base.connect() as conn:
            return (await conn.execute(select(eleveur.c.id, eleveur.c.nom))).all()
    assert [tuple(f) for f in run(fiches())] == [("moi", "Ma fiche")]


def test_erreur_pendant_la_demo_n_enregistre_rien(moteur_base, monkeypatch):
    module = seed("seed_demo_fr")
    inserer = module.inserer

    async def inserer_en_panne(conn, nom_table, **valeurs):
        if nom_table == "nutrition_assignments":   # toute dernière étape
            raise RuntimeError("panne simulée")
        return await inserer(conn, nom_table, **valeurs)
    monkeypatch.setattr(module, "inserer", inserer_en_panne)

    with pytest.raises(RuntimeError, match="panne simulée"):
        run(module.main(moteur_base))
    assert non_vides(run(compter_tout(moteur_base))) == {}


def test_erreur_pendant_le_catalogue_n_enregistre_rien(moteur_base, monkeypatch):
    module = seed("seed_fr")
    original = module.id_existant_ou_inserer

    async def en_panne(conn, nom_table, cle, **valeurs):
        if nom_table == "nutrition_plans":
            raise RuntimeError("panne simulée")
        return await original(conn, nom_table, cle, **valeurs)
    monkeypatch.setattr(module, "id_existant_ou_inserer", en_panne)

    with pytest.raises(RuntimeError, match="panne simulée"):
        run(module.main(moteur_base))
    assert non_vides(run(compter_tout(moteur_base))) == {}


def test_moteur_avec_schema_translate_map(moteur_base, tmp_path):
    """Comme la branche demo : les tables d'un schéma par langue, via un moteur
    portant schema_translate_map={None: schéma}."""
    schema = "demo_fr"
    if moteur_base.dialect.name == "sqlite":
        # SQLite : un « schéma » est une base attachée.
        fichier = (tmp_path / "demo_fr.db").as_posix()

        def attacher(connexion_dbapi, _):
            connexion_dbapi.cursor().execute(f"ATTACH DATABASE '{fichier}' AS {schema}")
        event.listen(moteur_base.sync_engine, "connect", attacher)
    else:
        async def creer_schema():
            async with moteur_base.begin() as conn:
                await conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
                await conn.execute(text(f'CREATE SCHEMA "{schema}"'))
        run(creer_schema())

    traduit = moteur_base.execution_options(schema_translate_map={None: schema})

    async def creer_tables():
        async with traduit.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
    try:
        run(creer_tables())
        run(seed("seed_fr").main(traduit))
        run(seed("seed_demo_fr").main(traduit))
        run(seed("seed_demo_fr").main(traduit))

        dans_le_schema = non_vides(run(compter_tout(traduit)))
        hors_schema = non_vides(run(compter_tout(moteur_base)))
        assert dans_le_schema == {**CATALOGUE, **DEMO}
        assert hors_schema == {}
    finally:
        if moteur_base.dialect.name == "postgresql":
            async def supprimer_schema():
                async with moteur_base.begin() as conn:
                    await conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
            run(supprimer_schema())
