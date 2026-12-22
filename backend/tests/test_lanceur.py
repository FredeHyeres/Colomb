"""Lanceur du mode bureau (colomb_bureau.py), dans de vrais processus.

Le lanceur n'est jamais importé ici : il impose COLOMB_MODE=bureau à son import.
"""
import hashlib
import http.server
import json
import os
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
LANCEUR = BACKEND / "colomb_bureau.py"
FRONTEND = BACKEND.parent / "frontend"
WINDOWS = sys.platform == "win32"


def port_libre():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def environnement(local):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("POSTGRES_", "COLOMB_", "DATABASE_URL", "UPLOAD_DIR",
                                "CONFIG_DIR", "FRONTEND_DIR"))}
    env["LOCALAPPDATA"] = str(local)
    return env


def lancer(local, port, cwd):
    return subprocess.Popen(
        [sys.executable, str(LANCEUR), "--port", str(port), "--sans-navigateur"],
        cwd=cwd, env=environnement(local), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8",
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if WINDOWS else 0)


def lancer_et_attendre(local, port, cwd, delai=60):
    sortie = subprocess.run(
        [sys.executable, str(LANCEUR), "--port", str(port), "--sans-navigateur"],
        cwd=cwd, env=environnement(local), capture_output=True, text=True, encoding="utf-8",
        timeout=delai)
    return sortie.returncode, sortie.stdout + sortie.stderr


def obtenir(port, chemin, hote=None):
    requete = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}")
    if hote:
        requete.add_header("Host", hote)
    try:
        with urllib.request.urlopen(requete, timeout=5) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        return erreur.code, ""


def attendre_colomb(port, processus, delai=60):
    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        if processus.poll() is not None:
            pytest.fail(f"Le lanceur s'est arrêté : {processus.stdout.read()}")
        try:
            statut, corps = obtenir(port, "/health")
            if statut == 200 and json.loads(corps).get("application") == "Colomb":
                return
        except OSError:
            pass
        time.sleep(0.2)
    pytest.fail("Colomb ne répond pas")


def arreter(processus):
    """Comme Ctrl+C dans la fenêtre de Colomb."""
    if WINDOWS:
        os.kill(processus.pid, signal.CTRL_BREAK_EVENT)
    else:
        processus.send_signal(signal.SIGINT)
    try:
        sortie, _ = processus.communicate(timeout=30)
    except subprocess.TimeoutExpired:
        processus.kill()
        raise
    return processus.returncode, sortie


@pytest.fixture
def local(tmp_path):
    """%LOCALAPPDATA% d'un utilisateur au nom accentué, avec espaces."""
    return tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"


def test_demarre_sert_colomb_et_s_arrete_proprement(local, tmp_path):
    port = port_libre()
    processus = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, processus)
        base = local / "Colomb" / "colomb.db"
        assert base.is_file()

        statut, page = obtenir(port, "/")
        assert statut == 200
        if FRONTEND.is_dir():
            assert 'src="js/config.js"' in page
        assert obtenir(port, "/api/pigeons/") == (200, "[]")
        assert obtenir(port, "/api/pigeons/", hote=f"colomb.example.com:{port}")[0] == 400

        # Deuxième lancement : Colomb est déjà ouvert, rien n'est redémarré.
        code, sortie = lancer_et_attendre(local, port, tmp_path)
        assert code == 0 and "déjà ouvert" in sortie
    finally:
        code, sortie = arreter(processus)

    assert code == 0, sortie
    assert "Pour fermer Colomb : fermez cette fenêtre" in sortie
    assert "Colomb est fermé." in sortie
    # Arrêt propre : moteur fermé, journal WAL reporté et supprimé.
    assert not Path(f"{base}-wal").exists()
    with sqlite3.connect(base) as c:
        assert c.execute("PRAGMA user_version").fetchone() == (1,)


class _AutreProgramme(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        corps = b'{"status": "ok"}'
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(corps)

    def log_message(self, *args):
        pass


def test_port_pris_par_un_autre_serveur_web(local, tmp_path):
    serveur = http.server.HTTPServer(("127.0.0.1", 0), _AutreProgramme)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    try:
        port = serveur.server_address[1]
        code, sortie = lancer_et_attendre(local, port, tmp_path)
    finally:
        serveur.shutdown()
        serveur.server_close()
    assert code == 2
    assert f"le port {port} est déjà utilisé par un autre programme" in sortie
    assert f"--port {port + 1}" in sortie
    assert not (local / "Colomb" / "colomb.db").exists()   # rien n'a démarré


def test_port_pris_par_un_programme_muet(local, tmp_path):
    with socket.socket() as ecoute:   # accepte la connexion mais ne répond jamais
        ecoute.bind(("127.0.0.1", 0))
        ecoute.listen(5)
        port = ecoute.getsockname()[1]
        code, sortie = lancer_et_attendre(local, port, tmp_path)
    assert code == 2 and "déjà utilisé par un autre programme" in sortie


def test_base_plus_recente_message_clair_sans_ecriture(local, tmp_path):
    base = local / "Colomb" / "colomb.db"
    base.parent.mkdir(parents=True)
    with sqlite3.connect(base) as c:
        c.execute("CREATE TABLE pigeons (id TEXT PRIMARY KEY)")
        c.execute("PRAGMA user_version = 9")
    sqlite3.connect(base).close()
    avant = hashlib.sha256(base.read_bytes()).hexdigest()

    port = port_libre()
    code, sortie = lancer_et_attendre(local, port, tmp_path)
    assert code == 3
    assert "Impossible d'ouvrir Colomb" in sortie and "version 9" in sortie
    assert hashlib.sha256(base.read_bytes()).hexdigest() == avant
    with pytest.raises(OSError):   # aucun serveur démarré
        socket.create_connection(("127.0.0.1", port), timeout=1).close()
