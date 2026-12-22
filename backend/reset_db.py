"""reset_db.py — Vide TOUTES les tables de la base de Colomb.

Fonctionne sur les deux bases, celle que choisit reglages.py :
- Docker : PostgreSQL (TRUNCATE … CASCADE, comme avant) ;
- bureau (COLOMB_MODE=bureau) : SQLite. Une copie de sauvegarde est faite
  avant d'effacer (sous-dossier « sauvegardes » à côté de colomb.db).

Toutes les tables connues de l'application sont vidées, concours,
engagements et retours de concours compris. Les photos et config.json ne
sont pas touchés : au prochain démarrage, la configuration existant déjà,
l'application recharge le catalogue de la langue choisie.

La base visée est affichée et l'effacement doit être confirmé en tapant
EFFACER. Lancement :
    Docker : docker exec -it colombo_backend python reset_db.py
    bureau : python reset_db.py   (depuis backend/, avec COLOMB_MODE=bureau)
"""
import asyncio
import sys
from pathlib import Path

from sqlalchemy import func, inspect, select, text

import models  # noqa: F401  (peuple Base.metadata avec toutes les tables)
from database import DATABASE_URL, Base, creer_moteur, engine
from sauvegarde_sqlite import sauvegarder

MOT_DE_CONFIRMATION = "EFFACER"


def decrire_base(url) -> str:
    """Base visée, lisible et sans mot de passe."""
    if url.get_backend_name() == "sqlite":
        return f"SQLite — {Path(url.database).resolve()}"
    return (f"PostgreSQL — base « {url.database} » sur {url.host}:{url.port or 5432}"
            f" (utilisateur {url.username})")


async def tables_presentes(moteur):
    """Tables de l'application qui existent dans la base, enfants avant parents."""
    async with moteur.connect() as conn:
        existantes = set(await conn.run_sync(lambda c: inspect(c).get_table_names()))
    return [t for t in reversed(Base.metadata.sorted_tables) if t.name in existantes]


async def compter(moteur, tables):
    async with moteur.connect() as conn:
        return {t.name: await conn.scalar(select(func.count()).select_from(t)) for t in tables}


async def vider(moteur, tables):
    async with moteur.begin() as conn:
        if moteur.dialect.name == "postgresql":
            noms = ", ".join(conn.dialect.identifier_preparer.format_table(t) for t in tables)
            await conn.execute(text(f"TRUNCATE {noms} CASCADE"))
        else:
            for t in tables:   # enfants d'abord : les clés étrangères sont actives
                await conn.execute(t.delete())


async def main(moteur=None, demander=input) -> bool:
    """Renvoie True si la base a été vidée, False si l'utilisateur a renoncé."""
    moteur = moteur or engine
    print(f"Base visée : {decrire_base(moteur.url)}")

    if moteur.dialect.name == "sqlite" and not Path(moteur.url.database).is_file():
        print("Cette base n'existe pas encore : rien à effacer.")
        return False

    tables = await tables_presentes(moteur)
    avant = await compter(moteur, tables)
    print(f"{len(tables)} tables, {sum(avant.values())} enregistrements au total.")

    try:
        reponse = demander(f"Tapez {MOT_DE_CONFIRMATION} pour tout effacer (Entrée pour annuler) : ")
    except EOFError:
        reponse = ""
        print("\nAucune réponse possible (lancez la commande dans un terminal interactif,"
              " par exemple « docker exec -it »).")
    if reponse.strip() != MOT_DE_CONFIRMATION:
        print("Annulé : rien n'a été effacé.")
        return False

    if moteur.dialect.name == "sqlite":
        copie = sauvegarder(moteur.url.database, "avant-reset")
        print(f"💾 Copie de sauvegarde : {copie}")

    await vider(moteur, tables)
    print("✅ Tables vidées\n")

    print("Vérification des comptages :")
    apres = await compter(moteur, tables)
    for nom, n in apres.items():
        print(f"  {'✅' if n == 0 else '❌'}  {nom:<40} {n} enregistrements")
    print()
    if any(apres.values()):
        print("❌ Certaines tables ne sont pas vides !")
    else:
        print("✅ Toutes les tables sont vides. Prêt pour le seed.")
    return True


async def _lancer() -> bool:
    # Moteur sans journal SQL (actif en Docker), pour que la question reste lisible.
    moteur = creer_moteur(DATABASE_URL)
    try:
        return await main(moteur)
    finally:
        await moteur.dispose()


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(_lancer()) else 1)
