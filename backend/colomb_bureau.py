"""colomb_bureau.py — Lance Colomb en mode bureau et ouvre le navigateur.

Mode bureau : base SQLite et photos dans le dossier de données de
l'utilisateur (%LOCALAPPDATA%\\Colomb), sans Docker ni PostgreSQL. Pages et
API sont servies à une seule adresse, http://127.0.0.1:8770/, accessible
depuis cet ordinateur seulement.

Lancement :
- Colomb.bat (à la racine du dépôt), ou
  python backend/colomb_bureau.py [--port 8770] [--sans-navigateur] :
  une fenêtre affiche les messages ;
- pythonw.exe colomb_bureau.py (Colomb installé) : aucune fenêtre noire. Les
  erreurs s'affichent dans une boîte de dialogue Windows, dans la langue de
  Colomb (ou de Windows), avec le chemin du journal (messages_bureau.py).

Sans fenêtre, une icône près de l'horloge (zone_notification.py) : clic pour
ouvrir Colomb, clic droit pour « Ouvrir Colomb », « Dossier des journaux » et
« Quitter Colomb ».

Fermeture : « Quitter Colomb » dans le menu des pages (ou de l'icône), ou
fermer la fenêtre de Colomb, ou Ctrl+C dans cette fenêtre. Fermeture de la
session Windows ou arrêt de l'ordinateur : même arrêt. Colomb s'arrête proprement (connexions
fermées, journal SQLite reporté dans colomb.db). Fermer l'onglet du
navigateur ne ferme pas Colomb.

Un seul Colomb par dossier de données (verrou Windows nommé d'après le
dossier) : un deuxième lancement, même pendant le démarrage du premier, ouvre
simplement le navigateur sur le premier. Avec une fenêtre, le message reste
affiché 5 secondes (dont : « Quitter Colomb » arrête Colomb) avant qu'elle ne
se ferme ; sans fenêtre, rien n'est affiché.

Une fois prêt, Colomb écrit colomb-en-cours.json dans le dossier de données
(numéro de processus, port, version, programme), effacé à l'arrêt : c'est par
là que l'installateur trouve et arrête un Colomb ouvert avant une mise à
jour, et qu'un deuxième lancement trouve le port du premier.

Avant de démarrer, le lanceur vérifie le port :
- libre : démarre Colomb, puis ouvre le navigateur une fois que Colomb répond ;
- occupé par Colomb : ouvre simplement le navigateur (voir ci-dessus) ;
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
import hashlib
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
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

# Avant tout import de l'application : le mode est lu à l'import de reglages.
os.environ["COLOMB_MODE"] = "bureau"

# Sortie redirigée vers un fichier (encodage Windows par défaut) : les messages
# accentués ou avec emoji (seeds) ne doivent jamais faire échouer Colomb.
for _flux in (sys.stdout, sys.stderr):
    if _flux is not None and hasattr(_flux, "reconfigure"):
        _flux.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import journal            # noqa: E402
import messages_bureau    # noqa: E402

HOTE = "127.0.0.1"
PORT_PAR_DEFAUT = 8770

LIBRE, COLOMB, AUTRE = "libre", "colomb", "autre"

CODE_PORT_PRIS = 2
CODE_BASE = 3
CODE_DEMARRAGE = 4
CODE_DOSSIER = 5

DELAI_DEJA_OUVERT = 5        # secondes pendant lesquelles le message reste lisible
ATTENTE_AUTRE_COLOMB = 120   # un autre Colomb démarre (migration d'une grosse base…)
FICHIER_EN_COURS = "colomb-en-cours.json"

# pythonw.exe (Colomb installé) : pas de fenêtre, donc pas de sortie standard.
AVEC_FENETRE = sys.stdout is not None

log = logging.getLogger(journal.LANCEUR)
_LANGUE = {"code": "fr"}

# Gestionnaire de fermeture de la fenêtre et verrou d'instance : gardés en vie
# jusqu'à la fin du processus. Libéré plus tôt, un Ctrl+C reçu pendant l'arrêt
# appellerait une fonction qui n'existe plus.
_GESTIONNAIRES = []
_VERROU = []


def t(cle: str, **params) -> str:
    return messages_bureau.texte(_LANGUE["code"], cle, **params)


def dire(message: str, niveau: int = logging.INFO, boite: bool = False, noter: bool = True) -> None:
    """Note le message dans le journal (sauf noter=False : message qui
    recopie celui d'une erreur, donc peut-être des données saisies ; la trace
    est alors notée à part, sans message), puis :
    - avec une fenêtre (Colomb.bat) : l'y affiche ;
    - sans fenêtre : boîte de dialogue pour une erreur (ou si boite=True),
      avec le chemin du journal ; rien sinon."""
    if noter:
        log.log(niveau, message)
    if AVEC_FENETRE:
        print(message, flush=True)
        return
    if niveau >= logging.ERROR or boite:
        fichier = journal.fichier()
        if fichier is not None and niveau >= logging.ERROR:
            message = f"{message}\n\n{t('journal', fichier=fichier)}"
        messages_bureau.boite(message, erreur=niveau >= logging.ERROR)


class DossierInaccessible(RuntimeError):
    """cle et params : message de messages_bureau.py (dans la langue de Colomb)."""

    def __init__(self, cle: str, **params):
        super().__init__(messages_bureau.texte("fr", cle, **params))
        self.cle, self.params = cle, params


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
        raise DossierInaccessible("dossier_inaccessible", dossier=dossier, detail=exc) from exc
    if fichier.is_file():
        try:
            with open(fichier, "r+b"):
                pass
        except OSError as exc:
            raise DossierInaccessible("base_non_modifiable", fichier=fichier, detail=exc) from exc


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
    return t("deja_ouvert", adresse=adresse(port), delai=DELAI_DEJA_OUVERT,
             navigateur=t("deja_ouvert_navigateur") if navigateur else "")


def message_port_pris(port: int) -> str:
    cle = "port_pris" if AVEC_FENETRE else "port_pris_installe"
    return t(cle, port=port, adresse=adresse(port), port_suivant=port + 1)


# ── Un seul Colomb par dossier de données ────────────────────────────────────

def seul_colomb(dossier: Path) -> bool:
    """Prend le verrou de ce dossier de données (Windows : mutex nommé, libéré
    par Windows à la fin du processus, même brutale). False s'il est déjà pris
    par un autre Colomb."""
    if sys.platform != "win32":
        return True
    import ctypes
    from ctypes import wintypes
    noyau = ctypes.WinDLL("kernel32", use_last_error=True)
    noyau.CreateMutexW.restype = wintypes.HANDLE
    noyau.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    empreinte = hashlib.sha256(str(Path(dossier).resolve()).lower().encode("utf-8")).hexdigest()[:16]
    poignee = noyau.CreateMutexW(None, False, f"Local\\Colomb-{empreinte}")
    deja_pris = ctypes.get_last_error() == 183      # ERROR_ALREADY_EXISTS
    if poignee:
        _VERROU.append(poignee)
    return not deja_pris


def lire_en_cours(dossier: Path) -> Optional[dict]:
    try:
        donnees = json.loads((dossier / FICHIER_EN_COURS).read_text(encoding="utf-8"))
        return donnees if isinstance(donnees, dict) else None
    except (OSError, ValueError):
        return None


def ecrire_en_cours(dossier: Path, port: int) -> None:
    from version_colomb import VERSION
    contenu = {"pid": os.getpid(), "port": port, "version": VERSION, "programme": sys.executable,
               "demarre": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    provisoire = dossier / f"{FICHIER_EN_COURS}.{os.getpid()}.tmp"
    try:
        provisoire.write_text(json.dumps(contenu, indent=2), encoding="utf-8")
        os.replace(provisoire, dossier / FICHIER_EN_COURS)
    except OSError:
        log.warning("Impossible d'écrire %s", FICHIER_EN_COURS, exc_info=True)


def effacer_en_cours(dossier: Path) -> None:
    """Seulement le nôtre : jamais celui d'un autre Colomb."""
    if (lire_en_cours(dossier) or {}).get("pid") == os.getpid():
        try:
            (dossier / FICHIER_EN_COURS).unlink()
        except OSError:
            pass


def attendre_autre_colomb(dossier: Path, port: int) -> Optional[int]:
    """Un autre Colomb a le verrou : attend qu'il réponde (il démarre peut-être
    encore) et renvoie son port, ou None."""
    limite = time.monotonic() + ATTENTE_AUTRE_COLOMB
    while time.monotonic() < limite:
        en_cours = lire_en_cours(dossier) or {}
        candidats = [p for p in (en_cours.get("port"), port) if isinstance(p, int)]
        for candidat in dict.fromkeys(candidats):
            if qui_repond(candidat, delai=1.0) == COLOMB:
                return candidat
        time.sleep(0.5)
    return None


def deja_ouvert(port: int, ouvrir_navigateur: bool) -> int:
    if AVEC_FENETRE:
        dire(message_deja_ouvert(port, ouvrir_navigateur))
    else:
        log.info("Colomb est déjà ouvert : %s", adresse(port))
    if ouvrir_navigateur:
        webbrowser.open(adresse(port))
    if AVEC_FENETRE:
        try:
            time.sleep(DELAI_DEJA_OUVERT)
        except KeyboardInterrupt:        # Ctrl+C : fermer tout de suite, sans trace
            pass
    return 0


# ── Démarrage ────────────────────────────────────────────────────────────────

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
        if AVEC_FENETRE:
            premiere, *suite = t("recuperation_faite").split("\n")
            dire("\n    ".join([f"⚠️  {premiere}", *suite, t("copie_conservee", copie=rapport.copie)]),
                 logging.WARNING)
        else:
            # Boîte d'information sans bloquer le démarrage.
            log.warning("Restauration interrompue : données d'avant remises (copie %s)", rapport.copie.name)
            threading.Thread(target=messages_bureau.boite, args=(t("recuperation_faite"), False),
                             daemon=True).start()
    etat = version_base.preparer(fichier)
    if etat.version_avant is None:
        log.info("Base créée (version %s)", etat.version_apres)
    elif etat.version_avant != etat.version_apres:
        log.info("Base mise à jour : version %s vers %s (copie d'avant : %s)", etat.version_avant,
                 etat.version_apres, etat.copie.name if etat.copie else "aucune")
    else:
        log.info("Base en version %s", etat.version_apres)
    return fichier


def ouvrir_quand_pret(serveur, port: int, ouvrir_navigateur: bool, pret: threading.Event, dossier: Path):
    """Attend que le serveur ait démarré et que Colomb réponde, puis note
    colomb-en-cours.json et ouvre le navigateur."""
    limite = time.monotonic() + 60
    while not serveur.started and time.monotonic() < limite and not serveur.should_exit:
        time.sleep(0.1)
    if not serveur.started:
        return
    if qui_repond(port) != COLOMB:
        dire(t("ne_repond_pas", adresse=adresse(port)), logging.ERROR)
        return
    ecrire_en_cours(dossier, port)
    pret.set()
    log.info("Colomb est prêt : %s", adresse(port))
    if AVEC_FENETRE:
        print(t("pret", adresse=adresse(port)), flush=True)
    if ouvrir_navigateur:
        webbrowser.open(adresse(port))


def surveiller_fermeture_windows(serveur, termine: threading.Event):
    """Fenêtre fermée, Ctrl+C, Ctrl+Pause, fin de session ou arrêt de Windows :
    arrêt propre du serveur.

    Windows coupe le processus quelques secondes après la fermeture de la
    fenêtre ou la fin de session : on attend jusqu'à 4,5 s que Colomb ait fini
    de s'arrêter. (Sans fenêtre, c'est zone_notification.py qui s'en charge.)"""
    import ctypes
    from ctypes import wintypes

    CTRL_C, CTRL_BREAK, CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN = 0, 1, 2, 5, 6

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.DWORD)
    def gestionnaire(evenement):
        if evenement not in (CTRL_C, CTRL_BREAK, CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN):
            return False
        log.info("Arrêt demandé par Windows (événement %s)", evenement)
        if serveur.should_exit:          # deuxième demande : arrêt immédiat
            serveur.force_exit = True
        serveur.should_exit = True
        if evenement in (CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN):
            termine.wait(4.5)
        return True

    ctypes.windll.kernel32.SetConsoleCtrlHandler(gestionnaire, True)
    _GESTIONNAIRES.append(gestionnaire)


def net_a_l_ecran() -> None:
    """Sans fenêtre : boîtes de dialogue et icône nettes sur un écran agrandi
    (125 %, 150 %…) au lieu d'être étirées par Windows."""
    if sys.platform != "win32" or AVEC_FENETRE:
        return
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)      # PROCESS_PER_MONITOR_DPI_AWARE
    except (AttributeError, OSError):
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except (AttributeError, OSError):
            pass


def icone_zone_notification(serveur, port: int, termine: threading.Event):
    """Sans fenêtre : icône près de l'horloge, et arrêt propre à la fin de la
    session Windows. None avec une fenêtre (Colomb.bat) ou hors Windows."""
    if sys.platform != "win32" or AVEC_FENETRE:
        return None
    import reglages
    import zone_notification

    def quitter():
        log.info("« Quitter Colomb » (icône)")
        serveur.should_exit = True

    def fin_de_session():
        serveur.should_exit = True
        termine.wait(4.5)            # Windows peut couper le processus dès le retour

    def ouvrir_journaux():
        if journal.dossier() is not None:
            os.startfile(journal.dossier())

    frontend = reglages.dossier_frontend(reglages.settings)
    icone = zone_notification.IconeColomb(
        textes={cle: t(f"icone_{cle}") for cle in ("infobulle", "ouvrir", "journaux", "quitter")},
        icone=frontend / "images" / "colomb.ico" if frontend else None,
        ouvrir=lambda: webbrowser.open(adresse(port)), ouvrir_journaux=ouvrir_journaux,
        quitter=quitter, fin_de_session=fin_de_session)
    icone.demarrer()
    return icone


def main(argv=None) -> int:
    options = argparse.ArgumentParser(description="Lance Colomb en mode bureau.")
    options.add_argument("--port", type=int, default=int(os.environ.get("COLOMB_PORT", PORT_PAR_DEFAUT)))
    options.add_argument("--sans-navigateur", action="store_true",
                         help="ne pas ouvrir le navigateur (tests, démarrage automatique)")
    args = options.parse_args(argv)
    port = args.port
    net_a_l_ecran()

    import reglages
    from version_colomb import VERSION
    dossier = reglages.dossier_donnees(reglages.settings)
    journal.configurer(dossier, console=AVEC_FENETRE)
    _LANGUE["code"] = messages_bureau.langue(reglages.dossier_config(reglages.settings) / "config.json")
    log.info("Colomb %s démarre (Python %s, %s, port %s, %s, langue %s)", VERSION,
             platform.python_version(), platform.platform(), port,
             "avec fenêtre" if AVEC_FENETRE else "sans fenêtre", _LANGUE["code"])
    code = None
    try:
        code = _lancer(args, port, dossier)
    except Exception:
        log.critical("Arrêt sur une erreur imprévue", exc_info=True)
        if not AVEC_FENETRE:
            dire(t("non_demarre_installe"), logging.ERROR)
        raise
    finally:
        log.info("Fin du lanceur (code %s)", code)
        journal.fermer()
    return code


def _lancer(args, port: int, dossier: Path) -> int:
    navigateur = not args.sans_navigateur
    if not seul_colomb(dossier):
        port_existant = attendre_autre_colomb(dossier, port)
        if port_existant is None:
            dire(t("autre_colomb_muet"), logging.ERROR)
            return CODE_DEMARRAGE
        return deja_ouvert(port_existant, navigateur)

    etat = qui_repond(port)
    if etat == COLOMB:
        return deja_ouvert(port, navigateur)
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
        dire(f"{t('impossible')}\n{t(erreur.cle, **erreur.params)}", logging.ERROR)
        return CODE_DOSSIER
    except restauration.RecuperationImpossible as erreur:
        log.error("Restauration interrompue non réparée", exc_info=True)
        dire(f"{t('impossible')}\n{t('recuperation_impossible', detail=erreur)}", logging.ERROR, noter=False)
        return CODE_BASE
    except (version_base.BasePlusRecente, version_base.BaseIllisible,
            version_base.MigrationImpossible) as erreur:
        log.error("Base refusée (%s)", type(erreur).__name__, exc_info=True)
        # Base plus récente : numéros de version et chemin seulement. Les
        # autres recopient le texte d'une erreur de la base (trace notée à part).
        dire(f"{t('impossible')}\n{messages_bureau.erreur_de_base(_LANGUE['code'], erreur)}", logging.ERROR,
             noter=isinstance(erreur, version_base.BasePlusRecente))
        return CODE_BASE
    except (sqlite3.Error, OSError) as erreur:   # imprévu : message court, sans trace
        log.error("Base non préparée", exc_info=True)
        dire(t("base_imprevue", detail=f"{type(erreur).__name__} : {erreur}"), logging.ERROR, noter=False)
        return CODE_BASE
    dire(t("demarre", dossier=fichier.parent))

    import uvicorn
    from main import app

    # log_config=None : les messages du serveur vont dans le journal (journal.py).
    serveur = uvicorn.Server(uvicorn.Config(app, host=HOTE, port=port, log_level="warning",
                                            access_log=False, log_config=None))
    # « Quitter Colomb » (POST /api/bureau/quitter, voir main.py) : même arrêt
    # propre qu'un Ctrl+C.
    app.state.arreter_colomb = lambda: setattr(serveur, "should_exit", True)
    pret, termine = threading.Event(), threading.Event()
    if sys.platform == "win32" and AVEC_FENETRE:
        surveiller_fermeture_windows(serveur, termine)
    icone = icone_zone_notification(serveur, port, termine)
    threading.Thread(target=ouvrir_quand_pret, daemon=True,
                     args=(serveur, port, navigateur, pret, dossier)).start()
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
        effacer_en_cours(dossier)
        termine.set()                    # avant l'icône : sa fin de session attend ce signal
        if icone is not None:
            icone.arreter()

    if not serveur.started:
        dire(t("non_demarre") if AVEC_FENETRE else t("non_demarre_installe"), logging.ERROR)
        return CODE_DEMARRAGE
    dire(t("ferme"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
