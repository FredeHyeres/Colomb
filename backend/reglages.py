"""reglages.py — Mode de lancement de Colomb et base de données utilisée.

Deux modes :

* docker (par défaut) : PostgreSQL, comme avant. L'adresse vient de
  DATABASE_URL si elle est définie, sinon des variables POSTGRES_*.
* bureau (COLOMB_MODE=bureau) : SQLite, dans le dossier de données de
  l'utilisateur (COLOMB_DATA_DIR, sinon %LOCALAPPDATA%\\Colomb sous Windows).
  Le mode bureau impose SQLite, même si DATABASE_URL ou POSTGRES_* sont
  définis : un .env de développement ne doit pas envoyer l'application de
  bureau vers un serveur PostgreSQL.

Dossiers (photos, configuration) :
* Docker : /app/uploads et /data (volumes), ou UPLOAD_DIR et CONFIG_DIR s'ils
  sont définis ;
* bureau : tout dans le dossier de données (photos dans uploads\\,
  config.json à la racine). Seule COLOMB_DATA_DIR le déplace : UPLOAD_DIR,
  CONFIG_DIR et FRONTEND_DIR sont ignorées, car ces noms trop génériques
  peuvent être définis sur le poste pour un tout autre logiciel.

Pages web : en Docker, nginx les sert sur :8080 et l'API répond sur :8001
(FRONTEND_DIR, si elle est définie, les fait aussi servir par FastAPI). En
mode bureau, FastAPI sert les pages du dossier frontend/ voisin du dossier
backend/ à la même adresse que l'API, et n'accepte que les requêtes
adressées à 127.0.0.1 ou localhost.

Les valeurs sont lues dans l'environnement, puis dans le fichier .env du
dossier courant (comportement inchangé pour Docker).
"""
import os
from pathlib import Path
from typing import Optional

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

MODE_DOCKER = "docker"
MODE_BUREAU = "bureau"
MODES = (MODE_DOCKER, MODE_BUREAU)

NOM_BASE_SQLITE = "colomb.db"

_VARIABLES_POSTGRES = (
    "postgres_user", "postgres_password", "postgres_db", "postgres_host", "postgres_port",
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    colomb_mode: str = MODE_DOCKER
    colomb_data_dir: Optional[str] = None

    database_url: Optional[str] = None
    postgres_user: Optional[str] = None
    postgres_password: Optional[str] = None
    postgres_db: Optional[str] = None
    postgres_host: Optional[str] = None
    postgres_port: Optional[int] = None

    upload_dir: Optional[str] = None
    config_dir: Optional[str] = None
    frontend_dir: Optional[str] = None

    @field_validator("colomb_mode", mode="before")
    @classmethod
    def _mode_connu(cls, valeur):
        mode = (valeur or MODE_DOCKER).strip().lower()
        if mode not in MODES:
            raise ValueError(f"COLOMB_MODE inconnu : {valeur!r} (attendu : docker ou bureau)")
        return mode

    @property
    def mode_bureau(self) -> bool:
        return self.colomb_mode == MODE_BUREAU


def dossier_donnees(s: Settings) -> Path:
    """Dossier des données du mode bureau (base SQLite, et plus tard photos et configuration)."""
    if s.colomb_data_dir:
        return Path(s.colomb_data_dir).expanduser()
    local = os.environ.get("LOCALAPPDATA")
    if local:
        return Path(local) / "Colomb"
    return Path.home() / ".local" / "share" / "Colomb"


def dossier_photos(s: Settings) -> Path:
    """Photos des pigeons, et du colombier dans le sous-dossier colombier.
    Mode bureau : toujours dans le dossier de données (UPLOAD_DIR ignorée)."""
    if s.mode_bureau:
        return dossier_donnees(s) / "uploads"
    return Path(s.upload_dir).expanduser() if s.upload_dir else Path("/app/uploads")


def dossier_config(s: Settings) -> Path:
    """Dossier de config.json (choix de la langue et fiche du premier lancement).
    Mode bureau : toujours le dossier de données (CONFIG_DIR ignorée)."""
    if s.mode_bureau:
        return dossier_donnees(s)
    return Path(s.config_dir).expanduser() if s.config_dir else Path("/data")


def creer_dossiers(s: Settings) -> None:
    """Crée les dossiers de photos et de configuration s'ils manquent. Appelé
    par main.py avant de servir /uploads (StaticFiles exige un dossier existant)."""
    (dossier_photos(s) / "colombier").mkdir(parents=True, exist_ok=True)
    dossier_config(s).mkdir(parents=True, exist_ok=True)


# Mode bureau : seuls noms acceptés dans l'en-tête Host (voir main.py).
HOTES_BUREAU = ["127.0.0.1", "localhost"]


def dossier_frontend(s: Settings) -> Optional[Path]:
    """Pages web à servir par FastAPI, ou None (Docker : nginx s'en charge).
    Mode bureau : le dossier frontend/ voisin de backend/ (FRONTEND_DIR ignorée)."""
    if s.mode_bureau:
        depot = Path(__file__).resolve().parent.parent / "frontend"
        return depot if depot.is_dir() else None
    return Path(s.frontend_dir).expanduser() if s.frontend_dir else None


def url_base(s: Settings) -> URL:
    """Adresse de la base. Mode bureau : toujours SQLite, quoi que disent
    DATABASE_URL et POSTGRES_*."""
    if s.mode_bureau:
        return URL.create("sqlite+aiosqlite", database=str(dossier_donnees(s) / NOM_BASE_SQLITE))

    if s.database_url:
        url = make_url(s.database_url)
        if url.drivername in ("postgresql", "postgres"):
            url = url.set(drivername="postgresql+asyncpg")
        return url

    manquantes = [nom.upper() for nom in _VARIABLES_POSTGRES if getattr(s, nom) in (None, "")]
    if manquantes:
        raise RuntimeError(
            "Base PostgreSQL non configurée : définissez DATABASE_URL ou "
            + ", ".join(manquantes)
            + " (ou COLOMB_MODE=bureau pour SQLite)."
        )
    return URL.create(
        "postgresql+asyncpg",
        username=s.postgres_user,
        password=s.postgres_password,
        host=s.postgres_host,
        port=s.postgres_port,
        database=s.postgres_db,
    )


def echo_sql(s: Settings) -> bool:
    """Journal de toutes les requêtes SQL : conservé pour Docker, coupé en mode bureau."""
    return not s.mode_bureau


settings = Settings()
