"""config_manager.py — Configuration de premier lancement

Gère le fichier config.json (Docker : /data, volume persistant ;
mode bureau : dossier de données, voir reglages.py) :
- détection du premier lancement
- sauvegarde / chargement de la configuration éleveur
- chargement du catalogue de base (seed) dans la langue choisie, seulement
  s'il est entièrement vide

Expose un router FastAPI avec :
  GET  /api/config/status
  GET  /api/config/lang
  POST /api/config/setup
"""
import importlib
import json
import logging
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, EmailStr
from sqlalchemy import select, func

import reglages
from database import AsyncSessionLocal, engine
from models.eleveur import Eleveur
from models.sport import FeedIngredient, FeedMix, NutritionPlan, Supplement

CONFIG_DIR = reglages.dossier_config(reglages.settings)
CONFIG_PATH = CONFIG_DIR / "config.json"

SEED_MODULES = {
    "fr": "seed_fr",
    "nl": "seed_nl",
    "en": "seed_en",
}

DEFAULT_LANG = "fr"


def check_first_launch() -> bool:
    """Retourne True si aucune configuration n'a encore été enregistrée."""
    return not CONFIG_PATH.exists()


def load_config() -> Optional[dict]:
    """Charge la configuration sauvegardée, ou None si absente."""
    if not CONFIG_PATH.exists():
        return None
    with open(CONFIG_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


def save_config(config: dict) -> None:
    """Sauvegarde la configuration dans config.json (CONFIG_DIR)."""
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, ensure_ascii=False, indent=2)


# Catalogue de base chargé par seed_fr / seed_nl / seed_en.
TABLES_CATALOGUE = (FeedIngredient, Supplement, FeedMix, NutritionPlan)


async def catalogue_vide(moteur=None) -> bool:
    """Vrai si le catalogue de base est ENTIÈREMENT vide : aucun ingrédient,
    supplément, mélange ni plan alimentaire. Le nombre de pigeons n'entre pas
    en compte."""
    async with (moteur or engine).connect() as conn:
        for modele in TABLES_CATALOGUE:
            if await conn.scalar(select(func.count()).select_from(modele)):
                return False
    return True


async def run_seed(lang: str, moteur=None) -> None:
    """Exécute le seed correspondant à la langue donnée."""
    module_name = SEED_MODULES.get(lang, SEED_MODULES[DEFAULT_LANG])
    module = importlib.import_module(module_name)
    await module.main(moteur)


async def charger_catalogue_si_vide(lang: str, moteur=None) -> bool:
    """Charge le catalogue de base s'il est entièrement vide (premier
    lancement, base recréée). Sinon n'y touche pas : ce que l'utilisateur en a
    supprimé ne revient pas. Renvoie True s'il a été chargé."""
    if not await catalogue_vide(moteur):
        return False
    await run_seed(lang, moteur)
    logging.getLogger("colomb.catalogue").info("Catalogue de base chargé (%s)", lang)
    return True


router = APIRouter(prefix="/api/config", tags=["Config"])


class SetupRequest(BaseModel):
    lang: str
    nom: str
    prenom: Optional[str] = None
    nom_colombier: Optional[str] = None
    ville: Optional[str] = None
    pays: Optional[str] = None
    federation: Optional[str] = None
    email: Optional[EmailStr] = None


@router.get("/status")
async def get_config_status():
    import messages_bureau
    return {
        "first_launch": check_first_launch(),
        "config": load_config(),
        # Colomb installé : langue choisie pendant l'installation, proposée par
        # l'assistant de premier lancement (None sous Docker et dans le dépôt).
        "langue_installation": messages_bureau.langue_installation(),
    }


@router.get("/lang")
async def get_config_lang():
    config = load_config()
    lang = (config or {}).get("lang", DEFAULT_LANG)
    return {"lang": lang}


@router.post("/setup")
async def setup_config(body: SetupRequest):
    if body.lang not in SEED_MODULES:
        raise HTTPException(status_code=400, detail=f"Langue non supportée : {body.lang}")

    save_config(body.model_dump())

    try:
        await charger_catalogue_si_vide(body.lang)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Échec du seed : {exc}")

    # La fiche éleveur reçoit ce que l'assistant a demandé. L'application n'en
    # gère qu'une : on la crée si elle n'existe pas encore. Le pays et la langue
    # n'ont pas de colonne dans la fiche : ils restent dans config.json.
    async with AsyncSessionLocal() as db:
        result = await db.execute(select(Eleveur))
        eleveur = result.scalars().first()
        if eleveur is None:
            eleveur = Eleveur()
            db.add(eleveur)
        eleveur.nom = body.nom
        eleveur.prenom = body.prenom
        eleveur.nom_colombier = body.nom_colombier
        eleveur.ville = body.ville
        eleveur.email = body.email
        eleveur.association = body.federation
        await db.commit()

    return {"success": True}
