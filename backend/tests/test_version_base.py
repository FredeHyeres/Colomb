"""Version de la base SQLite (PRAGMA user_version) et migrations numérotées.

Les migrations réelles sont vides pour l'instant : les tests utilisent des
migrations fictives passées à preparer().
"""
import asyncio
import hashlib
import json
import os
import sqlite3
from contextlib import closing
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import insert

import models  # noqa: F401
from database import Base, creer_moteur
from version_base import (VERSION_ACTUELLE, BaseIllisible, BasePlusRecente, MigrationImpossible,
                          lire_etat, preparer)

BACKEND = Path(__file__).resolve().parents[1]


@pytest.fixture
def fichier(tmp_path):
    # Dossier avec espaces et accents, comme un profil Windows réel.
    return tmp_path / "Jean-François Lefèvre" / "Colomb" / "colomb.db"


def contenu(fichier):
    """Structure et données complètes, pour comparer avant / après."""
    with closing(sqlite3.connect(fichier)) as c, c:
        return list(c.iterdump()), c.execute("PRAGMA user_version").fetchone()[0]


def empreinte(fichier):
    return hashlib.sha256(Path(fichier).read_bytes()).hexdigest()


def remplir(fichier):
    with closing(sqlite3.connect(fichier)) as c, c:
        c.execute("INSERT INTO lignees (id, nom) VALUES ('l1', 'Janssen')")
        c.execute("INSERT INTO pigeons (id, date_creation, matricule, annee_naissance, sexe, statut,"
                  " titre_propriete, lignee_id)"
                  " VALUES ('p1', '2026-01-01 00:00:00', 'BE-2020-1', 2020, 'male', 'actif', 1, 'l1')")
    sqlite3.connect(fichier).close()


def colonnes(fichier, table):
    with closing(sqlite3.connect(fichier)) as c, c:
        return [r[1] for r in c.execute(f"PRAGMA table_info({table})")]


def sauvegardes(fichier):
    dossier = Path(fichier).parent / "sauvegardes"
    return sorted(dossier.glob("*.db")) if dossier.exists() else []


def ajoute_note(conn):
    conn.exec_driver_sql("ALTER TABLE lignees ADD COLUMN note_test VARCHAR")
    conn.exec_driver_sql("UPDATE lignees SET note_test = 'migrée'")


def test_base_neuve_creee_en_version_actuelle(fichier):
    rapport = preparer(fichier)
    assert (rapport.version_avant, rapport.version_apres, rapport.copie) == (None, VERSION_ACTUELLE, None)
    etat = lire_etat(fichier)
    assert etat.version == VERSION_ACTUELLE == 1
    assert etat.tables == len(Base.metadata.tables)
    assert sauvegardes(fichier) == []


def test_relance_sans_effet(fichier):
    preparer(fichier)
    remplir(fichier)
    avant = contenu(fichier)
    assert preparer(fichier).copie is None
    assert contenu(fichier) == avant and sauvegardes(fichier) == []


def test_base_anterieure_au_numero_de_version(fichier):
    """Base créée par create_all sans numéro (user_version = 0) : version 1."""
    fichier.parent.mkdir(parents=True)
    moteur = creer_moteur(f"sqlite+aiosqlite:///{fichier.as_posix()}")

    async def creer():
        async with moteur.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await moteur.dispose()
    asyncio.run(creer())
    remplir(fichier)
    assert lire_etat(fichier).version == 0

    preparer(fichier)
    assert lire_etat(fichier).version == 1 and sauvegardes(fichier) == []
    with closing(sqlite3.connect(fichier)) as c, c:
        assert c.execute("SELECT nom FROM lignees").fetchall() == [("Janssen",)]


def test_migration_fictive_reussie(fichier):
    preparer(fichier)
    remplir(fichier)
    avant = contenu(fichier)

    rapport = preparer(fichier, version_app=2, migrations={2: ajoute_note})

    assert (rapport.version_avant, rapport.version_apres) == (1, 2)
    assert lire_etat(fichier).version == 2
    with closing(sqlite3.connect(fichier)) as c, c:
        assert c.execute("SELECT nom, note_test FROM lignees").fetchall() == [("Janssen", "migrée")]
        assert c.execute("SELECT matricule FROM pigeons").fetchall() == [("BE-2020-1",)]
    # Copie de sauvegarde automatique, identique à la base d'avant la migration.
    assert sauvegardes(fichier) == [rapport.copie]
    assert "avant-migration-v1-vers-v2" in rapport.copie.name
    assert contenu(rapport.copie) == avant

    # Relance : déjà en version 2, rien à faire.
    assert preparer(fichier, version_app=2, migrations={2: ajoute_note}).copie is None


def test_migrations_enchainees(fichier):
    preparer(fichier)
    remplir(fichier)

    def v3(conn):
        conn.exec_driver_sql("CREATE TABLE essai_v3 (id INTEGER PRIMARY KEY)")
    preparer(fichier, version_app=3, migrations={2: ajoute_note, 3: v3})
    assert lire_etat(fichier).version == 3
    assert "note_test" in colonnes(fichier, "lignees") and colonnes(fichier, "essai_v3") == ["id"]
    assert len(sauvegardes(fichier)) == 1


@pytest.mark.parametrize("echec", ["exception", "sql_invalide", "cle_etrangere"])
def test_migration_en_echec_laisse_la_base_intacte(fichier, echec):
    preparer(fichier)
    remplir(fichier)
    avant = contenu(fichier)

    def v3(conn):
        conn.exec_driver_sql("ALTER TABLE pigeons ADD COLUMN autre_test INTEGER")
        conn.exec_driver_sql("DELETE FROM lignees WHERE id = 'l1'")
        if echec == "exception":
            raise RuntimeError("panne simulée")
        if echec == "sql_invalide":
            conn.exec_driver_sql("ALTER TABLE table_absente ADD COLUMN x INTEGER")
        # cle_etrangere : le pigeon p1 pointe maintenant vers une lignée supprimée

    with pytest.raises(MigrationImpossible) as erreur:
        preparer(fichier, version_app=3, migrations={2: ajoute_note, 3: v3})

    # Tout est annulé, migration 2 réussie comprise.
    assert contenu(fichier) == avant
    assert "note_test" not in colonnes(fichier, "lignees")
    assert "autre_test" not in colonnes(fichier, "pigeons")
    copies = sauvegardes(fichier)
    assert len(copies) == 1 and contenu(copies[0]) == avant
    assert "n'a pas été modifiée" in str(erreur.value) and str(copies[0]) in str(erreur.value)


def test_migration_manquante_rien_n_est_ecrit(fichier):
    preparer(fichier)
    avant = empreinte(fichier)
    with pytest.raises(MigrationImpossible, match=r"introuvable.*\[3\]"):
        preparer(fichier, version_app=3, migrations={2: ajoute_note})
    assert empreinte(fichier) == avant and sauvegardes(fichier) == []


def test_base_plus_recente_refusee_sans_ecriture(fichier):
    preparer(fichier)
    remplir(fichier)
    with closing(sqlite3.connect(fichier)) as c, c:
        c.execute("PRAGMA user_version = 7")
    sqlite3.connect(fichier).close()
    avant, date = empreinte(fichier), fichier.stat().st_mtime_ns

    with pytest.raises(BasePlusRecente) as erreur:
        preparer(fichier)
    message = str(erreur.value)
    assert "version 7" in message and "jusqu'à la version 1" in message
    assert "n'a pas été modifiée" in message and str(fichier) in message
    assert empreinte(fichier) == avant and fichier.stat().st_mtime_ns == date
    assert sauvegardes(fichier) == []


DEMARRAGE = r'''
import json, sys
from fastapi.testclient import TestClient
import main
try:
    with TestClient(main.app, base_url="http://127.0.0.1:8770") as client:
        statut = client.get("/health").status_code
    print("RESULTAT=" + json.dumps({"statut": statut}))
except Exception as exc:
    print("RESULTAT=" + json.dumps({"erreur": type(exc).__name__, "message": str(exc)}))
'''


def demarrer(dossier):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("POSTGRES_", "COLOMB_", "DATABASE_URL", "UPLOAD_DIR", "CONFIG_DIR"))}
    env.update(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(dossier), PYTHONPATH=str(BACKEND),
               PYTHONIOENCODING="utf-8")
    sortie = subprocess.run([sys.executable, "-c", DEMARRAGE], cwd=dossier, env=env,
                            capture_output=True, text=True, encoding="utf-8", timeout=120)
    lignes = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert lignes, sortie.stdout[-2000:] + sortie.stderr[-3000:]
    return json.loads(lignes[0][len("RESULTAT="):])


def test_application_cree_la_base_et_ferme_le_moteur(fichier):
    dossier = fichier.parent
    dossier.mkdir(parents=True)
    assert demarrer(dossier) == {"statut": 200}
    # Moteur fermé à l'arrêt : le journal WAL a été reporté puis supprimé.
    # (À vérifier avant lire_etat : une connexion en lecture seule crée ces
    # fichiers sans pouvoir les supprimer.)
    assert not Path(f"{fichier}-wal").exists() and not Path(f"{fichier}-shm").exists()
    assert lire_etat(fichier).version == VERSION_ACTUELLE


def test_application_refuse_une_base_plus_recente(fichier):
    preparer(fichier)
    with closing(sqlite3.connect(fichier)) as c, c:
        c.execute("PRAGMA user_version = 9")
    sqlite3.connect(fichier).close()
    avant = empreinte(fichier)

    resultat = demarrer(fichier.parent)
    assert resultat["erreur"] == "BasePlusRecente"
    assert "version 9" in resultat["message"]
    assert empreinte(fichier) == avant


# --- Fichier illisible, base endommagée, sauvegarde impossible ---------------

def abimer(fichier):
    """Écrase une page au milieu de la table des pigeons : l'en-tête reste
    lisible (version, liste des tables) mais PRAGMA quick_check échoue."""
    with closing(sqlite3.connect(fichier)) as c, c:
        c.executemany("INSERT INTO lignees (id, nom) VALUES (?, ?)",
                      [(f"l{i}", f"{i:05d}" + "x" * 300) for i in range(2, 3000)])
    sqlite3.connect(fichier).close()
    with open(fichier, "r+b") as f:
        f.seek(4096 * 20)
        f.write(b"\xff" * 4096)


@pytest.mark.parametrize("contenu_fichier", [b"ceci n'est pas une base SQLite" * 50, b"SQLite format 3\x00" + b"\x00" * 50])
def test_fichier_illisible_jamais_remplace(fichier, contenu_fichier):
    fichier.parent.mkdir(parents=True)
    fichier.write_bytes(contenu_fichier)
    with pytest.raises(BaseIllisible) as erreur:
        preparer(fichier)
    assert fichier.read_bytes() == contenu_fichier        # ni modifié, ni recréé
    assert "n'en crée pas de nouvelle" in str(erreur.value) and str(fichier) in str(erreur.value)
    assert sauvegardes(fichier) == []


def test_base_endommagee_refusee_sans_ecriture(fichier):
    preparer(fichier)
    remplir(fichier)
    abimer(fichier)
    avant = empreinte(fichier)
    with pytest.raises(BaseIllisible) as erreur:
        preparer(fichier)
    assert "endommagé" in str(erreur.value)
    assert empreinte(fichier) == avant


def test_un_dossier_a_la_place_de_la_base(fichier):
    fichier.mkdir(parents=True)
    with pytest.raises(BaseIllisible):
        preparer(fichier)
    assert fichier.is_dir() and list(fichier.iterdir()) == []


def test_sauvegarde_impossible_avant_migration(fichier):
    """La copie de sauvegarde échoue (ici, « sauvegardes » est un fichier) :
    la migration n'est pas lancée et la base reste en version 1."""
    preparer(fichier)
    remplir(fichier)
    (fichier.parent / "sauvegardes").write_text("pas un dossier")
    avant = contenu(fichier)
    with pytest.raises(MigrationImpossible) as erreur:
        preparer(fichier, version_app=2, migrations={2: ajoute_note})
    message = str(erreur.value)
    assert "copie de sauvegarde" in message and "la base n'a pas été modifiée" in message
    assert contenu(fichier) == avant
    assert "note_test" not in colonnes(fichier, "lignees")

