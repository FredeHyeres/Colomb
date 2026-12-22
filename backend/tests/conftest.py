"""Configuration commune des tests (chargée avant les modules de test).

Sans base configurée (hors Docker), `database` est importé en mode bureau sur
un dossier temporaire : les tests ne touchent jamais une vraie installation,
ni %LOCALAPPDATA%\\Colomb ni un serveur PostgreSQL. Dans le conteneur Docker,
POSTGRES_* est défini et rien ne change.
"""
import atexit
import os
import shutil
import tempfile

if not any(os.environ.get(cle) for cle in ("COLOMB_MODE", "DATABASE_URL", "POSTGRES_HOST")):
    os.environ["COLOMB_MODE"] = "bureau"

if os.environ.get("COLOMB_MODE", "").strip().lower() == "bureau" and not os.environ.get("COLOMB_DATA_DIR"):
    _dossier = tempfile.mkdtemp(prefix="colomb-tests-")
    os.environ["COLOMB_DATA_DIR"] = _dossier
    atexit.register(shutil.rmtree, _dossier, ignore_errors=True)
