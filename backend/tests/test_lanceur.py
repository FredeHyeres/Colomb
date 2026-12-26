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
from contextlib import closing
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
    # Messages du lanceur en français, quelle que soit la langue de Windows
    # (machine de GitHub en anglais) ; les autres langues : test_lanceur_sans_fenetre.py.
    env["COLOMB_LANGUE"] = "fr"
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
        with erreur:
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


def attendre_pret(local, delai=30):
    """Colomb répond, puis le lanceur note colomb-en-cours.json (et « prêt »
    dans le journal) : attendre ce fichier avant de l'arrêter.

    Le lanceur l'écrit à côté puis le renomme (os.replace). Sous Windows, le
    fichier apparaît sous son nom alors que le renommage le tient encore
    ouvert : une lecture à cet instant est refusée (PermissionError, errno 13),
    comme le fait aussi lire_en_cours() du lanceur. Ce refus passager est donc
    réessayé ; le fichier doit toujours être lisible avant la fin du délai."""
    fichier = Path(local) / "Colomb" / "colomb-en-cours.json"
    limite = time.monotonic() + delai
    refus = None
    while time.monotonic() < limite:
        if fichier.is_file():
            try:
                return json.loads(fichier.read_text(encoding="utf-8"))
            except PermissionError as erreur:     # renommage en train de se terminer
                refus = erreur
        time.sleep(0.1)
    if refus:
        pytest.fail(f"colomb-en-cours.json est resté illisible : {refus}")
    pytest.fail("colomb-en-cours.json n'a pas été écrit")


def test_attendre_pret_reessaie_une_lecture_refusee_pendant_le_renommage(tmp_path, monkeypatch):
    """Course vue chez GitHub : le fichier existe, mais sa première lecture
    est refusée. attendre_pret réessaie et rend son contenu ; un refus qui
    dure jusqu'à la fin du délai fait toujours échouer."""
    fichier = tmp_path / "Colomb" / "colomb-en-cours.json"
    fichier.parent.mkdir()
    fichier.write_text('{"port": 8770}', encoding="utf-8")
    lire = Path.read_text
    refus_restants = [2]

    def lecture_refusee(chemin, *args, **kwargs):
        if chemin == fichier and refus_restants[0]:
            refus_restants[0] -= 1
            raise PermissionError(13, "Permission denied", str(chemin))
        return lire(chemin, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", lecture_refusee)
    assert attendre_pret(tmp_path) == {"port": 8770}
    assert refus_restants == [0]
    refus_restants[0] = 10 ** 6
    with pytest.raises(pytest.fail.Exception, match="resté illisible"):
        attendre_pret(tmp_path, delai=0.5)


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
        assert json.loads(obtenir(port, "/health")[1])["mode"] == "bureau"

        # Deuxième lancement : Colomb est déjà ouvert, rien n'est redémarré. Le
        # message reste affiché environ 5 secondes avant que la fenêtre se ferme.
        debut = time.monotonic()
        code, sortie2 = lancer_et_attendre(local, port, tmp_path)
        duree = time.monotonic() - debut
        assert code == 0 and "Colomb est déjà ouvert" in sortie2
        assert "« Quitter Colomb »" in sortie2 and "se ferme dans 5 secondes" in sortie2
        assert 4.5 <= duree < 30, duree
        assert processus.poll() is None          # le premier Colomb tourne toujours
    finally:
        code, sortie = arreter(processus)

    assert code == 0, sortie
    assert "Pour fermer Colomb : fermez cette fenêtre" in sortie
    assert "« Quitter Colomb » dans le menu" in sortie
    assert "Colomb est fermé." in sortie
    # Arrêt propre : moteur fermé, journal WAL reporté et supprimé.
    assert not Path(f"{base}-wal").exists()
    with closing(sqlite3.connect(base)) as c, c:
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
    with closing(sqlite3.connect(base)) as c, c:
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


# --- Base illisible, sauvegarde impossible, dossier inaccessible ---------------
# Message clair, sans trace Python, et rien n'est écrit ni recréé.

def base_colomb(local):
    """Base Colomb valide (version 1) avec un pigeon, comme après un premier lancement."""
    from version_base import preparer
    base = local / "Colomb" / "colomb.db"
    preparer(base)
    with closing(sqlite3.connect(base)) as c, c:
        c.execute("INSERT INTO pigeons (id, date_creation, matricule, annee_naissance, sexe, statut,"
                  " titre_propriete) VALUES ('p1', '2026-01-01 00:00:00', 'BE-2020-1', 2020, 'male',"
                  " 'actif', 1)")
        c.executemany("INSERT INTO lignees (id, nom) VALUES (?, ?)",
                      [(f"l{i}", f"{i:05d}" + "x" * 300) for i in range(3000)])
    sqlite3.connect(base).close()
    return base


def empreinte(fichier):
    return hashlib.sha256(Path(fichier).read_bytes()).hexdigest()


def sans_serveur(port):
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1).close()


@pytest.mark.parametrize("abimer", ["pas_une_base", "page_ecrasee"])
def test_base_illisible_message_clair_jamais_recreee(local, tmp_path, abimer):
    if abimer == "pas_une_base":
        base = local / "Colomb" / "colomb.db"
        base.parent.mkdir(parents=True)
        base.write_bytes(b"Ceci n'est pas une base de donnees SQLite." * 100)
    else:
        base = base_colomb(local)
        with open(base, "r+b") as f:
            f.seek(4096 * 20)
            f.write(b"\xff" * 4096)
    avant = empreinte(base)
    port = port_libre()
    code, sortie = lancer_et_attendre(local, port, tmp_path)
    assert code == 3, sortie
    assert "Impossible d'ouvrir Colomb" in sortie and "ne peut pas être lue" in sortie
    assert "n'en crée pas de nouvelle" in sortie and "sauvegardes" in sortie
    assert "Traceback" not in sortie
    assert empreinte(base) == avant
    sans_serveur(port)


SANS_COPIE = r'''
import sys
sys.path.insert(0, sys.argv[1])
import colomb_bureau, version_base     # colomb_bureau impose le mode bureau
version_base.VERSION_ACTUELLE = 2      # migration fictive : ajoute une colonne
version_base.MIGRATIONS = {2: lambda conn: conn.exec_driver_sql("ALTER TABLE lignees ADD COLUMN essai VARCHAR")}
sys.exit(colomb_bureau.main(["--port", sys.argv[2], "--sans-navigateur"]))
'''


def test_sauvegarde_impossible_avant_migration(local, tmp_path):
    base = base_colomb(local)
    (base.parent / "sauvegardes").write_text("un fichier à la place du dossier des copies")
    avant = empreinte(base)
    port = port_libre()
    sortie = subprocess.run([sys.executable, "-c", SANS_COPIE, str(BACKEND), str(port)],
                            cwd=tmp_path, env=environnement(local), capture_output=True,
                            text=True, encoding="utf-8", timeout=60)
    texte = sortie.stdout + sortie.stderr
    assert sortie.returncode == 3, texte
    assert "n'a pas pu en faire d'abord une copie de sauvegarde" in texte
    assert "la base n'a pas été modifiée" in texte and "Traceback" not in texte
    assert empreinte(base) == avant
    with closing(sqlite3.connect(base)) as c, c:
        assert c.execute("PRAGMA user_version").fetchone() == (1,)
    sans_serveur(port)


def test_dossier_de_donnees_inaccessible(local, tmp_path):
    local.mkdir(parents=True)
    (local / "Colomb").write_text("un fichier à la place du dossier de données")
    port = port_libre()
    code, sortie = lancer_et_attendre(local, port, tmp_path)
    assert code == 5, sortie
    assert "n'est pas accessible en écriture" in sortie and "COLOMB_DATA_DIR" in sortie
    assert "Traceback" not in sortie
    assert (local / "Colomb").read_text() == "un fichier à la place du dossier de données"
    sans_serveur(port)


@pytest.mark.skipif(not WINDOWS and os.geteuid() == 0, reason="root ignore les droits de fichier")
def test_base_en_lecture_seule(local, tmp_path):
    import stat
    base = base_colomb(local)
    avant = empreinte(base)
    os.chmod(base, stat.S_IREAD)
    try:
        port = port_libre()
        code, sortie = lancer_et_attendre(local, port, tmp_path)
    finally:
        os.chmod(base, stat.S_IREAD | stat.S_IWRITE)
    assert code == 5, sortie
    assert "ne peut pas être modifiée" in sortie and "lecture seule" in sortie
    assert "Traceback" not in sortie
    assert empreinte(base) == avant


def envoyer(port, chemin, methode="POST", origine=None):
    requete = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}", method=methode, data=b"")
    if origine:
        requete.add_header("Origin", origine)
    try:
        with urllib.request.urlopen(requete, timeout=5) as r:
            return r.status, r.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        with erreur:
            return erreur.code, erreur.read().decode("utf-8")


def test_quitter_colomb_depuis_le_menu(local, tmp_path):
    """« Quitter Colomb » : une autre page est refusée ; la page de Colomb arrête
    Colomb proprement, et le lanceur se termine (la fenêtre se ferme)."""
    port = port_libre()
    processus = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, processus)
        assert envoyer(port, "/api/bureau/quitter", origine="https://site-quelconque.example")[0] == 403
        assert envoyer(port, "/api/bureau/quitter", origine="null")[0] == 403
        assert envoyer(port, "/api/bureau/quitter", methode="GET")[0] in (404, 405)
        assert processus.poll() is None and obtenir(port, "/health")[0] == 200

        statut, corps = envoyer(port, "/api/bureau/quitter", origine=f"http://127.0.0.1:{port}")
        assert statut == 202 and json.loads(corps) == {"arret": "en cours"}
        sortie, _ = processus.communicate(timeout=30)
    finally:
        if processus.poll() is None:
            processus.kill()
            processus.communicate()
    assert processus.returncode == 0, sortie
    assert "Colomb est fermé." in sortie and "Traceback" not in sortie
    base = local / "Colomb" / "colomb.db"
    assert not Path(f"{base}-wal").exists()          # arrêt propre : journal reporté
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), timeout=1).close()

