from datetime import timezone
from pathlib import Path

from sqlalchemy import DateTime, event
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from sqlalchemy.types import TypeDecorator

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


class DateTimeUTC(TypeDecorator):
    """Date et heure avec fuseau : DateTime(timezone=True) sous PostgreSQL, sans
    aucun changement. SQLite n'a pas de type date : SQLAlchemy y écrit le texte
    sans le fuseau et le relit comme une heure « naïve », que le navigateur
    prendrait pour une heure locale. On y écrit donc l'heure UTC et on la relit
    en UTC : l'API renvoie « +00:00 » sur les deux bases."""
    impl = DateTime
    cache_ok = True

    def __init__(self):
        super().__init__(timezone=True)

    def process_bind_param(self, value, dialect):
        if value is None or dialect.name != "sqlite":
            return value
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None or dialect.name != "sqlite":
            return value
        return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


# Tables à identifiant entier : SQLite réutilise sinon le numéro de la dernière
# ligne supprimée, alors que des identifiants sont conservés ailleurs (ids de
# mélanges dans le JSON des plans). PostgreSQL ignore cette option.
ID_JAMAIS_REUTILISE = {"sqlite_autoincrement": True}


async def get_db():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
