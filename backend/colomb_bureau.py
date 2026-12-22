"""colomb_bureau.py — Lance Colomb en mode bureau et ouvre le navigateur.

Mode bureau : base SQLite et photos dans le dossier de données de
l'utilisateur (%LOCALAPPDATA%\\Colomb), sans Docker ni PostgreSQL. Pages et
API sont servies à une seule adresse, http://127.0.0.1:8770/, accessible
depuis cet ordinateur seulement.

Lancement : Colomb.bat (à la racine du dépôt), ou
    python backend/colomb_bureau.py [--port 8770] [--sans-navigateur]

Fermeture : fermer la fenêtre de Colomb, ou Ctrl+C dans cette fenêtre.
Colomb s'arrête proprement (connexions fermées, journal SQLite reporté dans
colomb.db). Fermer l'onglet du navigateur ne ferme pas Colomb.

Avant de démarrer, le lanceur vérifie le port :
- libre : démarre Colomb, puis ouvre le navigateur une fois que Colomb répond ;
- occupé par Colomb (déjà ouvert) : ouvre simplement le navigateur ;
- occupé par un autre programme : message clair, rien n'est démarré.
"""
import argparse
import json
import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

# Avant tout import de l'application : le mode est lu à l'import de reglages.
os.environ["COLOMB_MODE"] = "bureau"

# Sortie redirigée vers un fichier (encodage Windows par défaut) : les messages
# accentués ou avec emoji (seeds) ne doivent jamais faire échouer Colomb.
for _flux in (sys.stdout, sys.stderr):
    if _flux is not None and hasattr(_flux, "reconfigure"):
        _flux.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

HOTE = "127.0.0.1"
PORT_PAR_DEFAUT = 8770

LIBRE, COLOMB, AUTRE = "libre", "colomb", "autre"

CODE_PORT_PRIS = 2
CODE_BASE = 3
CODE_DEMARRAGE = 4


def adresse(port: int) -> str:
    return f"http://{HOTE}:{port}/"


def qui_repond(port: int, delai: float = 3.0) -> str:
    """LIBRE si rien n'écoute sur le port, COLOMB si c'est Colomb, AUTRE sinon."""
    try:
        with socket.create_connection((HOTE, port), timeout=delai):
            pass
    except OSError:
        return LIBRE
    try:
        with urllib.request.urlopen(f"{adresse(port)}health", timeout=delai) as reponse:
            donnees = json.loads(reponse.read().decode("utf-8"))
        return COLOMB if donnees.get("application") == "Colomb" else AUTRE
    except (OSError, ValueError, urllib.error.URLError, AttributeError):
        return AUTRE


def message_port_pris(port: int) -> str:
    return (
        f"Impossible de démarrer Colomb : le port {port} est déjà utilisé par un autre "
        f"programme (ce n'est pas Colomb qui répond à l'adresse {adresse(port)}).\n"
        f"Fermez ce programme puis relancez Colomb, ou choisissez un autre port :\n"
        f"    Colomb.bat --port {port + 1}"
    )


def preparer_base():
    """Version de la base : création, migrations (avec sauvegarde) ou refus.
    Fait ici pour afficher un message clair ; main.py le refait sans effet."""
    import reglages
    import version_base

    fichier = Path(reglages.url_base(reglages.settings).database)
    version_base.preparer(fichier)
    return fichier


def ouvrir_quand_pret(serveur, port: int, ouvrir_navigateur: bool, pret: threading.Event):
    """Attend que le serveur ait démarré et que Colomb réponde, puis ouvre le navigateur."""
    limite = time.monotonic() + 60
    while not serveur.started and time.monotonic() < limite and not serveur.should_exit:
        time.sleep(0.1)
    if not serveur.started:
        return
    if qui_repond(port) != COLOMB:
        print(f"⚠️  Colomb a démarré mais ne répond pas à l'adresse {adresse(port)}.", flush=True)
        return
    pret.set()
    print(
        f"\nColomb est ouvert dans votre navigateur : {adresse(port)}\n"
        f"Si la page ne s'ouvre pas, copiez cette adresse dans votre navigateur.\n"
        f"Pour fermer Colomb : fermez cette fenêtre (ou appuyez sur Ctrl+C).\n"
        f"Fermer seulement l'onglet du navigateur ne ferme pas Colomb.\n",
        flush=True,
    )
    if ouvrir_navigateur:
        webbrowser.open(adresse(port))


def surveiller_fermeture_windows(serveur, termine: threading.Event):
    """Fenêtre fermée, Ctrl+C ou Ctrl+Pause : arrêt propre du serveur.

    Windows coupe le processus quelques secondes après la fermeture de la
    fenêtre : on attend jusqu'à 4,5 s que Colomb ait fini de s'arrêter."""
    import ctypes
    from ctypes import wintypes

    CTRL_C, CTRL_BREAK, CTRL_CLOSE = 0, 1, 2

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
    def gestionnaire(evenement):
        if evenement not in (CTRL_C, CTRL_BREAK, CTRL_CLOSE):
            return False
        if serveur.should_exit:          # deuxième demande : arrêt immédiat
            serveur.force_exit = True
        serveur.should_exit = True
        if evenement == CTRL_CLOSE:
            termine.wait(4.5)
        return True

    ctypes.windll.kernel32.SetConsoleCtrlHandler(gestionnaire, True)
    return gestionnaire                  # à garder en vie tant que le serveur tourne


def main(argv=None) -> int:
    options = argparse.ArgumentParser(description="Lance Colomb en mode bureau.")
    options.add_argument("--port", type=int, default=int(os.environ.get("COLOMB_PORT", PORT_PAR_DEFAUT)))
    options.add_argument("--sans-navigateur", action="store_true",
                         help="ne pas ouvrir le navigateur (tests, démarrage automatique)")
    args = options.parse_args(argv)
    port = args.port

    etat = qui_repond(port)
    if etat == COLOMB:
        print(f"Colomb est déjà ouvert : {adresse(port)}", flush=True)
        if not args.sans_navigateur:
            webbrowser.open(adresse(port))
        return 0
    if etat == AUTRE:
        print(message_port_pris(port), flush=True)
        return CODE_PORT_PRIS

    import version_base
    try:
        fichier = preparer_base()
    except version_base.BasePlusRecente as erreur:
        print(f"Impossible d'ouvrir Colomb.\n{erreur}", flush=True)
        return CODE_BASE
    except version_base.MigrationImpossible as erreur:
        print(f"Impossible d'ouvrir Colomb.\n{erreur}", flush=True)
        return CODE_BASE
    print(f"Colomb démarre… (données : {fichier.parent})", flush=True)

    import uvicorn
    from main import app

    serveur = uvicorn.Server(uvicorn.Config(app, host=HOTE, port=port, log_level="warning",
                                            access_log=False))
    pret, termine = threading.Event(), threading.Event()
    garde = surveiller_fermeture_windows(serveur, termine) if sys.platform == "win32" else None
    threading.Thread(target=ouvrir_quand_pret, daemon=True,
                     args=(serveur, port, not args.sans_navigateur, pret)).start()
    try:
        serveur.run()
    except KeyboardInterrupt:            # signal reçu pendant l'arrêt (hors Windows)
        pass
    except SystemExit:                   # le port a été pris entre-temps
        if qui_repond(port) != LIBRE:
            print(message_port_pris(port), flush=True)
            return CODE_PORT_PRIS
        raise
    finally:
        termine.set()
        del garde

    if not serveur.started:
        print("Colomb n'a pas pu démarrer (voir le message ci-dessus).", flush=True)
        return CODE_DEMARRAGE
    print("Colomb est fermé.", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
