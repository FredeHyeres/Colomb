from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, DeclarativeBase

import reglages

# PostgreSQL (Docker) ou SQLite (mode bureau) : voir reglages.py.
settings = reglages.settings
DATABASE_URL = reglages.url_base(settings)
SQL_ECHO = reglages.echo_sql(settings)


def _pragmas_sqlite(connexion_dbapi, _enregistrement):
    """À chaque connexion SQLite : SQLite ne vérifie les clés étrangères que si
    on le lui demande ; le journal WAL laisse lire pendant une écriture."""
    curseur = connexion_dbapi.cursor()
    curseur.execute("PRAGMA foreign_keys=ON")
    curseur.execute("PRAGMA journal_mode=WAL")
    curseur.close()


def creer_moteur(url, echo=False, **options):
    """Moteur async pour PostgreSQL ou SQLite.

    SQLite : crée le dossier de la base si besoin, active les clés étrangères
    et attend jusqu'à 30 s qu'une autre écriture se termine.
    """
    url = make_url(url)
    sqlite = url.get_backend_name() == "sqlite"
    if sqlite:
        if url.database and url.database != ":memory:":
            Path(url.database).parent.mkdir(parents=True, exist_ok=True)
        options.setdefault("connect_args", {}).setdefault("timeout", 30)
    moteur = create_async_engine(url, echo=echo, **options)
    if sqlite:
        event.listen(moteur.sync_engine, "connect", _pragmas_sqlite)
    return moteur


engine = creer_moteur(DATABASE_URL, echo=SQL_ECHO)

AsyncSessionLocal = sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False
)


class Base(DeclarativeBase):
    pass


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
