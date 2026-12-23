"""seed_outils.py — Outils communs aux seeds (catalogues seed_fr/nl/en et
démos seed_demo_fr/nl/en), pour PostgreSQL et SQLite.

Les seeds passent par SQLAlchemy Core au lieu de SQL propre à PostgreSQL
(asyncpg, $1, ::type, ANY, now(), TRUE) :
- les énumérations sont converties par les colonnes des modèles ;
- les valeurs par défaut Python des modèles (created_at…) s'appliquent
  aussi aux colonnes qu'un INSERT omettrait ;
- tout le chargement se fait dans une seule transaction : en cas d'erreur,
  rien n'est enregistré ;
- `id_existant_ou_inserer` remplace « ON CONFLICT (nom) DO UPDATE SET
  nom = EXCLUDED.nom RETURNING id » : une relance réutilise les lignes de
  même nom sans les modifier, donc sans doublon.

Le moteur peut être passé en paramètre (`main(moteur)` dans chaque seed),
y compris un moteur portant schema_translate_map, comme celui de la branche
demo (un schéma PostgreSQL par langue) : toutes les requêtes passent par les
tables des modèles, donc par la traduction de schéma.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, insert, select

import models  # noqa: F401  (peuple Base.metadata avec tous les modèles)
from database import Base


def uid() -> str:
    return str(uuid.uuid4())


def maintenant() -> datetime:
    return datetime.now(timezone.utc)


def table(nom):
    return Base.metadata.tables[nom]


async def inserer(conn, nom_table, **valeurs):
    """INSERT d'une ligne ; renvoie sa clé primaire."""
    resultat = await conn.execute(insert(table(nom_table)).values(**valeurs))
    return resultat.inserted_primary_key[0]


async def id_existant_ou_inserer(conn, nom_table, cle, **valeurs):
    """Renvoie l'id de la ligne dont la colonne `cle` vaut valeurs[cle], sans la
    modifier ; à défaut, insère la ligne et renvoie son id."""
    t = table(nom_table)
    existant = await conn.scalar(select(t.c.id).where(t.c[cle] == valeurs[cle]))
    if existant is not None:
        return existant
    return await inserer(conn, nom_table, **valeurs)


async def premier_existant(conn, nom_table, colonne, valeurs):
    """Première valeur de `valeurs` déjà présente dans la colonne, ou None."""
    t = table(nom_table)
    requete = select(t.c[colonne]).where(t.c[colonne].in_(list(valeurs))).limit(1)
    return await conn.scalar(requete)


async def compter(conn, nom_table) -> int:
    return await conn.scalar(select(func.count()).select_from(table(nom_table)))


async def dans_une_transaction(charger, moteur=None):
    """Exécute `await charger(conn)` dans une seule transaction et renvoie son
    résultat. Sans moteur, celui de database.py (PostgreSQL ou SQLite)."""
    if moteur is None:
        from database import engine as moteur
    async with moteur.begin() as conn:
        return await charger(conn)
