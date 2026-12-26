"""essayer_installateur.py — Essaie l'installateur de Colomb sur ce PC, sans
jamais toucher aux données de l'utilisateur.

    .venv\\Scripts\\python installateur\\essayer_installateur.py [dist\\Colomb-Setup-<version>.exe]

Scénario, dans .outils\\essais installateur\\ (chemins avec espaces, accents et
apostrophe : « Programmes d'essai été », « Données d'essai à part ») :
1. installation silencieuse en néerlandais : fichiers, entrée « Applications
   installées » (par utilisateur), raccourcis menu Démarrer et bureau ;
2. lancement du Colomb installé, assistant de premier lancement, un pigeon ;
   Colomb qui ne répond pas à « Quitter » : arrêt forcé s'il vient du
   programme, un Python d'ailleurs laissé tel quel ;
3. installation refusée quand une version plus récente est installée ;
4. mise à jour par-dessus, Colomb ouvert : arrêté par « Quitter », fichier
   périmé retiré, relancé, données intactes ; un autre Colomb du programme,
   ouvert sur un autre dossier de données (que colomb-en-cours.json ne
   désigne donc pas), arrêté par la fenêtre de son icône ;
4b. mise à jour, un seul Colomb ouvert, que colomb-en-cours.json ne désigne
   plus (fichier effacé) : arrêté par la fenêtre de son icône, puis relancé ;
5. désinstallation, Colomb ouvert, et cet autre Colomb aussi : tous deux
   arrêtés, dossier du programme supprimé en entier (aucun fichier bloqué),
   raccourcis et entrée retirés, données conservées ; le désinstalleur tient
   son propre journal ;
6. dossier par défaut de l'installateur (%LOCALAPPDATA%\\Programs\\Colomb) :
   a. désinstallation avec un seul Colomb ouvert, sur un autre dossier de
      données que celui du désinstalleur (arrêté par son icône), et un fichier
      bloqué comme par un antivirus : désinstallation incomplète notée ;
   b. restes de Colomb et un fichier inconnu : réinstallation refusée, rien
      touché ;
   c. restes de Colomb seulement : réinstallation acceptée, Colomb fonctionne ;
   d. désinstallation sans /LOG : son propre journal est tenu ;
   e. dossier par défaut qui est une jonction : refusé, sa cible intacte ;
7. dossier choisi ailleurs, avec des restes de Colomb : refusé (règle
   inchangée).

Protection des vraies données (%LOCALAPPDATA%\\Colomb) :
- installateur, désinstalleur et Colomb reçoivent COLOMB_DATA_DIR (dossier
  d'essai) et un autre port : l'installateur ne cherche le Colomb ouvert que
  dans ce dossier, et ne peut donc pas fermer le vôtre ; il n'arrête, en plus,
  que les Colomb lancés depuis le dossier du programme d'essai ;
- Colomb n'est jamais lancé par ses raccourcis (sans COLOMB_DATA_DIR, ils
  ouvriraient les vraies données) ;
- pendant l'essai, le verrou « un seul Colomb » des vraies données est tenu :
  un Colomb qui démarrerait dessus par erreur s'arrêterait avant d'ouvrir la
  base ;
- chaque fichier du vrai dossier est relevé (taille, date, SHA-256) avant et
  comparé après, sans rien y écrire : la moindre différence fait échouer
  l'essai ;
- refus de démarrer si votre Colomb est ouvert, si Colomb est déjà installé
  (entrée ou raccourcis), si le dossier par défaut de l'installateur existe
  (étape 6 : essai sur une machine neuve, chez GitHub), ou si le dossier
  d'essai est dans le vrai dossier.
"""
import argparse
import ctypes
import hashlib
import json
import os
import shutil
import socket
import sqlite3
import subprocess
import sys
import time
import urllib.request
import uuid
import winreg
from contextlib import closing
from ctypes import wintypes
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
ESSAIS = DEPOT / ".outils" / "essais installateur"
PROGRAMME = ESSAIS / "Programmes d'essai été" / "Colomb"
DONNEES = ESSAIS / "Données d'essai à part"
AUTRES_DONNEES = ESSAIS / "Autres données d'essai"
JOURNAUX = ESSAIS / "journaux"
CIBLE_JONCTION = ESSAIS / "Cible de la jonction"
# Racine du dossier installé : ce que l'installateur reconnaît comme restes de
# Colomb (ElementDeColomb de colomb.iss).
ELEMENTS_INSTALLES = ["LICENCES", "LICENSE", "backend", "frontend", "langue-installation.txt", "python",
                      "unins000.dat", "unins000.exe"]
# Journal que le désinstalleur tient lui-même (colomb.iss, Noter).
JOURNAL_DESINSTALLATION = Path(os.environ.get("TEMP", "")) / "Colomb - journal de désinstallation.txt"
APP_ID = "{0E927C2B-21F7-4275-BB24-0A2E12B7C5D0}"
CLE = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{APP_ID}_is1"
RETIRES = ("seed.py", "seed_sport.py", "seed_nutrition.py", "seed_nutrition_v2.py", "verify_seed.py",
           "check_structure.py", "migrate_ingredient_nutrition.py", "migrate_plan_days_to_text.py")

noyau = ctypes.WinDLL("kernel32", use_last_error=True)
noyau.OpenProcess.restype = wintypes.HANDLE
noyau.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
noyau.CreateMutexW.restype = wintypes.HANDLE
noyau.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)


class Echec(Exception):
    pass


def verifier(condition, message):
    if not condition:
        raise Echec(message)
    print(f"  ✓ {message}", flush=True)


# ── Windows ──────────────────────────────────────────────────────────────────

def dossier_connu(guid: str, drapeaux: int = 0) -> Path:
    class GUID(ctypes.Structure):
        _fields_ = [("a", wintypes.DWORD), ("b", wintypes.WORD), ("c", wintypes.WORD), ("d", ctypes.c_ubyte * 8)]
    u = uuid.UUID(guid)
    g = GUID(u.fields[0], u.fields[1], u.fields[2], (ctypes.c_ubyte * 8)(*u.bytes[8:]))
    chemin = ctypes.c_wchar_p()
    if ctypes.windll.shell32.SHGetKnownFolderPath(ctypes.byref(g), drapeaux, None, ctypes.byref(chemin)) != 0:
        raise OSError(f"dossier Windows introuvable : {guid}")
    try:
        return Path(chemin.value)
    finally:
        ctypes.windll.ole32.CoTaskMemFree(chemin)


BUREAU = dossier_connu("B4BFCC3A-DB2C-424C-B029-7FE99A87C641")
PROGRAMMES_MENU = dossier_connu("A77F5D77-2E2B-44C3-A6A2-ABA601054A51")
RACCOURCIS = (PROGRAMMES_MENU / "Colomb.lnk", BUREAU / "Colomb.lnk")
# Dossier par défaut de l'installateur ({autopf}\Colomb, installation par
# utilisateur) : %LOCALAPPDATA%\Programs\Colomb (KF_FLAG_DONT_VERIFY : il
# peut ne pas exister).
DEFAUT = dossier_connu("5CD7AEE2-2219-4A67-B85D-6C9CE15660CB", 0x4000) / "Colomb"


def processus_vivant(pid) -> bool:
    if not isinstance(pid, int) or pid <= 0:
        return False
    poignee = noyau.OpenProcess(0x1000, False, pid)           # PROCESS_QUERY_LIMITED_INFORMATION
    if not poignee:
        return False
    try:
        code = wintypes.DWORD()
        return bool(noyau.GetExitCodeProcess(poignee, ctypes.byref(code))) and code.value == 259
    finally:
        noyau.CloseHandle(poignee)


def programme_du_processus(pid) -> str:
    poignee = noyau.OpenProcess(0x1000, False, pid)
    if not poignee:
        return ""
    try:
        tampon = ctypes.create_unicode_buffer(32768)
        taille = wintypes.DWORD(len(tampon))
        noyau.QueryFullProcessImageNameW(poignee, 0, tampon, ctypes.byref(taille))
        return tampon.value
    finally:
        noyau.CloseHandle(poignee)


def entree_installee(racine=winreg.HKEY_CURRENT_USER, vue=0):
    try:
        with winreg.OpenKey(racine, CLE, 0, winreg.KEY_READ | vue) as cle:
            return {nom: winreg.QueryValueEx(cle, nom)[0]
                    for nom in ("DisplayName", "DisplayVersion", "Publisher", "InstallLocation")}
    except OSError:
        return None


def ecrire_version_installee(version: str) -> None:
    """Seulement l'entrée de l'installation d'essai (vérifiée avant)."""
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, CLE, 0, winreg.KEY_SET_VALUE) as cle:
        winreg.SetValueEx(cle, "DisplayVersion", 0, winreg.REG_SZ, version)


def lire_raccourci(chemin: Path) -> dict:
    script = ("$r = (New-Object -ComObject WScript.Shell).CreateShortcut($env:RACCOURCI); "
              "[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "@{cible=$r.TargetPath; arguments=$r.Arguments; dossier=$r.WorkingDirectory; "
              "icone=$r.IconLocation} | ConvertTo-Json")
    sortie = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                            env={**os.environ, "RACCOURCI": str(chemin)}, capture_output=True,
                            encoding="utf-8", timeout=60, check=True).stdout
    return json.loads(sortie)


# ── Vraies données : jamais touchées ─────────────────────────────────────────

def vrai_dossier() -> Path:
    """Comme Colomb (reglages.py) : %LOCALAPPDATA%\\Colomb."""
    return Path(os.environ["LOCALAPPDATA"]) / "Colomb"


def instantane(dossier: Path):
    if not dossier.exists():
        return None
    releve = {}
    for racine, dossiers, fichiers in os.walk(dossier):
        for nom in dossiers:
            releve[str(Path(racine, nom).relative_to(dossier))] = "dossier"
        for nom in fichiers:
            chemin = Path(racine, nom)
            infos = chemin.stat()
            with open(chemin, "rb") as f:
                releve[str(chemin.relative_to(dossier))] = (infos.st_size, infos.st_mtime_ns,
                                                            hashlib.file_digest(f, "sha256").hexdigest())
    return releve


def tenir_verrou_des_vraies_donnees(reel: Path):
    """Même nom que le verrou de Colomb (colomb_bureau.seul_colomb)."""
    empreinte = hashlib.sha256(str(reel.resolve()).lower().encode("utf-8")).hexdigest()[:16]
    poignee = noyau.CreateMutexW(None, False, f"Local\\Colomb-{empreinte}")
    if not poignee or ctypes.get_last_error() == 183:
        raise Echec("Le verrou de vos données est déjà pris : un Colomb est ouvert sur elles. Fermez-le.")
    return poignee


def a_l_interieur(enfant: Path, parent: Path) -> bool:
    enfant, parent = enfant.resolve(), parent.resolve()
    return enfant == parent or parent in enfant.parents


def preconditions(reel: Path) -> None:
    print("Vérifications avant l'essai", flush=True)
    en_cours = {}
    try:
        en_cours = json.loads((reel / "colomb-en-cours.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    verifier(not processus_vivant(en_cours.get("pid")), "votre Colomb n'est pas ouvert")
    for racine, vue, nom in ((winreg.HKEY_CURRENT_USER, 0, "utilisateur"),
                             (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY, "machine 64 bits"),
                             (winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY, "machine 32 bits")):
        verifier(entree_installee(racine, vue) is None, f"Colomb n'est pas déjà installé ({nom})")
    for raccourci in RACCOURCIS:
        verifier(not raccourci.exists(), f"pas de raccourci existant : {raccourci}")
    verifier(not os.path.lexists(DEFAUT), f"le dossier par défaut de l'installateur n'existe pas : {DEFAUT}")
    verifier(JOURNAL_DESINSTALLATION.parent.is_dir(), "dossier temporaire de Windows (TEMP)")
    for dossier in (ESSAIS, PROGRAMME, DONNEES, AUTRES_DONNEES):
        verifier(not a_l_interieur(dossier, reel) and not a_l_interieur(reel, dossier),
                 f"dossier d'essai hors de vos données : {dossier}")


# ── Colomb d'essai ───────────────────────────────────────────────────────────

def port_libre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def environnement(port: int, reel: Path) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COLOMB_", "PYTHON"))}
    env.update(COLOMB_DATA_DIR=str(DONNEES), COLOMB_PORT=str(port), COLOMB_SANS_DIALOGUE="1")
    assert not a_l_interieur(Path(env["COLOMB_DATA_DIR"]), reel)
    return env


def lire_en_cours(dossier=DONNEES):
    try:
        return json.loads((dossier / "colomb-en-cours.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def attendre_colomb(sauf_pid=None, delai=120, dossier=DONNEES):
    """Colomb d'essai prêt (colomb-en-cours.json du dossier d'essai, processus
    vivant) ; renvoie son contenu."""
    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        en_cours = lire_en_cours(dossier)
        if en_cours and en_cours.get("pid") != sauf_pid and processus_vivant(en_cours.get("pid")):
            return en_cours
        time.sleep(0.25)
    raise Echec("Le Colomb d'essai n'a pas démarré")


def attendre_fin(pid, delai=60) -> bool:
    limite = time.monotonic() + delai
    while processus_vivant(pid):
        if time.monotonic() > limite:
            return False
        time.sleep(0.25)
    return True


def api(port: int, methode: str, chemin: str, corps=None):
    adresse = f"http://127.0.0.1:{port}"
    requete = urllib.request.Request(adresse + chemin, method=methode,
                                     data=None if corps is None else json.dumps(corps).encode("utf-8"),
                                     headers={"Origin": adresse, "Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=120) as reponse:
        return reponse.status, json.loads(reponse.read() or b"null")


def ecrire_en_cours(pid: int, port: int) -> None:
    """Simule un Colomb ouvert (dans le dossier d'essai seulement)."""
    assert DONNEES.parent == ESSAIS
    DONNEES.mkdir(exist_ok=True)
    (DONNEES / "colomb-en-cours.json").write_text(json.dumps({"pid": pid, "port": port, "version": "essai"}),
                                                  encoding="utf-8")


def suivre_colomb(pid: int, donnees: Path) -> dict:
    """Colomb ouvert sur donnees : son pid et la taille actuelle de son journal."""
    return {"pid": pid, "donnees": donnees, "journal": (donnees / "journaux" / "colomb.log").stat().st_size}


def lancer_autre_colomb(env: dict, programme: Path = PROGRAMME) -> dict:
    """Colomb du programme ouvert sur un autre dossier de données (et un autre
    port), comme lancé par un raccourci avec d'autres réglages : il bloque les
    fichiers du programme, mais colomb-en-cours.json du dossier d'essai ne le
    désigne pas."""
    assert AUTRES_DONNEES.parent == ESSAIS
    autre_env = {**env, "COLOMB_DATA_DIR": str(AUTRES_DONNEES), "COLOMB_PORT": str(port_libre())}
    subprocess.Popen([str(programme / "python" / "pythonw.exe"), str(programme / "backend" / "colomb_bureau.py"),
                      "--sans-navigateur"], cwd=programme, env=autre_env)
    return suivre_colomb(attendre_colomb(dossier=AUTRES_DONNEES)["pid"], AUTRES_DONNEES)


def verifier_arrete_par_icone(colomb: dict, journal: str, qui: str) -> None:
    """Colomb que colomb-en-cours.json du dossier de données de l'installateur
    ne désigne pas : trouvé parmi les processus du programme, arrêté par la
    commande « Quitter Colomb » de la fenêtre de son icône (son propre journal
    le note), sans arrêt forcé."""
    pid = colomb["pid"]
    verifier(attendre_fin(pid, 5), f"{qui} est arrêté")
    suite = (colomb["donnees"] / "journaux" / "colomb.log").read_bytes()[colomb["journal"]:].decode("utf-8", "replace")
    verifier(f"Colomb lancé depuis le dossier du programme : processus {pid}" in journal
             and any("Quitter Colomb" in ligne and f"(processus {pid})" in ligne for ligne in journal.splitlines())
             and "« Quitter Colomb » (icône)" in suite and "Fin du lanceur (code 0)" in suite
             and "forcé" not in journal,
             "par « Quitter Colomb » (fenêtre de son icône), sans arrêt forcé")


def racine(dossier: Path) -> list:
    return sorted(element.name for element in dossier.iterdir())


def releve(dossier: Path) -> dict:
    """Chemin relatif → SHA-256 de chaque fichier du dossier."""
    return {str(f.relative_to(dossier)): hashlib.sha256(f.read_bytes()).hexdigest()
            for f in sorted(dossier.rglob("*")) if f.is_file()}


def lire_suite(fichier: Path, debut: int) -> str:
    """Ce qui a été ajouté au fichier après debut octets."""
    try:
        return fichier.read_bytes()[debut:].decode("utf-8", "replace")
    except OSError:
        return ""


def compter_pigeons() -> int:
    with closing(sqlite3.connect(f"file:{DONNEES / 'colomb.db'}?mode=ro", uri=True)) as base:
        return base.execute("SELECT COUNT(*) FROM pigeons").fetchone()[0]


def lire_journal(nom: str) -> str:
    contenu = (JOURNAUX / nom).read_bytes()
    try:
        return contenu.decode("utf-8-sig")
    except UnicodeDecodeError:
        return contenu.decode("cp1252", errors="replace")


# ── Scénario ─────────────────────────────────────────────────────────────────

def essayer(installateur: Path, version: str, env: dict) -> None:
    def installer(nom_journal, *options):
        return subprocess.run([str(installateur), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                               f"/LOG={JOURNAUX / nom_journal}", *options], env=env, timeout=900).returncode

    def desinstaller(programme: Path, nom_journal=None) -> str:
        """Désinstallation silencieuse, attendue jusqu'à sa dernière ligne (le
        désinstalleur continue depuis une copie dans Temp). Renvoie ce qu'il a
        ajouté à son propre journal."""
        debut = JOURNAL_DESINSTALLATION.stat().st_size if JOURNAL_DESINSTALLATION.exists() else 0
        subprocess.run([str(programme / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART",
                        *([f"/LOG={JOURNAUX / nom_journal}"] if nom_journal else [])], env=env, timeout=300)
        limite = time.monotonic() + 180
        while time.monotonic() < limite:
            propre = lire_suite(JOURNAL_DESINSTALLATION, debut)
            if entree_installee() is None and ("Désinstallation incomplète" in propre
                                               or "Dossier du programme entièrement supprimé" in propre):
                break
            time.sleep(0.5)
        time.sleep(3)                               # fin du désinstalleur, après sa dernière ligne
        return lire_suite(JOURNAL_DESINSTALLATION, debut)
    port = int(env["COLOMB_PORT"])
    pythonw = PROGRAMME / "python" / "pythonw.exe"

    print("1. Installation silencieuse en néerlandais", flush=True)
    verifier(installer("1-installation.log", f"/DIR={PROGRAMME}", "/LANG=nl") == 0, "code de sortie 0")
    for fichier in ("python/pythonw.exe", "python/python.exe", "backend/colomb_bureau.py", "frontend/index.html",
                    "LICENSE", "LICENCES/LISEZMOI.txt", "unins000.exe"):
        verifier((PROGRAMME / fichier).is_file(), f"installé : {fichier}")
    verifier(not any((PROGRAMME / "backend" / f).exists() for f in RETIRES), "scripts ponctuels absents")
    verifier((PROGRAMME / "langue-installation.txt").read_text(encoding="utf-8") == "nl", "langue notée : nl")
    verifier(racine(PROGRAMME) == ELEMENTS_INSTALLES,
             f"à la racine du programme, exactement ce que l'installateur reconnaît comme restes de Colomb : "
             f"{', '.join(ELEMENTS_INSTALLES)}")
    entree = entree_installee()
    verifier(entree is not None and entree["DisplayVersion"] == version and entree["Publisher"] == "Fred Tourneur"
             and entree["DisplayName"] == "Colomb" and Path(entree["InstallLocation"]) == PROGRAMME,
             f"entrée « Applications installées » par utilisateur : Colomb {version}, Fred Tourneur")
    verifier(entree_installee(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_64KEY) is None
             and entree_installee(winreg.HKEY_LOCAL_MACHINE, winreg.KEY_WOW64_32KEY) is None,
             "rien dans la partie « machine » du registre (pas de droits administrateur)")
    for raccourci in RACCOURCIS:
        r = lire_raccourci(raccourci)
        verifier(Path(r["cible"]) == pythonw and r["arguments"] == f'"{PROGRAMME / "backend" / "colomb_bureau.py"}"'
                 and Path(r["dossier"]) == PROGRAMME and r["icone"].startswith(str(PROGRAMME / "frontend")),
                 f"raccourci {raccourci.parent.name}\\Colomb.lnk → pythonw.exe colomb_bureau.py")
    verifier(not DONNEES.exists(), "l'installation n'a rien écrit dans le dossier de données")

    print("1b. Colomb qui ne répond pas à « Quitter »", flush=True)
    attente = ["-c", "import time; time.sleep(600)"]
    autre = subprocess.Popen([sys.executable, *attente])          # un Python d'ailleurs
    try:
        ecrire_en_cours(autre.pid, port_libre())
        verifier(installer("1b-python-d-ailleurs.log") == 0, "installation faite")
        journal = lire_journal("1b-python-d-ailleurs.log")
        verifier(processus_vivant(autre.pid) and "laissé tel quel" in journal and "forcé" not in journal,
                 "un Python d'ailleurs n'est pas arrêté")
        verifier(lire_en_cours()["pid"] == autre.pid and "ouvert : relance" not in journal,
                 "pas de relance (Colomb n'a pas été fermé)")
    finally:
        autre.kill()
        autre.wait()
    bloque = subprocess.Popen([str(pythonw), *attente])            # pythonw.exe du programme, muet
    try:
        ecrire_en_cours(bloque.pid, port_libre())
        verifier(installer("1b-colomb-bloque.log") == 0, "installation faite")
        journal = lire_journal("1b-colomb-bloque.log")
        verifier(attendre_fin(bloque.pid, 5) and "arrêt forcé du processus" in journal,
                 "un pythonw.exe du programme qui ne répond pas est arrêté de force")
    finally:
        bloque.kill()
        bloque.wait()
    relance = attendre_colomb(sauf_pid=bloque.pid)
    verifier(Path(relance["programme"]) == pythonw, "puis Colomb est relancé")
    verifier(api(port, "POST", "/api/bureau/quitter")[0] == 202 and attendre_fin(relance["pid"]),
             "fermé par « Quitter » avant la suite de l'essai")

    print("2. Colomb installé : premier lancement", flush=True)
    colomb = subprocess.Popen([str(pythonw), str(PROGRAMME / "backend" / "colomb_bureau.py"), "--sans-navigateur"],
                              cwd=PROGRAMME, env=env)
    en_cours = attendre_colomb()
    verifier(en_cours["pid"] == colomb.pid and Path(en_cours["programme"]) == pythonw,
             "Colomb tourne avec le pythonw.exe installé, sur le dossier d'essai")
    sante = api(port, "GET", "/health")[1]
    verifier(sante["version"] == version and sante["mode"] == "bureau", f"/health : {version}, mode bureau")
    statut = api(port, "GET", "/api/config/status")[1]
    verifier(statut["first_launch"] and statut["langue_installation"] == "nl",
             "premier lancement, assistant proposé en néerlandais")
    verifier(api(port, "POST", "/api/config/setup", {"lang": "nl", "nom": "Essai installateur"})[0] == 200,
             "assistant terminé")
    verifier(api(port, "POST", "/api/pigeons/", {"matricule": "BE-2026-1234567", "annee_naissance": 2025,
                                                 "sexe": "male"})[0] in (200, 201), "un pigeon créé")

    print("3. Version plus récente déjà installée : installation refusée", flush=True)
    perime = PROGRAMME / "backend" / "module_perime.py"
    perime.write_text("# laissé par une ancienne version\n", encoding="utf-8")
    ecrire_version_installee("99.0.0")
    try:
        verifier(installer("3-version-ancienne.log") != 0, "installation refusée (code de sortie non nul)")
    finally:
        ecrire_version_installee(version)
    verifier(processus_vivant(colomb.pid) and perime.exists(), "Colomb et le programme installé n'ont pas bougé")

    print("4. Mise à jour, Colomb ouvert (et un autre Colomb du programme)", flush=True)
    autre = lancer_autre_colomb(env)
    verifier(installer("4-mise-a-jour.log", "/LANG=fr") == 0, "code de sortie 0")
    verifier(attendre_fin(colomb.pid, 5), "l'ancien Colomb est arrêté")
    journal = lire_journal("4-mise-a-jour.log")
    verifier("Colomb ouvert : processus" in journal and "ponse 202" in journal and "Colomb s'est arr" in journal
             and "forcé" not in journal, "arrêté par « Quitter » (réponse 202), sans arrêt forcé")
    verifier_arrete_par_icone(autre, journal, "l'autre Colomb du programme (autre dossier de données)")
    relance = attendre_colomb(sauf_pid=colomb.pid)
    verifier(Path(relance["programme"]) == pythonw and relance["port"] == port, "Colomb relancé, même port")
    verifier(not perime.exists(), "fichier périmé de l'ancienne version retiré")
    verifier((PROGRAMME / "langue-installation.txt").read_text(encoding="utf-8") == "fr", "langue notée : fr")
    verifier(api(port, "GET", "/health")[1]["version"] == version, "le Colomb relancé répond")
    verifier(len(api(port, "GET", "/api/pigeons/")[1]) == 1, "données intactes (1 pigeon)")
    verifier(all(r.exists() for r in RACCOURCIS), "raccourcis conservés")

    print("4b. Mise à jour, un seul Colomb ouvert, que colomb-en-cours.json ne désigne plus", flush=True)
    seul = suivre_colomb(relance["pid"], DONNEES)
    assert DONNEES.parent == ESSAIS
    (DONNEES / "colomb-en-cours.json").unlink()          # dossier d'essai seulement
    verifier(installer("4b-sans-colomb-en-cours.log") == 0, "code de sortie 0")
    journal = lire_journal("4b-sans-colomb-en-cours.log")
    verifier("Colomb ouvert : processus" not in journal, "aucun Colomb désigné par colomb-en-cours.json")
    verifier_arrete_par_icone(seul, journal, "Colomb")
    relance = attendre_colomb(sauf_pid=seul["pid"])
    verifier(Path(relance["programme"]) == pythonw and relance["port"] == port, "Colomb relancé, même port")
    verifier(len(api(port, "GET", "/api/pigeons/")[1]) == 1, "données intactes (1 pigeon)")

    print("5. Désinstallation, Colomb ouvert (et un autre Colomb du programme)", flush=True)
    autre = lancer_autre_colomb(env)
    propre = desinstaller(PROGRAMME, "5-desinstallation.log")
    verifier(attendre_fin(relance["pid"], 5), "Colomb arrêté")
    journal = lire_journal("5-desinstallation.log")
    verifier("Colomb ouvert : processus" in journal and "ponse 202" in journal and "Colomb s'est arr" in journal
             and "forcé" not in journal, "arrêté par « Quitter » (réponse 202), sans arrêt forcé")
    verifier_arrete_par_icone(autre, journal, "l'autre Colomb du programme (autre dossier de données)")
    verifier(not PROGRAMME.exists(), "dossier du programme supprimé en entier (aucun fichier bloqué)")
    verifier(f"Désinstallation de Colomb {version}" in propre and "Colomb ouvert : processus" in propre
             and "Dossier du programme entièrement supprimé" in propre and "Dossier du programme entièrement supprimé"
             in journal, "le désinstalleur tient son propre journal (et le dit dans celui d'Inno Setup)")
    verifier(entree_installee() is None, "entrée « Applications installées » retirée")
    verifier(not any(r.exists() for r in RACCOURCIS), "raccourcis retirés")
    verifier((DONNEES / "colomb.db").is_file() and (DONNEES / "config.json").is_file()
             and compter_pigeons() == 1, "données conservées (base, réglages, 1 pigeon)")
    verifier((AUTRES_DONNEES / "colomb.db").is_file(), "l'autre dossier de données est conservé")

    print(f"6. Dossier par défaut de l'installateur : {DEFAUT}", flush=True)
    verifier(installer("6-installation-dossier-par-defaut.log") == 0, "installation sans /DIR : code de sortie 0")
    entree = entree_installee()
    verifier(entree is not None and Path(entree["InstallLocation"]) == DEFAUT, "installé dans le dossier par défaut")
    verifier(racine(DEFAUT) == ELEMENTS_INSTALLES, "à la racine, exactement les éléments installés par Colomb")

    print("6a. Désinstallation : un seul Colomb ouvert, sur un autre dossier de données que celui du désinstalleur ;"
          " un fichier bloqué", flush=True)
    verifier(lire_en_cours() is None, "rien dans colomb-en-cours.json du dossier de données du désinstalleur")
    autre = lancer_autre_colomb(env, DEFAUT)
    with open(DEFAUT / "python" / "python314.zip", "rb"):     # comme un antivirus : ni suppression ni déplacement
        propre = desinstaller(DEFAUT, "6a-desinstallation-incomplete.log")
    journal = lire_journal("6a-desinstallation-incomplete.log")
    verifier_arrete_par_icone(autre, journal, "le seul Colomb ouvert (autre dossier de données)")
    verifier(entree_installee() is None, "entrée « Applications installées » retirée")
    verifier(list(releve(DEFAUT)) == ["python\\python314.zip"],
             "il ne reste que le fichier bloqué (aucun fichier retenu par Colomb)")
    incomplete = "Désinstallation incomplète : des fichiers du programme restent dans "
    verifier(any(incomplete in ligne and ligne.endswith("(python)") for ligne in journal.splitlines())
             and incomplete in propre and "entièrement supprimé" not in journal,
             "désinstallation incomplète notée (journal d'Inno Setup et le sien)")

    print("6b. Restes de Colomb et un fichier inconnu : réinstallation refusée", flush=True)
    inconnu = DEFAUT / "Mes notes.txt"
    inconnu.write_text("à garder\n", encoding="utf-8")
    avant = releve(DEFAUT)
    verifier(installer("6b-fichier-inconnu.log") != 0, "installation refusée (code de sortie non nul)")
    journal = lire_journal("6b-fichier-inconnu.log")
    verifier("Dossier refusé" in journal and "restes de Colomb : accepté" not in journal, "refus noté")
    verifier(releve(DEFAUT) == avant and entree_installee() is None, "rien touché dans le dossier, rien installé")
    inconnu.unlink()

    print("6c. Restes de Colomb seulement : réinstallation acceptée", flush=True)
    verifier(installer("6c-reinstallation.log") == 0, "code de sortie 0")
    journal = lire_journal("6c-reinstallation.log")
    verifier("Dossier par défaut avec seulement des restes de Colomb : accepté" in journal, "restes reconnus")
    entree = entree_installee()
    verifier(entree is not None and Path(entree["InstallLocation"]) == DEFAUT and entree["DisplayVersion"] == version
             and racine(DEFAUT) == ELEMENTS_INSTALLES, f"Colomb {version} réinstallé dans le dossier par défaut")
    reinstalle = subprocess.Popen([str(DEFAUT / "python" / "pythonw.exe"), str(DEFAUT / "backend" / "colomb_bureau.py"),
                                   "--sans-navigateur"], cwd=DEFAUT, env=env)
    en_cours = attendre_colomb()
    verifier(en_cours["pid"] == reinstalle.pid and api(port, "GET", "/health")[1]["version"] == version
             and len(api(port, "GET", "/api/pigeons/")[1]) == 1, "Colomb réinstallé fonctionne, données intactes")
    verifier(api(port, "POST", "/api/bureau/quitter")[0] == 202 and attendre_fin(reinstalle.pid), "fermé par « Quitter »")

    print("6d. Désinstallation sans /LOG : son propre journal", flush=True)
    propre = desinstaller(DEFAUT)
    verifier(not os.path.lexists(DEFAUT) and entree_installee() is None, "dossier supprimé en entier, entrée retirée")
    verifier("Désinstallation de Colomb" in propre and "Dossier du programme entièrement supprimé" in propre,
             "noté dans son propre journal")

    print("6e. Dossier par défaut qui est une jonction : refusé", flush=True)
    (CIBLE_JONCTION / "python").mkdir(parents=True)
    (CIBLE_JONCTION / "python" / "python314.zip").write_text("cible de la jonction\n", encoding="utf-8")
    DEFAUT.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(DEFAUT), str(CIBLE_JONCTION)], check=True, capture_output=True)
    try:
        verifier(DEFAUT.is_junction(), "jonction créée vers un dossier d'essai")
        avant = releve(CIBLE_JONCTION)
        verifier(installer("6e-jonction.log") != 0, "installation refusée (code de sortie non nul)")
        verifier("c'est un lien ou une jonction" in lire_journal("6e-jonction.log"), "refus noté : lien ou jonction")
        verifier(releve(CIBLE_JONCTION) == avant and entree_installee() is None, "cible intacte, rien installé")
    finally:
        if DEFAUT.is_junction():
            os.rmdir(DEFAUT)                                # la jonction seulement, pas sa cible

    print("7. Dossier choisi ailleurs, avec des restes de Colomb : refusé (règle inchangée)", flush=True)
    (PROGRAMME / "python").mkdir(parents=True)
    (PROGRAMME / "python" / "python314.zip").write_text("reste\n", encoding="utf-8")
    avant = releve(PROGRAMME)
    verifier(installer("7-restes-ailleurs.log", f"/DIR={PROGRAMME}") != 0, "installation refusée (code de sortie non nul)")
    verifier("Dossier refusé" in lire_journal("7-restes-ailleurs.log") and releve(PROGRAMME) == avant
             and entree_installee() is None, "refus noté, rien touché, rien installé")


def nettoyer_processus() -> None:
    """Seulement nos Colomb d'essai : un pythonw.exe du dossier d'essai ou du
    dossier par défaut (absent avant l'essai), ouvert sur un dossier d'essai."""
    for dossier in (DONNEES, AUTRES_DONNEES):
        pid = (lire_en_cours(dossier) or {}).get("pid")
        programme = Path(programme_du_processus(pid) or "C:/") if processus_vivant(pid) else None
        if programme and (a_l_interieur(programme, ESSAIS) or a_l_interieur(programme, DEFAUT)):
            subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)


def main(argv=None) -> int:
    version = (DEPOT / "backend" / "VERSION").read_text(encoding="utf-8").strip()
    options = argparse.ArgumentParser(description="Essaie l'installateur de Colomb sans toucher à vos données.")
    options.add_argument("installateur", nargs="?", type=Path, default=DEPOT / "dist" / f"Colomb-Setup-{version}.exe")
    args = options.parse_args(argv)
    if not args.installateur.is_file():
        raise SystemExit(f"Installateur introuvable : {args.installateur}")
    reel = vrai_dossier()
    if (dossier_connu("F1B32785-6FBA-4FCF-9D55-7B8E7F157091") / "Colomb").resolve() != reel.resolve():
        raise SystemExit("LOCALAPPDATA ne correspond pas au dossier de Windows : essai annulé.")
    preconditions(reel)
    avant = instantane(reel)
    print(f"  ✓ vos données relevées : {reel} ({len(avant or {})} éléments, rien n'y est écrit)", flush=True)
    verrou = tenir_verrou_des_vraies_donnees(reel)
    if ESSAIS.exists():
        assert ESSAIS.parent.name == ".outils" and ESSAIS.name == "essais installateur"
        shutil.rmtree(ESSAIS)
    JOURNAUX.mkdir(parents=True)
    env = environnement(port_libre(), reel)
    debut_journal = JOURNAL_DESINSTALLATION.stat().st_size if JOURNAL_DESINSTALLATION.is_file() else 0
    reussi = False
    try:
        essayer(args.installateur, version, env)
        reussi = True
    except Echec as erreur:
        print(f"  ✗ {erreur}", flush=True)
    finally:
        nettoyer_processus()
        # Journaux des Colomb d'essai avec ceux de l'installateur (téléchargés
        # par GitHub Actions en cas d'échec).
        for dossier, nom in ((DONNEES, "colomb-donnees-d-essai.log"), (AUTRES_DONNEES, "colomb-autres-donnees.log")):
            if (dossier / "journaux" / "colomb.log").is_file():
                shutil.copyfile(dossier / "journaux" / "colomb.log", JOURNAUX / nom)
        (JOURNAUX / "journal-propre-du-desinstalleur.txt").write_text(
            lire_suite(JOURNAL_DESINSTALLATION, debut_journal), encoding="utf-8")   # cet essai seulement
        entree = entree_installee()
        lieu = Path(entree["InstallLocation"]) if entree else None
        if lieu in (PROGRAMME, DEFAUT) and (lieu / "unins000.exe").is_file():
            print("Nettoyage : désinstallation de l'installation d'essai", flush=True)
            subprocess.run([str(lieu / "unins000.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"],
                           env=env, timeout=300)
            time.sleep(10)
        # Dossier par défaut : absent avant l'essai (vérifié), donc créé par lui.
        if DEFAUT.is_junction():
            os.rmdir(DEFAUT)                                # la jonction seulement
        elif DEFAUT.is_dir():
            shutil.rmtree(DEFAUT, ignore_errors=True)
        noyau.CloseHandle(verrou)
        apres = instantane(reel)
        if apres == avant:
            print(f"  ✓ vos données sont identiques à avant l'essai ({reel})", flush=True)
        else:
            reussi = False
            changes = sorted(set(avant or {}) ^ set(apres or {}) |
                             {k for k in set(avant or {}) & set(apres or {}) if avant[k] != apres[k]})
            print(f"  ✗ VOS DONNÉES ONT CHANGÉ : {changes}", flush=True)
    print("Essai réussi" if reussi else f"ÉCHEC (journaux : {JOURNAUX})", flush=True)
    return 0 if reussi else 1


if __name__ == "__main__":
    sys.exit(main())
