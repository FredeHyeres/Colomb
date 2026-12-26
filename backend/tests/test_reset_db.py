"""reset_db.py et sauvegarde_sqlite.py, sur SQLite et PostgreSQL."""
import asyncio
import datetime
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from sqlalchemy import func, insert, select

import models  # noqa: F401
import reset_db
import seed_demo_fr
from database import Base, creer_moteur
from sauvegarde_sqlite import SauvegardeImpossible, sauvegarder

TABLES = Base.metadata.tables


def run(coro):
    return asyncio.run(coro)


async def comptes(moteur):
    async with moteur.connect() as conn:
        return {nom: await conn.scalar(select(func.count()).select_from(t)) for nom, t in TABLES.items()}


async def remplir(moteur):
    """Démo complète, plus un concours avec engagement et retour d'expérience."""
    await seed_demo_fr.main(moteur)
    async with moteur.begin() as conn:
        pigeon = await conn.scalar(select(TABLES["pigeons"].c.id).limit(1))
        await conn.execute(insert(TABLES["concours"]).values(
            id="c1", nom="Orléans", date=datetime.date(2026, 5, 10)))
        await conn.execute(insert(TABLES["concours_engagements"]).values(
            id="e1", concours_id="c1", pigeon_id=pigeon, categorie="vieux_coqs"))
        await conn.execute(insert(TABLES["concours_feedback"]).values(
            pigeon_id=pigeon, concours_date=datetime.date(2026, 5, 10), outcome="bon"))


def repondre(texte):
    questions = []

    def demander(question):
        questions.append(question)
        return texte
    demander.questions = questions
    return demander


def test_vide_toutes_les_tables_concours_compris(moteur_base, capsys):
    run(remplir(moteur_base))
    avant = run(comptes(moteur_base))
    assert avant["concours"] == avant["concours_engagements"] == avant["concours_feedback"] == 1

    demander = repondre("EFFACER")
    assert run(reset_db.main(moteur_base, demander)) is True
    assert demander.questions and "EFFACER" in demander.questions[0]
    assert {nom: n for nom, n in run(comptes(moteur_base)).items() if n} == {}
    sortie = capsys.readouterr().out
    assert "Toutes les tables sont vides" in sortie
    assert f"{len(TABLES)} tables" in sortie   # toutes les tables de l'application


@pytest.mark.parametrize("reponse", ["", "oui", "effacer", "EFFACER PLUS TARD"])
def test_sans_confirmation_rien_n_est_efface(moteur_base, reponse, capsys):
    run(remplir(moteur_base))
    avant = run(comptes(moteur_base))
    assert run(reset_db.main(moteur_base, repondre(reponse))) is False
    assert run(comptes(moteur_base)) == avant
    assert "rien n'a été effacé" in capsys.readouterr().out


def test_sans_terminal_interactif_rien_n_est_efface(moteur_base, capsys):
    run(remplir(moteur_base))
    avant = run(comptes(moteur_base))

    def sans_terminal(_):
        raise EOFError
    assert run(reset_db.main(moteur_base, sans_terminal)) is False
    assert run(comptes(moteur_base)) == avant
    assert "docker exec -it" in capsys.readouterr().out


def test_affiche_la_base_visee_sans_mot_de_passe(moteur_base, capsys):
    run(reset_db.main(moteur_base, repondre("")))
    ligne = capsys.readouterr().out.splitlines()[0]
    assert ligne.startswith("Base visée : ")
    if moteur_base.dialect.name == "sqlite":
        assert str(Path(moteur_base.url.database).resolve()) in ligne
    else:
        assert f"« {moteur_base.url.database} »" in ligne
        assert moteur_base.url.password not in ligne


def test_sqlite_sauvegarde_avant_d_effacer(moteur_sqlite, capsys):
    run(remplir(moteur_sqlite))
    fichier = Path(moteur_sqlite.url.database)
    dossier = fichier.parent / "sauvegardes"

    run(reset_db.main(moteur_sqlite, repondre("non")))
    assert not dossier.exists()          # pas de copie si l'on renonce

    run(reset_db.main(moteur_sqlite, repondre("EFFACER")))
    copies = list(dossier.glob("colomb-*-avant-reset.db"))
    assert len(copies) == 1 and str(copies[0]) in capsys.readouterr().out
    with closing(sqlite3.connect(copies[0])) as copie, copie:
        assert copie.execute("SELECT count(*) FROM pigeons").fetchone() == (32,)
        assert copie.execute("SELECT count(*) FROM concours_engagements").fetchone() == (1,)


def test_sqlite_base_absente(tmp_path, capsys):
    moteur = creer_moteur(f"sqlite+aiosqlite:///{(tmp_path / 'absente.db').as_posix()}")
    assert run(reset_db.main(moteur, repondre("EFFACER"))) is False
    assert "rien à effacer" in capsys.readouterr().out
    assert not (tmp_path / "absente.db").exists()


def test_sauvegarde_prend_les_ecritures_encore_dans_le_wal(moteur_sqlite):
    """L'application est ouverte (connexion active, journal WAL non reporté
    dans colomb.db) : la copie contient quand même la dernière écriture."""
    fichier = Path(moteur_sqlite.url.database)

    async def ecrire_et_sauvegarder():
        async with moteur_sqlite.connect() as conn:   # reste ouverte pendant la copie
            await conn.execute(insert(TABLES["lignees"]).values(id="l1", nom="Janssen"))
            await conn.commit()
            assert Path(f"{fichier}-wal").stat().st_size > 0
            return sauvegarder(fichier, "test")
    copie = run(ecrire_et_sauvegarder())
    assert not Path(f"{copie}-wal").exists()   # un seul fichier, autonome
    with closing(sqlite3.connect(copie)) as c, c:
        assert c.execute("SELECT nom FROM lignees").fetchall() == [("Janssen",)]


def test_sauvegarde_ne_remplace_jamais_une_copie(moteur_sqlite):
    fichier = Path(moteur_sqlite.url.database)
    copies = {sauvegarder(fichier, "test") for _ in range(3)}
    assert len(copies) == 3 and all(c.is_file() for c in copies)


def test_sauvegarde_d_une_base_absente(tmp_path):
    with pytest.raises(SauvegardeImpossible):
        sauvegarder(tmp_path / "absente.db", "test")
    assert not (tmp_path / "sauvegardes").exists() or not any((tmp_path / "sauvegardes").iterdir())
