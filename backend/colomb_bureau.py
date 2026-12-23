"""colomb_bureau.py — Lance Colomb en mode bureau et ouvre le navigateur.

Mode bureau : base SQLite et photos dans le dossier de données de
l'utilisateur (%LOCALAPPDATA%\\Colomb), sans Docker ni PostgreSQL. Pages et
API sont servies à une seule adresse, http://127.0.0.1:8770/, accessible
depuis cet ordinateur seulement.

Lancement : Colomb.bat (à la racine du dépôt), ou
    python backend/colomb_bureau.py [--port 8770] [--sans-navigateur]

Fermeture : « Quitter Colomb » dans le menu des pages, ou fermer la fenêtre
de Colomb, ou Ctrl+C dans cette fenêtre. Colomb s'arrête proprement
(connexions fermées, journal SQLite reporté dans colomb.db). Fermer l'onglet
du navigateur ne ferme pas Colomb.

Avant de démarrer, le lanceur vérifie le port :
- libre : démarre Colomb, puis ouvre le navigateur une fois que Colomb répond ;
- occupé par Colomb (déjà ouvert) : ouvre simplement le navigateur, et laisse
  le message affiché 5 secondes (dont : « Quitter Colomb » arrête Colomb)
  avant que la fenêtre ne se ferme ;
- occupé par un autre programme : message clair, rien n'est démarré.

Puis il vérifie, avec un message clair et sans trace Python :
- que le dossier de données et colomb.db sont accessibles en écriture ;
- qu'aucune restauration de sauvegarde n'a été interrompue (coupure de
  courant, processus tué) : sinon, avant toute autre chose, il remet la base,
  les photos et les réglages d'avant la restauration (restauration.py) ;
- que la base est lisible et intègre (sinon rien n'est écrit, et aucune
  nouvelle base n'est créée à sa place) ;
- qu'elle n'est pas plus récente que l'application ;
- qu'une éventuelle migration, et sa copie de sauvegarde préalable, réussit.

Tout est aussi noté dans le journal (journal.py) :
<dossier de données>\\journaux\\colomb.log, avec la trace complète des erreurs.
"""
import argparse
import json
import logging
import os
import platform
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
CODE_DOSSIER = 5

DELAI_DEJA_OUVERT = 5   # secondes pendant lesquelles le message reste lisible

log = logging.getLogger("colomb.lanceur")


def dire(message: str, niveau: int = logging.INFO) -> None:
    """Affiche le message dans la fenêtre et le note dans le journal."""
    print(message, flush=True)
    log.log(niveau, message)

# Gestionnaire de fermeture de la fenêtre : gardé en vie jusqu'à la fin du
# processus. Libéré plus tôt, un Ctrl+C reçu pendant l'arrêt appellerait une
# fonction qui n'existe plus.
_GESTIONNAIRES = []


class DossierInaccessible(RuntimeError):
    pass


def verifier_ecriture(fichier: Path) -> None:
    """Le dossier de données doit pouvoir être créé et modifié, et colomb.db,
    s'il existe, ouvert en écriture. N'écrit rien de durable."""
    dossier = fichier.parent
    try:
        dossier.mkdir(parents=True, exist_ok=True)
        essai = dossier / f".colomb-essai-ecriture-{os.getpid()}.tmp"
        essai.write_bytes(b"ok")
        essai.unlink()
    except OSError as exc:
        raise DossierInaccessible(
            f"Le dossier de données de Colomb n'est pas accessible en écriture :\n    {dossier}\n"
            f"(détail : {exc}).\n"
            f"Colomb y enregistre la base, les photos et les réglages. Vérifiez que ce dossier "
            f"n'est pas en lecture seule et que le disque n'est pas plein, ou choisissez un "
            f"autre dossier avec la variable COLOMB_DATA_DIR."
        ) from exc
    if fichier.is_file():
        try:
            with open(fichier, "r+b"):
                pass
        except OSError as exc:
            raise DossierInaccessible(
                f"La base de données de Colomb ne peut pas être modifiée :\n    {fichier}\n"
                f"(détail : {exc}).\n"
                f"Le fichier est peut-être en lecture seule (Propriétés du fichier) ou bloqué "
                f"par un autre programme. Corrigez cela puis relancez Colomb ; la base n'a pas "
                f"été modifiée."
            ) from exc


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


def message_deja_ouvert(port: int, navigateur: bool) -> str:
    return (
        f"Colomb est déjà ouvert : {adresse(port)}\n"
        + ("Le navigateur va l'afficher. " if navigateur else "")
        + "Colomb continue de tourner dans sa première fenêtre.\n"
        f"Pour arrêter Colomb : choisissez « Quitter Colomb » dans le menu de Colomb, "
        f"ou fermez la fenêtre où il tourne.\n"
        f"Cette fenêtre se ferme dans {DELAI_DEJA_OUVERT} secondes…"
    )


def message_port_pris(port: int) -> str:
    return (
        f"Impossible de démarrer Colomb : le port {port} est déjà utilisé par un autre "
        f"programme (ce n'est pas Colomb qui répond à l'adresse {adresse(port)}).\n"
        f"Fermez ce programme puis relancez Colomb, ou choisissez un autre port :\n"
        f"    Colomb.bat --port {port + 1}"
    )


def preparer_base():
    """Dossier accessible, restauration interrompue terminée, puis version de
    la base : création, migrations (avec sauvegarde) ou refus. Fait ici pour
    afficher un message clair ; main.py le refait sans effet."""
    import reglages
    import restauration
    import version_base

    fichier = Path(reglages.url_base(reglages.settings).database)
    verifier_ecriture(fichier)
    rapport = restauration.au_demarrage()
    if rapport is not None:
        dire(restauration.message_recuperation(rapport), logging.WARNING)
    etat = version_base.preparer(fichier)
    if etat.version_avant is None:
        log.info("Base créée (version %s)", etat.version_apres)
    elif etat.version_avant != etat.version_apres:
        log.info("Base mise à jour : version %s vers %s (copie d'avant : %s)", etat.version_avant,
                 etat.version_apres, etat.copie.name if etat.copie else "aucune")
    else:
        log.info("Base en version %s", etat.version_apres)
    return fichier


def ouvrir_quand_pret(serveur, port: int, ouvrir_navigateur: bool, pret: threading.Event):
    """Attend que le serveur ait démarré et que Colomb réponde, puis ouvre le navigateur."""
    limite = time.monotonic() + 60
    while not serveur.started and time.monotonic() < limite and not serveur.should_exit:
        time.sleep(0.1)
    if not serveur.started:
        return
    if qui_repond(port) != COLOMB:
        dire(f"⚠️  Colomb a démarré mais ne répond pas à l'adresse {adresse(port)}.", logging.WARNING)
        return
    pret.set()
    log.info("Colomb est prêt : %s", adresse(port))
    print(
        f"\nColomb est ouvert dans votre navigateur : {adresse(port)}\n"
        f"Si la page ne s'ouvre pas, copiez cette adresse dans votre navigateur.\n"
        f"Pour fermer Colomb : fermez cette fenêtre (ou appuyez sur Ctrl+C),\n"
        f"ou choisissez « Quitter Colomb » dans le menu de Colomb.\n"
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
    _GESTIONNAIRES.append(gestionnaire)


def main(argv=None) -> int:
    options = argparse.ArgumentParser(description="Lance Colomb en mode bureau.")
    options.add_argument("--port", type=int, default=int(os.environ.get("COLOMB_PORT", PORT_PAR_DEFAUT)))
    options.add_argument("--sans-navigateur", action="store_true",
                         help="ne pas ouvrir le navigateur (tests, démarrage automatique)")
    args = options.parse_args(argv)
    port = args.port

    import journal
    import reglages
    from version_colomb import VERSION
    journal.configurer(reglages.dossier_donnees(reglages.settings), console=sys.stdout is not None)
    log.info("Colomb %s démarre (Python %s, %s, port %s, %s)", VERSION, platform.python_version(),
             platform.platform(), port, "avec fenêtre" if sys.stdout is not None else "sans fenêtre")
    code = None
    try:
        code = _lancer(args, port)
    except Exception:
        log.critical("Arrêt sur une erreur imprévue", exc_info=True)
        raise
    finally:
        log.info("Fin du lanceur (code %s)", code)
        journal.fermer()
    return code


def _lancer(args, port: int) -> int:
    etat = qui_repond(port)
    if etat == COLOMB:
        dire(message_deja_ouvert(port, not args.sans_navigateur))
        if not args.sans_navigateur:
            webbrowser.open(adresse(port))
        try:
            time.sleep(DELAI_DEJA_OUVERT)
        except KeyboardInterrupt:        # Ctrl+C : fermer tout de suite, sans trace
            pass
        return 0
    if etat == AUTRE:
        dire(message_port_pris(port), logging.ERROR)
        return CODE_PORT_PRIS

    import sqlite3
    import restauration
    import version_base
    try:
        fichier = preparer_base()
    except DossierInaccessible as erreur:
        log.error("Dossier de données inaccessible", exc_info=True)
        dire(f"Impossible d'ouvrir Colomb.\n{erreur}", logging.ERROR)
        return CODE_DOSSIER
    except restauration.RecuperationImpossible as erreur:
        log.error("Restauration interrompue non réparée", exc_info=True)
        dire("Impossible d'ouvrir Colomb.\n"
             "Une restauration de sauvegarde a été interrompue, et Colomb n'a pas pu remettre "
             f"les données d'avant :\n    {erreur}\n"
             "Rien d'autre n'a été modifié. Vérifiez qu'aucun autre programme n'utilise le dossier "
             "de Colomb, puis relancez Colomb.", logging.ERROR)
        return CODE_BASE
    except (version_base.BasePlusRecente, version_base.BaseIllisible,
            version_base.MigrationImpossible) as erreur:
        log.error("Base refusée (%s)", type(erreur).__name__, exc_info=True)
        dire(f"Impossible d'ouvrir Colomb.\n{erreur}", logging.ERROR)
        return CODE_BASE
    except (sqlite3.Error, OSError) as erreur:   # imprévu : message court, sans trace
        log.error("Base non préparée", exc_info=True)
        dire(f"Impossible d'ouvrir Colomb : la base de données n'a pas pu être préparée.\n"
             f"(détail : {type(erreur).__name__} : {erreur})", logging.ERROR)
        return CODE_BASE
    dire(f"Colomb démarre… (données : {fichier.parent})")

    import uvicorn
    from main import app

    # log_config=None : les messages du serveur vont dans le journal (journal.py).
    serveur = uvicorn.Server(uvicorn.Config(app, host=HOTE, port=port, log_level="warning",
                                            access_log=False, log_config=None))
    # « Quitter Colomb » (POST /api/bureau/quitter, voir main.py) : même arrêt
    # propre qu'un Ctrl+C.
    app.state.arreter_colomb = lambda: setattr(serveur, "should_exit", True)
    pret, termine = threading.Event(), threading.Event()
    if sys.platform == "win32":
        surveiller_fermeture_windows(serveur, termine)
    threading.Thread(target=ouvrir_quand_pret, daemon=True,
                     args=(serveur, port, not args.sans_navigateur, pret)).start()
    try:
        serveur.run()
    except KeyboardInterrupt:            # signal reçu pendant l'arrêt (hors Windows)
        pass
    except SystemExit:                   # le port a été pris entre-temps
        if qui_repond(port) != LIBRE:
            dire(message_port_pris(port), logging.ERROR)
            return CODE_PORT_PRIS
        raise
    finally:
        termine.set()

    if not serveur.started:
        dire("Colomb n'a pas pu démarrer (voir le message ci-dessus).", logging.ERROR)
        return CODE_DEMARRAGE
    dire("Colomb est fermé.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
