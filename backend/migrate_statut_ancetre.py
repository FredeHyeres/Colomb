"""
Migration : ajoute la valeur 'ancetre' (ancêtre hors colombier) au type
PostgreSQL « statut » des pigeons. Livrable 6 de docs/CONSANGUINITE.md.

docker exec colombo_backend python migrate_statut_ancetre.py

Le backend rejoue cette migration à chaque démarrage (main.py) : une base
existante est donc mise à jour sans intervention. Elle ne fait rien si la
valeur existe déjà. Une base neuve reçoit la valeur par create_all.
"""
import asyncio
from sqlalchemy import text
from database import engine

SQL = "ALTER TYPE statut ADD VALUE IF NOT EXISTS 'ancetre'"


async def ajouter_statut_ancetre(conn) -> None:
    await conn.execute(text(SQL))


async def migrate():
    async with engine.begin() as conn:
        await ajouter_statut_ancetre(conn)
    print("  + statut 'ancetre'")
    print("Migration OK.")


if __name__ == "__main__":
    asyncio.run(migrate())
