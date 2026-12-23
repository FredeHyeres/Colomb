from fastapi import BackgroundTasks, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.trustedhost import TrustedHostMiddleware
from contextlib import asynccontextmanager
import asyncio
import logging
import mimetypes

import copies_auto
import reglages
import restauration
import version_base
from database import engine, Base
from pages_a_jour import PagesAJourMiddleware
from protection_locale import OrigineLocaleMiddleware
from routers import (
    lignees_router,
    pigeons_router,
    performances_router,
    sante_router,
    couples_router,
    eleveur_router,
    sport_router,
    ai_router,
)
from routers.concours_feedback import router as feedback_router
from routers.concours import router as concours_router
import config_manager
from migrate_statut_ancetre import ajouter_statut_ancetre

# Mode bureau : journal.py (fichier colomb.log). Docker : journal de Docker.
log = logging.getLogger("colomb.serveur")

# Types des fichiers servis : sous Windows, le registre peut associer .js à
# text/plain, ce que certains navigateurs refusent pour un script.
for _type, _extension in (("text/javascript", ".js"), ("text/css", ".css"),
                          ("application/json", ".json"), ("image/svg+xml", ".svg"),
                          ("font/woff2", ".woff2"), ("font/ttf", ".ttf")):
    mimetypes.add_type(_type, _extension)

DOSSIER_FRONTEND = reglages.dossier_frontend(reglages.settings)


# Créer les tables au démarrage
@asynccontextmanager
async def lifespan(app: FastAPI):
    # Mode bureau : avant toute autre chose, termine une restauration de
    # sauvegarde interrompue (coupure de courant, processus tué) en remettant
    # les données d'avant (le lanceur l'a déjà fait s'il a démarré Colomb).
    if reglages.settings.mode_bureau:
        rapport = await asyncio.to_thread(restauration.au_demarrage)
        if rapport is not None:
            print(restauration.message_recuperation(rapport), flush=True)
            log.warning("Restauration interrompue : données d'avant remises (copie %s)", rapport.copie.name)
    # Mode bureau (SQLite) : version de la base avant toute ouverture. Crée la
    # base, applique les migrations (copie de sauvegarde avant), ou refuse de
    # démarrer sans rien écrire si la base vient d'une version plus récente.
    if engine.dialect.name == "sqlite":
        await asyncio.to_thread(version_base.preparer, engine.url.database)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # Base PostgreSQL existante : ajoute le statut « ancêtre » (sans effet s'il
    # existe déjà, ni sous SQLite où le statut est un simple texte).
    async with engine.begin() as conn:
        await ajouter_statut_ancetre(conn)

    # Mode bureau : copie automatique de la base, une fois par jour (les 7
    # dernières sont gardées). En cas d'échec (disque plein…), Colomb démarre
    # quand même, avec un avertissement (fenêtre et « Mon Élevage »).
    if reglages.settings.mode_bureau:
        etat = await asyncio.to_thread(copies_auto.copie_du_jour, engine.url.database)
        if etat.statut == "echec":
            print(copies_auto.message_echec(etat), flush=True)
            log.warning("Copie du jour impossible : %s", etat.erreur)
        else:
            log.info("Copie du jour : %s", "faite" if etat.statut == "faite" else "déjà faite")

    # Premier lancement : on n'exécute pas le seed automatiquement,
    # l'utilisateur le déclenche via l'assistant de configuration (POST /api/config/setup).
    # Configuration existante : le catalogue de base (ingrédients, suppléments,
    # mélanges, plans alimentaires) est rechargé dans la langue choisie
    # seulement s'il est ENTIÈREMENT vide (ex. volume DB recréé). Ce que
    # l'utilisateur en a supprimé ne revient pas ; le nombre de pigeons
    # n'entre pas en compte.
    if not config_manager.check_first_launch():
        config = config_manager.load_config()
        if config:
            await config_manager.charger_catalogue_si_vide(config.get("lang", config_manager.DEFAULT_LANG))

    yield

    # Arrêt : ferme proprement les connexions (SQLite : le journal WAL est
    # reporté dans colomb.db et les fichiers -wal et -shm disparaissent).
    await engine.dispose()

from version_colomb import VERSION as APP_VERSION  # fichier backend/VERSION

app = FastAPI(
    title="Colombophilie API",
    description="Gestion d'élevage de pigeons voyageurs",
    version=APP_VERSION,
    lifespan=lifespan
)

# CORS — permet au frontend (nginx, :8080) d'appeler l'API (:8001) sous Docker.
# Mode bureau : pages et API sont à la même adresse, aucune autre origine n'a
# à lire les réponses de Colomb (en particulier une sauvegarde complète).
ALLOWED_ORIGINS = [] if reglages.settings.mode_bureau else ["http://localhost:8080", "http://127.0.0.1:8080"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mode bureau :
# - pendant une restauration de sauvegarde, les autres requêtes attendent
#   (routers/sauvegarde.py) ;
# - refuse les POST, PUT, PATCH et DELETE envoyés par une autre page que Colomb
#   (en-tête Origin présent et différent ; réponse 403, voir protection_locale.py) ;
# - refuse toute requête dont l'en-tête Host n'est pas 127.0.0.1 ou localhost
#   (réponse 400). Une page web ouverte dans le navigateur ne peut ainsi pas
#   atteindre Colomb en se faisant passer pour un autre nom de domaine
#   (« DNS rebinding »). Ajouté en dernier, donc vérifié en premier ;
# - pages, scripts et photos : « Cache-Control: no-cache » (pages_a_jour.py),
#   jamais d'anciennes pages après une mise à jour ni d'anciennes photos après
#   une restauration.
if reglages.settings.mode_bureau:
    from routers.sauvegarde import GardeRestauration, router as sauvegarde_router
    app.add_middleware(PagesAJourMiddleware)
    app.add_middleware(GardeRestauration)
    app.add_middleware(OrigineLocaleMiddleware, hotes=reglages.HOTES_BUREAU)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=reglages.HOTES_BUREAU)


@app.exception_handler(StarletteHTTPException)
async def http_exception_handler(request: Request, exc: StarletteHTTPException):
    origin = request.headers.get("origin", "")
    headers = {}
    if origin in ALLOWED_ORIGINS:
        headers["Access-Control-Allow-Origin"] = origin
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
        headers=headers,
    )


# Garantit que les headers CORS sont présents même sur les 500
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    origin = request.headers.get("origin", "")
    headers = {}
    if origin in ALLOWED_ORIGINS:
        headers["Access-Control-Allow-Origin"] = origin
    # La trace complète est notée par le serveur (uvicorn), qui reçoit l'erreur
    # ensuite ; ici, la requête concernée (sans son contenu).
    log.error("Erreur interne sur %s %s (%s)", request.method, request.url.path, type(exc).__name__)
    return JSONResponse(
        status_code=500,
        content={"detail": str(exc)},
        headers=headers,
    )

# Servir les photos uploadées. StaticFiles vérifie le dossier dès maintenant :
# il est donc créé avant (Docker : /app/uploads ; bureau : dossier de données).
reglages.creer_dossiers(reglages.settings)
app.mount("/uploads", StaticFiles(directory=reglages.dossier_photos(reglages.settings)), name="uploads")

# Inclure les routers
app.include_router(lignees_router, prefix="/api")
app.include_router(pigeons_router, prefix="/api")
app.include_router(performances_router, prefix="/api")
app.include_router(sante_router, prefix="/api")
app.include_router(couples_router, prefix="/api")
app.include_router(eleveur_router, prefix="/api")
app.include_router(sport_router, prefix="/api", tags=["sport"])
app.include_router(ai_router, prefix="/api", tags=["ai"])
app.include_router(feedback_router, prefix="/api", tags=["AI Feedback"])
app.include_router(concours_router, prefix="/api/concours", tags=["Concours"])
app.include_router(config_manager.router)
# Sauvegarde et restauration : mode bureau seulement (absentes sous Docker).
if reglages.settings.mode_bureau:
    app.include_router(sauvegarde_router)


if DOSSIER_FRONTEND is None:
    @app.get("/")
    async def root():
        return {
            "message": "Colombophilie API",
            "version": APP_VERSION,
            "docs": "/docs"
        }


@app.get("/health")
async def health():
    # « application » permet au lanceur du mode bureau de vérifier que c'est
    # bien Colomb qui répond sur le port ; « mode » permet aux pages d'afficher
    # « Quitter Colomb » en mode bureau seulement.
    return {"status": "ok", "application": "Colomb", "version": APP_VERSION,
            "mode": reglages.settings.colomb_mode}


# Mode bureau : « Quitter Colomb » (menu des pages). Un POST, donc soumis au
# contrôle d'Origin : une autre page web ne peut pas arrêter Colomb. Le lanceur
# (colomb_bureau.py) fournit app.state.arreter_colomb ; l'arrêt commence une
# fois la réponse envoyée et se déroule comme un Ctrl+C dans la fenêtre :
# connexions fermées, base SQLite reportée, puis la fenêtre se ferme.
# Absent sous Docker (404).
if reglages.settings.mode_bureau:
    @app.post("/api/bureau/quitter", status_code=202)
    async def quitter_colomb(request: Request, taches: BackgroundTasks):
        arreter = getattr(request.app.state, "arreter_colomb", None)
        if arreter is None:
            raise HTTPException(
                status_code=503,
                detail="Colomb n'a pas été lancé par Colomb.bat : pour l'arrêter, "
                       "fermez la fenêtre où il tourne (ou Ctrl+C).")
        taches.add_task(arreter)
        return {"arret": "en cours"}


# Mode bureau : les pages web, à la même adresse que l'API (Docker : nginx).
# Monté en dernier : /api, /uploads, /docs et /health restent prioritaires.
if DOSSIER_FRONTEND is not None:
    app.mount("/", StaticFiles(directory=DOSSIER_FRONTEND, html=True), name="frontend")