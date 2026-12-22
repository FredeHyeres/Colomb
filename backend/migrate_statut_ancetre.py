"""
Migration : ajoute la valeur 'ancetre' (ancêtre hors colombier) au type
PostgreSQL « statut » des pigeons. Livrable 6 de docs/CONSANGUINITE.md.

docker exec colombo_backend python migrate_statut_ancetre.py

Le backend rejoue cette migration à chaque démarrage (main.py) : une base
existante est donc mise à jour sans intervention. Elle ne fait rien si la
valeur existe déjà. Une base neuve reçoit la valeur par create_all.

PostgreSQL seulement : sous SQLite (mode bureau), le statut est un simple
texte qui accepte déjà 'ancetre', il n'y a rien à migrer.
"""
import asyncio
from sqlalchemy import text
from database import engine

SQL = "ALTER TYPE statut ADD VALUE IF NOT EXISTS 'ancetre'"


def concerne(conn) -> bool:
    """La migration ne s'applique qu'à PostgreSQL (seule base à avoir un type « statut »)."""
    return conn.dialect.name == "postgresql"


async def ajouter_statut_ancetre(conn) -> None:
    if not concerne(conn):
        return
    await conn.execute(text(SQL))


async def migrate():
    async with engine.begin() as conn:
        if not concerne(conn):
            print(f"Base {conn.dialect.name} : rien à migrer.")
            return
        await ajouter_statut_ancetre(conn)
    print("  + statut 'ancetre'")
    print("Migration OK.")


if __name__ == "__main__":
    asyncio.run(migrate())
