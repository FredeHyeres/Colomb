"""Choix de la base selon le mode (reglages.py).

Règle principale : COLOMB_MODE=bureau impose SQLite, même si DATABASE_URL
ou POSTGRES_* sont définis (dans l'environnement ou dans un fichier .env).
"""
from pathlib import Path

import pytest

import reglages
from reglages import Settings, echo_sql, url_base

VARIABLES = (
    "COLOMB_MODE", "COLOMB_DATA_DIR", "DATABASE_URL", "LOCALAPPDATA",
    "POSTGRES_USER", "POSTGRES_PASSWORD", "POSTGRES_DB", "POSTGRES_HOST", "POSTGRES_PORT",
)

POSTGRES = {
    "POSTGRES_USER": "colombo",
    "POSTGRES_PASSWORD": "secret",
    "POSTGRES_DB": "colombophilie",
    "POSTGRES_HOST": "db",
    "POSTGRES_PORT": "5432",
}


@pytest.fixture
def env(monkeypatch):
    """Environnement vide de toute configuration de base ; renvoie un setenv."""
    for nom in VARIABLES:
        monkeypatch.delenv(nom, raising=False)

    def definir(**valeurs):
        for nom, valeur in valeurs.items():
            monkeypatch.setenv(nom, valeur)
    return definir


def lire(env_file=None):
    return Settings(_env_file=env_file)


def test_mode_bureau_impose_sqlite_malgre_database_url_et_postgres(env, tmp_path):
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path),
        DATABASE_URL="postgresql://u:p@serveur:5432/prod", **POSTGRES)
    url = url_base(lire())
    assert url.drivername == "sqlite+aiosqlite"
    assert Path(url.database) == tmp_path / "colomb.db"


def test_mode_bureau_impose_sqlite_malgre_un_fichier_env(env, tmp_path):
    fichier = tmp_path / ".env"
    fichier.write_text(
        "DATABASE_URL=postgresql://u:p@serveur:5432/prod\n"
        + "".join(f"{k}={v}\n" for k, v in POSTGRES.items()),
        encoding="utf-8",
    )
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path / "donnees"))
    url = url_base(lire(env_file=fichier))
    assert url.drivername == "sqlite+aiosqlite"


def test_mode_bureau_dans_le_fichier_env(env, tmp_path):
    fichier = tmp_path / ".env"
    fichier.write_text("COLOMB_MODE=bureau\n" + "".join(f"{k}={v}\n" for k, v in POSTGRES.items()),
                       encoding="utf-8")
    env(COLOMB_DATA_DIR=str(tmp_path))
    assert url_base(lire(env_file=fichier)).drivername == "sqlite+aiosqlite"


def test_mode_bureau_dossier_par_defaut_localappdata(env, tmp_path):
    env(COLOMB_MODE="bureau", LOCALAPPDATA=str(tmp_path))
    assert Path(url_base(lire()).database) == tmp_path / "Colomb" / "colomb.db"


def test_mode_docker_par_defaut_postgres_depuis_les_variables(env):
    env(**POSTGRES)
    s = lire()
    assert s.colomb_mode == "docker"
    url = url_base(s)
    assert url.drivername == "postgresql+asyncpg"
    assert (url.username, url.password, url.host, url.port, url.database) == (
        "colombo", "secret", "db", 5432, "colombophilie")


def test_mode_docker_database_url_prioritaire(env):
    env(DATABASE_URL="postgresql://autre:mdp@serveur:6543/base", **POSTGRES)
    url = url_base(lire())
    assert url.drivername == "postgresql+asyncpg"
    assert (url.host, url.port, url.database) == ("serveur", 6543, "base")


def test_mode_docker_sans_configuration_refuse(env):
    with pytest.raises(RuntimeError, match="POSTGRES_HOST"):
        url_base(lire())


def test_mode_inconnu_refuse(env):
    env(COLOMB_MODE="serveur")
    with pytest.raises(ValueError, match="COLOMB_MODE"):
        lire()


def test_echo_coupe_en_mode_bureau_seulement(env, tmp_path):
    env(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path))
    assert echo_sql(lire()) is False
    env(COLOMB_MODE="docker", **POSTGRES)
    assert echo_sql(lire()) is True


def test_moteur_du_processus_coherent_avec_le_mode():
    """Le moteur réellement créé par database.py suit les mêmes règles."""
    import database
    if reglages.settings.mode_bureau:
        assert database.engine.url.get_backend_name() == "sqlite"
        assert database.engine.echo is False
    else:
        assert database.engine.echo is True
