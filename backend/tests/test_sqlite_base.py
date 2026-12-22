"""Base SQLite réelle (mode bureau) : création des tables, clés étrangères,
statut « ancêtre » sans migration."""
import asyncio

import pytest
from sqlalchemy import inspect, select, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.pool import NullPool

import models  # noqa: F401  (peuple Base.metadata avec tous les modèles)
from database import Base, creer_moteur
from migrate_statut_ancetre import ajouter_statut_ancetre
from models import Pigeon
from models.pigeon import Sexe, Statut


def run(coro):
    return asyncio.run(coro)


def url_sqlite(chemin):
    return URL.create("sqlite+aiosqlite", database=str(chemin))


async def creer_tables(moteur):
    async with moteur.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


@pytest.fixture
def moteur(tmp_path):
    m = creer_moteur(url_sqlite(tmp_path / "colomb.db"), poolclass=NullPool)
    run(creer_tables(m))
    yield m
    run(m.dispose())


def test_toutes_les_tables_sont_creees(moteur):
    async def tables():
        async with moteur.connect() as conn:
            return await conn.run_sync(lambda c: set(inspect(c).get_table_names()))
    assert run(tables()) == set(Base.metadata.tables)


def test_creation_relancee_a_chaque_demarrage_sans_erreur(moteur):
    run(creer_tables(moteur))


def test_dossier_de_la_base_cree_si_absent(tmp_path):
    chemin = tmp_path / "Colomb" / "sous-dossier" / "colomb.db"
    m = creer_moteur(url_sqlite(chemin), poolclass=NullPool)
    run(creer_tables(m))
    run(m.dispose())
    assert chemin.is_file()


def test_pragmas_cles_etrangeres_et_wal(moteur):
    async def pragmas():
        async with moteur.connect() as conn:
            fk = (await conn.execute(text("PRAGMA foreign_keys"))).scalar()
            journal = (await conn.execute(text("PRAGMA journal_mode"))).scalar()
            return fk, journal
    assert run(pragmas()) == (1, "wal")


def test_cle_etrangere_inexistante_refusee(moteur):
    async def inserer():
        async with AsyncSession(moteur) as s:
            s.add(Pigeon(matricule="BE-2024-1", annee_naissance=2024, sexe=Sexe.male,
                         lignee_id="lignee-inexistante"))
            await s.commit()
    with pytest.raises(IntegrityError, match="FOREIGN KEY"):
        run(inserer())


def test_statut_ancetre_sans_migration_sous_sqlite(moteur):
    async def scenario():
        async with moteur.begin() as conn:
            await ajouter_statut_ancetre(conn)  # ne doit rien exécuter sous SQLite
        async with AsyncSession(moteur) as s:
            s.add(Pigeon(matricule="FR-1990-1", annee_naissance=1990, sexe=Sexe.femelle,
                         statut=Statut.ancetre))
            await s.commit()
        async with AsyncSession(moteur) as s:
            return (await s.execute(select(Pigeon.statut))).scalar_one()
    assert run(scenario()) is Statut.ancetre


def test_migration_ancetre_n_execute_rien_hors_postgresql(moteur):
    """Aucune requête n'est envoyée : sous SQLite, ALTER TYPE serait une erreur."""
    envoyees = []

    async def scenario():
        async with moteur.begin() as conn:
            from sqlalchemy import event
            event.listen(conn.sync_connection, "before_cursor_execute",
                         lambda *a: envoyees.append(a[2]))
            await ajouter_statut_ancetre(conn)
    run(scenario())
    assert not [sql for sql in envoyees if "ALTER" in sql.upper()]
