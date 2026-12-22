"""Configuration commune des tests (chargée avant les modules de test).

Sans base configurée (hors Docker), `database` est importé en mode bureau sur
un dossier temporaire : les tests ne touchent jamais une vraie installation,
ni %LOCALAPPDATA%\\Colomb ni un serveur PostgreSQL. Dans le conteneur Docker,
POSTGRES_* est défini et rien ne change.

Fixtures de base réelle :
- moteur_sqlite : base SQLite vide (tables créées) dans un dossier temporaire ;
- moteur_base : la même chose sur SQLite, puis sur PostgreSQL si
  COLOMB_TEST_PG_URL désigne une base de test dont le nom contient « pytest »
  (elle est vidée et recréée à chaque test) ;
- client_api : TestClient sur les routers de l'application, branché sur un moteur.
"""
import asyncio
import atexit
import os
import shutil
import tempfile

import pytest

if not any(os.environ.get(cle) for cle in ("COLOMB_MODE", "DATABASE_URL", "POSTGRES_HOST")):
    os.environ["COLOMB_MODE"] = "bureau"

if os.environ.get("COLOMB_MODE", "").strip().lower() == "bureau" and not os.environ.get("COLOMB_DATA_DIR"):
    _dossier = tempfile.mkdtemp(prefix="colomb-tests-")
    os.environ["COLOMB_DATA_DIR"] = _dossier
    atexit.register(shutil.rmtree, _dossier, ignore_errors=True)

PG_URL = os.environ.get("COLOMB_TEST_PG_URL")


async def _recreer_tables(moteur, vider=False):
    import models  # noqa: F401  (peuple Base.metadata avec tous les modèles)
    from database import Base
    async with moteur.begin() as conn:
        if vider:
            await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)


def _moteur_sqlite(dossier):
    from sqlalchemy.engine import URL
    from sqlalchemy.pool import NullPool
    from database import creer_moteur
    return creer_moteur(URL.create("sqlite+aiosqlite", database=str(dossier / "colomb.db")),
                        poolclass=NullPool)


def _moteur_postgresql():
    from sqlalchemy.engine import make_url
    from sqlalchemy.pool import NullPool
    from database import creer_moteur
    url = make_url(PG_URL)
    if "pytest" not in (url.database or ""):
        pytest.fail(f"COLOMB_TEST_PG_URL doit viser une base de test (« pytest » dans le nom) : {url.database!r}")
    return creer_moteur(url, poolclass=NullPool)


@pytest.fixture
def moteur_sqlite(tmp_path):
    moteur = _moteur_sqlite(tmp_path)
    asyncio.run(_recreer_tables(moteur))
    yield moteur
    asyncio.run(moteur.dispose())


@pytest.fixture(params=[
    "sqlite",
    pytest.param("postgresql", marks=pytest.mark.skipif(not PG_URL, reason="COLOMB_TEST_PG_URL non défini")),
])
def moteur_base(request, tmp_path):
    if request.param == "sqlite":
        moteur = _moteur_sqlite(tmp_path)
        asyncio.run(_recreer_tables(moteur))
    else:
        moteur = _moteur_postgresql()
        asyncio.run(_recreer_tables(moteur, vider=True))
    yield moteur
    asyncio.run(moteur.dispose())


@pytest.fixture
def client_api():
    """client_api(moteur) -> TestClient sur les mêmes routers et préfixes que main.py.

    erreurs_en_reponse=True : une exception non prévue devient, comme dans
    main.py, une réponse 500 dont le détail est le message de l'exception
    (au lieu de faire échouer le test)."""
    def fabriquer(moteur, erreurs_en_reponse=False):
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        from sqlalchemy.ext.asyncio import AsyncSession
        from sqlalchemy.orm import sessionmaker
        from database import get_db
        from routers import (
            lignees_router, pigeons_router, performances_router, sante_router,
            couples_router, eleveur_router, sport_router, ai_router,
        )
        from routers.concours import router as concours_router
        from routers.concours_feedback import router as feedback_router

        app = FastAPI()
        for routeur in (lignees_router, pigeons_router, performances_router, sante_router,
                        couples_router, eleveur_router, sport_router, ai_router, feedback_router):
            app.include_router(routeur, prefix="/api")
        app.include_router(concours_router, prefix="/api/concours")

        fabrique = sessionmaker(moteur, class_=AsyncSession, expire_on_commit=False)

        async def db_de_test():
            async with fabrique() as session:
                yield session
        app.dependency_overrides[get_db] = db_de_test
        if erreurs_en_reponse:
            from fastapi.responses import JSONResponse

            async def erreur_500(request, exc):   # même réponse que main.global_exception_handler
                return JSONResponse(status_code=500, content={"detail": str(exc)})
            app.add_exception_handler(Exception, erreur_500)
        return TestClient(app, raise_server_exceptions=not erreurs_en_reponse)
    return fabriquer
