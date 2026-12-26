"""version_base.py — Version de la base SQLite (mode bureau) et migrations.

create_all crée les tables manquantes mais n'ajoute jamais de colonne à une
table existante. En mode bureau, la base porte donc un numéro de version
(PRAGMA user_version) et les changements de structure passent par des
migrations numérotées. PostgreSQL (Docker) n'est pas concerné.

Au démarrage, avant que l'application n'ouvre la base, preparer() :
- base absente ou sans table : crée toutes les tables et la marque
  VERSION_ACTUELLE, en une seule transaction ;
- base de la version de l'application : ne fait rien ;
- base plus ancienne : fait une copie de sauvegarde (sauvegarde_sqlite.py),
  puis applique les migrations manquantes dans une seule transaction. En cas
  d'échec, tout est annulé : la base reste exactement comme avant ;
- base plus récente que l'application : lève BasePlusRecente sans rien
  écrire (la version est lue en lecture seule) ;
- fichier illisible ou endommagé (PRAGMA quick_check) : lève BaseIllisible
  sans rien écrire. Une nouvelle base n'est jamais créée à sa place : seule
  l'absence de fichier (ou une base SQLite valide sans table) mène à la
  création ;
- copie de sauvegarde impossible avant une migration : lève
  MigrationImpossible, la base n'est pas modifiée.

Une base créée par cette branche avant l'arrivée du numéro de version
(user_version = 0 mais des tables) est considérée comme étant en version 1.

Ajouter une migration (exemple pour une colonne « bague_electronique ») :
1. modifier le modèle SQLAlchemy comme d'habitude ;
2. passer VERSION_ACTUELLE à 2 ;
3. écrire la fonction et l'inscrire dans MIGRATIONS :

       def _v2_bague_electronique(conn):
           conn.exec_driver_sql("ALTER TABLE pigeons ADD COLUMN bague_electronique VARCHAR")

       MIGRATIONS = {2: _v2_bague_electronique}

La fonction reçoit une connexion SQLAlchemy synchrone, déjà dans la
transaction, clés étrangères désactivées (elles sont contrôlées avant la
validation). Elle ne doit ni valider ni annuler elle-même.
"""
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Optional
import sqlite3

from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL, Connection
from sqlalchemy.pool import NullPool

from sauvegarde_sqlite import DOSSIER as DOSSIER_SAUVEGARDES
from sauvegarde_sqlite import SauvegardeImpossible, dossier_sauvegardes, sauvegarder

VERSION_ACTUELLE = 1

# Migrations numérotées : MIGRATIONS[n] amène la base de la version n-1 à n.
MIGRATIONS: Dict[int, Callable[[Connection], None]] = {}


class BasePlusRecente(RuntimeError):
    """La base a été créée ou migrée par une version plus récente de Colomb."""

    def __init__(self, fichier: Path, version_base: int, version_app: int):
        self.fichier, self.version_base, self.version_app = fichier, version_base, version_app
        super().__init__(
            f"La base de données de Colomb est en version {version_base}, mais cette version "
            f"de Colomb ne sait ouvrir que les bases jusqu'à la version {version_app}. "
            f"Elle a sans doute été utilisée avec une version plus récente de Colomb : "
            f"installez la dernière version. La base n'a pas été modifiée ({fichier})."
        )


class MigrationImpossible(RuntimeError):
    """Message en français ; code et paramètres pour le traduire (messages_bureau.py) :
    introuvable (manquantes), copie (depart, arrivee, detail, fichier, dossier),
    echec (depart, arrivee, detail, copie)."""

    def __init__(self, message: str, code: Optional[str] = None, **params):
        super().__init__(message)
        self.code, self.params = code, params


class BaseIllisible(RuntimeError):
    """Le fichier de la base existe mais ne peut pas être lu (endommagé, autre
    format, bloqué par un autre programme…). Rien n'est écrit ni recréé."""

    def __init__(self, fichier: Path, detail: str):
        self.fichier, self.detail = fichier, detail
        super().__init__(
            f"La base de données de Colomb ne peut pas être lue : {fichier}\n"
            f"(détail : {detail}).\n"
            f"Colomb ne l'a pas modifiée et n'en crée pas de nouvelle à sa place.\n"
            f"- Si un autre programme l'utilise (logiciel de sauvegarde ou de synchronisation, "
            f"éditeur SQLite…), fermez-le puis relancez Colomb.\n"
            f"- Sinon, le fichier est sans doute endommagé : Colomb étant fermé, remplacez "
            f"colomb.db par la copie la plus récente du dossier « {DOSSIER_SAUVEGARDES} » "
            f"(à côté de colomb.db), puis relancez Colomb."
        )


@dataclass
class EtatBase:
    version: int
    tables: int


@dataclass
class Rapport:
    version_avant: Optional[int]   # None : base créée
    version_apres: int
    copie: Optional[Path] = None


def lire_etat(fichier: Path) -> Optional[EtatBase]:
    """Version et nombre de tables, en lecture seule. None si le fichier n'existe pas.

    Lève BaseIllisible si le fichier existe mais n'est pas une base SQLite
    lisible et intègre (PRAGMA quick_check)."""
    fichier = Path(fichier)
    if not fichier.exists():
        return None
    if not fichier.is_file():
        raise BaseIllisible(fichier, "ce n'est pas un fichier")
    try:
        conn = sqlite3.connect(fichier.resolve().as_uri() + "?mode=ro", uri=True, timeout=30)
        try:
            version = conn.execute("PRAGMA user_version").fetchone()[0]
            tables = conn.execute(
                "SELECT count(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
            ).fetchone()[0]
            controle = conn.execute("PRAGMA quick_check(1)").fetchone()[0]
        finally:
            conn.close()
    except sqlite3.Error as exc:
        raise BaseIllisible(fichier, str(exc)) from exc
    if controle != "ok":
        raise BaseIllisible(fichier, f"fichier endommagé : {controle}")
    return EtatBase(version, tables)


def verifier(fichier: Path, version_app: Optional[int] = None) -> Optional[EtatBase]:
    """Lève BasePlusRecente si la base est trop récente, BaseIllisible si elle
    ne peut pas être lue ; n'écrit jamais."""
    version_app = VERSION_ACTUELLE if version_app is None else version_app
    etat = lire_etat(fichier)
    if etat and etat.version > version_app:
        raise BasePlusRecente(Path(fichier), etat.version, version_app)
    return etat


def _moteur_transactionnel(fichier: Path):
    """Moteur synchrone où BEGIN … COMMIT encadre vraiment tout, DDL compris.
    (Le pilote sqlite3 n'ouvre pas de transaction avant un CREATE ou un ALTER.)"""
    moteur = create_engine(URL.create("sqlite", database=str(fichier)), poolclass=NullPool)

    @event.listens_for(moteur, "connect")
    def _connexion(dbapi, _):
        dbapi.isolation_level = None            # plus de transactions implicites
        dbapi.execute("PRAGMA busy_timeout = 30000")
        dbapi.execute("PRAGMA journal_mode = WAL")
        dbapi.execute("PRAGMA foreign_keys = OFF")

    @event.listens_for(moteur, "begin")
    def _debut(conn):
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    return moteur


def _controler_cles_etrangeres(conn: Connection) -> None:
    erreurs = conn.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
    if erreurs:
        raise MigrationImpossible(f"Clés étrangères invalides après migration : {erreurs[:5]}")


def preparer(fichier, version_app: Optional[int] = None,
             migrations: Optional[Dict[int, Callable[[Connection], None]]] = None) -> Rapport:
    """Met la base au niveau de l'application. Voir la description du module."""
    import models  # noqa: F401  (peuple Base.metadata)
    from database import Base

    fichier = Path(fichier)
    version_app = VERSION_ACTUELLE if version_app is None else version_app
    migrations = MIGRATIONS if migrations is None else migrations
    etat = verifier(fichier, version_app)

    if etat is None or etat.tables == 0:
        fichier.parent.mkdir(parents=True, exist_ok=True)
        moteur = _moteur_transactionnel(fichier)
        try:
            with moteur.begin() as conn:
                Base.metadata.create_all(conn)
                conn.exec_driver_sql(f"PRAGMA user_version = {int(version_app)}")
        finally:
            moteur.dispose()
        return Rapport(None, version_app)

    depart = etat.version or 1
    if depart == version_app:
        if etat.version == 0:
            moteur = _moteur_transactionnel(fichier)
            try:
                with moteur.begin() as conn:
                    conn.exec_driver_sql(f"PRAGMA user_version = {int(version_app)}")
            finally:
                moteur.dispose()
        return Rapport(etat.version, version_app)

    manquantes = [n for n in range(depart + 1, version_app + 1) if n not in migrations]
    if manquantes:
        raise MigrationImpossible(f"Migration(s) introuvable(s) : {manquantes}. Rien n'a été modifié.",
                                  code="introuvable", manquantes=manquantes)

    try:
        copie = sauvegarder(fichier, f"avant-migration-v{depart}-vers-v{version_app}")
    except SauvegardeImpossible as exc:
        raise MigrationImpossible(
            f"Colomb doit mettre à jour la base de données (version {depart} vers {version_app}), "
            f"mais n'a pas pu en faire d'abord une copie de sauvegarde :\n{exc}\n"
            f"Pour ne rien risquer, la base n'a pas été modifiée ({fichier}).\n"
            f"Vérifiez qu'il reste de la place sur le disque et que le dossier "
            f"{dossier_sauvegardes(fichier)} peut être créé et modifié, puis relancez Colomb.",
            code="copie", depart=depart, arrivee=version_app, detail=str(exc), fichier=fichier,
            dossier=dossier_sauvegardes(fichier),
        ) from exc
    moteur = _moteur_transactionnel(fichier)
    try:
        with moteur.begin() as conn:
            for n in range(depart + 1, version_app + 1):
                migrations[n](conn)
                conn.exec_driver_sql(f"PRAGMA user_version = {n}")
            _controler_cles_etrangeres(conn)
    except Exception as exc:
        raise MigrationImpossible(
            f"Échec de la migration de la base (version {depart} vers {version_app}) : {exc}. "
            f"La base n'a pas été modifiée ; copie de sauvegarde : {copie}",
            code="echec", depart=depart, arrivee=version_app, detail=str(exc), copie=copie,
        ) from exc
    finally:
        moteur.dispose()
    return Rapport(etat.version, version_app, copie)
