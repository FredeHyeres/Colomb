"""Lanceur sans fenêtre (pythonw.exe, Colomb installé) et messages traduits.

- aucune fenêtre : les erreurs vont dans une boîte de dialogue (supprimée ici
  par COLOMB_SANS_DIALOGUE=1, personne pour cliquer) et dans le journal ;
- messages dans la langue de Colomb (config.json), sinon de Windows ;
  COLOMB_LANGUE l'impose ;
- colomb-en-cours.json écrit une fois Colomb prêt, effacé à l'arrêt ;
- un seul Colomb par dossier de données : un deuxième lancement, même pendant
  le démarrage du premier et sur un autre port, rejoint le premier.
Les boîtes de dialogue elles-mêmes ont été vérifiées à la main.
"""
import json
import os
import re
import string
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import pytest

import messages_bureau
import version_base
from donnees_essai import creer_donnees
from test_lanceur import (BACKEND, LANCEUR, WINDOWS, attendre_colomb, attendre_pret, environnement,
                          port_libre)

PYTHONW = Path(sys.executable).with_name("pythonw.exe")
sans_fenetre = pytest.mark.skipif(not WINDOWS or not PYTHONW.is_file(), reason="pythonw.exe (Windows)")


def env_sans_fenetre(local, langue="fr"):
    env = environnement(local)
    env["COLOMB_SANS_DIALOGUE"] = "1"
    if langue:
        env["COLOMB_LANGUE"] = langue
    else:
        env.pop("COLOMB_LANGUE", None)
    return env


def lancer_sans_fenetre(local, port, langue="fr"):
    return subprocess.Popen([str(PYTHONW), str(LANCEUR), "--port", str(port), "--sans-navigateur"],
                            cwd=BACKEND, env=env_sans_fenetre(local, langue))


def tuer(processus):
    if processus.poll() is None:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(processus.pid)], capture_output=True)


def quitter(port):
    requete = urllib.request.Request(f"http://127.0.0.1:{port}/api/bureau/quitter", method="POST",
                                     headers={"Origin": f"http://127.0.0.1:{port}"})
    with urllib.request.urlopen(requete, timeout=10) as reponse:
        assert reponse.status == 202


def lire_journal(local):
    return (local / "Colomb" / "journaux" / "colomb.log").read_text(encoding="utf-8")


# ── Messages ─────────────────────────────────────────────────────────────────

def champs(modele):
    return {nom for _, nom, _, _ in string.Formatter().parse(modele) if nom}


def test_memes_messages_dans_les_trois_langues():
    fr, nl, en = (messages_bureau.TEXTES[l] for l in ("fr", "nl", "en"))
    assert set(nl) == set(en) and set(fr) <= set(nl)
    # Erreurs de base : le français est celui de l'exception (version_base.py).
    assert set(nl) - set(fr) == {"base_plus_recente", "base_illisible", "migration_introuvable",
                                 "migration_copie", "migration_echec"}
    for cle, modele in nl.items():
        assert champs(modele) == champs(en[cle]), cle
        if cle in fr:
            assert champs(modele) == champs(fr[cle]), cle


def test_choix_de_la_langue(tmp_path, monkeypatch):
    config = tmp_path / "config.json"
    monkeypatch.delenv("COLOMB_LANGUE", raising=False)
    assert messages_bureau.langue(config) in messages_bureau.LANGUES          # Windows
    config.write_text(json.dumps({"lang": "nl"}), encoding="utf-8")
    assert messages_bureau.langue(config) == "nl"                             # langue de Colomb
    config.write_text(json.dumps({"lang": "de"}), encoding="utf-8")
    assert messages_bureau.langue(config) == messages_bureau.langue_windows()
    config.write_text("{abîmé", encoding="utf-8")
    assert messages_bureau.langue(config) == messages_bureau.langue_windows()
    monkeypatch.setenv("COLOMB_LANGUE", "EN")
    assert messages_bureau.langue(config) == "en"                             # imposée


def test_langue_choisie_a_l_installation(tmp_path, monkeypatch):
    """Colomb installé : la langue choisie dans l'installateur sert aux
    messages et à l'assistant tant qu'aucune n'est choisie dans Colomb."""
    import asyncio
    import config_manager
    assert messages_bureau.FICHIER_LANGUE_INSTALLATION == BACKEND.parent / "langue-installation.txt"
    config, fichier = tmp_path / "config.json", tmp_path / "langue-installation.txt"
    monkeypatch.delenv("COLOMB_LANGUE", raising=False)
    monkeypatch.setattr(messages_bureau, "FICHIER_LANGUE_INSTALLATION", fichier)
    assert messages_bureau.langue_installation() is None                      # dépôt, Docker
    assert messages_bureau.langue(config) == messages_bureau.langue_windows()
    assert asyncio.run(config_manager.get_config_status())["langue_installation"] is None
    fichier.write_text("nl", encoding="utf-8")
    assert messages_bureau.langue(config) == "nl"
    assert asyncio.run(config_manager.get_config_status())["langue_installation"] == "nl"
    config.write_text(json.dumps({"lang": "en"}), encoding="utf-8")
    assert messages_bureau.langue(config) == "en"                             # choisie dans Colomb
    fichier.write_text("\ufeffFR\r\n", encoding="utf-8")
    assert messages_bureau.langue_installation() == "fr"
    for illisible in ("de", "", "fr nl"):
        fichier.write_text(illisible, encoding="utf-8")
        assert messages_bureau.langue_installation() is None
    monkeypatch.setenv("COLOMB_LANGUE", "en")
    fichier.write_text("nl", encoding="utf-8")
    assert messages_bureau.langue(tmp_path / "absent.json") == "en"           # imposée (tests)


@pytest.mark.skipif(not (BACKEND.parent / "frontend").is_dir(), reason="pages absentes (conteneur)")
def test_assistant_dans_la_langue_de_l_installation():
    """L'assistant applique la langue de l'installation après celle du
    navigateur (chargée au démarrage de la page), jamais avant."""
    js = (BACKEND.parent / "frontend" / "js" / "setup.js").read_text(encoding="utf-8")
    bloc = js[js.index("async function setupCheckExistingConfig"):js.index("document.addEventListener('DOMContentLoaded'")]
    assert "data.langue_installation" in bloc
    assert bloc.index("await i18nReady") < bloc.index("setLanguage(data.langue_installation)")


@pytest.mark.parametrize("erreur, attendu_nl, attendu_en", [
    (version_base.BasePlusRecente(Path("colomb.db"), 9, 1), "versie 9", "version 9"),
    (version_base.BaseIllisible(Path("colomb.db"), "disk I/O error"), "kan niet worden gelezen",
     "cannot be read"),
    (version_base.MigrationImpossible("x", code="introuvable", manquantes=[2]), "[2]", "[2]"),
    (version_base.MigrationImpossible("x", code="copie", depart=1, arrivee=2, detail="plein",
                                      fichier="colomb.db", dossier="sauvegardes"), "back-upkopie", "backup copy"),
    (version_base.MigrationImpossible("x", code="echec", depart=1, arrivee=2, detail="erreur",
                                      copie="c.db"), "mislukt", "failed"),
])
def test_erreurs_de_base_traduites(erreur, attendu_nl, attendu_en):
    assert messages_bureau.erreur_de_base("fr", erreur) == str(erreur)
    assert attendu_nl in messages_bureau.erreur_de_base("nl", erreur)
    assert attendu_en in messages_bureau.erreur_de_base("en", erreur)


def test_boite_de_dialogue_supprimee_pour_les_tests(monkeypatch):
    monkeypatch.setenv("COLOMB_SANS_DIALOGUE", "1")
    debut = time.monotonic()
    messages_bureau.boite("ne doit pas s'afficher")
    assert time.monotonic() - debut < 1


# ── Lanceur sans fenêtre ─────────────────────────────────────────────────────

@sans_fenetre
def test_demarrage_fichier_en_cours_et_arret(tmp_path):
    local = tmp_path / "local"
    port = port_libre()
    processus = lancer_sans_fenetre(local, port)
    try:
        attendre_colomb(port, processus)
        en_cours = attendre_pret(local)
        assert en_cours["port"] == port
        assert en_cours["version"] == (BACKEND / "VERSION").read_text(encoding="utf-8").strip()
        assert en_cours["programme"].lower().endswith("pythonw.exe")
        assert isinstance(en_cours["pid"], int) and re.match(r"\d{4}-\d\d-\d\dT", en_cours["demarre"])
        quitter(port)
        assert processus.wait(timeout=30) == 0
    finally:
        tuer(processus)
    assert not (local / "Colomb" / "colomb-en-cours.json").exists()
    journal = lire_journal(local)
    assert f"port {port}, sans fenêtre, langue fr)" in journal
    assert "Colomb est prêt" in journal and "Colomb est fermé." in journal
    assert "Fin du lanceur (code 0)" in journal


@sans_fenetre
def test_deuxieme_lancement_pendant_le_demarrage_rejoint_le_premier(tmp_path):
    local = tmp_path / "local"
    port, autre_port = port_libre(), port_libre()
    premier = lancer_sans_fenetre(local, port)
    deuxieme = None
    try:
        # Le premier a pris le verrou (sa base est prête) mais ne répond pas
        # encore : le deuxième est lancé à ce moment-là, et sur un autre port.
        limite = time.monotonic() + 60
        while time.monotonic() < limite:
            fichier = local / "Colomb" / "journaux" / "colomb.log"
            if fichier.is_file() and "Base créée" in fichier.read_text(encoding="utf-8"):
                break
            time.sleep(0.05)
        assert not (local / "Colomb" / "colomb-en-cours.json").exists()
        deuxieme = lancer_sans_fenetre(local, autre_port)
        assert deuxieme.wait(timeout=150) == 0
        attendre_colomb(port, premier)
        attendre_pret(local)
        with pytest.raises(OSError):                            # rien sur l'autre port
            urllib.request.urlopen(f"http://127.0.0.1:{autre_port}/health", timeout=2)
        journal = lire_journal(local)
        assert f"Colomb est déjà ouvert : http://127.0.0.1:{port}/" in journal
        assert journal.count("Base créée") == 1 and journal.count("Colomb est prêt") == 1
        quitter(port)
        assert premier.wait(timeout=30) == 0
    finally:
        tuer(premier)
        if deuxieme is not None:
            tuer(deuxieme)


@sans_fenetre
@pytest.mark.parametrize("langue, attendu", [
    ("nl", "poort {port} wordt al gebruikt door een ander programma"),
    ("en", "port {port} is already used by another program"),
    ("fr", "le port {port} est déjà utilisé par un autre programme"),
])
def test_port_pris_message_traduit_sans_colomb_bat(tmp_path, langue, attendu):
    import socket
    local = tmp_path / "local"
    with socket.socket() as occupe:
        occupe.bind(("127.0.0.1", 0))
        occupe.listen()
        port = occupe.getsockname()[1]
        processus = lancer_sans_fenetre(local, port, langue)
        try:
            assert processus.wait(timeout=60) == 2
        finally:
            tuer(processus)
    journal = lire_journal(local)
    assert attendu.format(port=port) in journal
    assert "Colomb.bat" not in journal          # conseil réservé à la fenêtre de Colomb.bat


@sans_fenetre
def test_langue_de_colomb_pour_une_base_trop_recente(tmp_path):
    import sqlite3
    local = tmp_path / "local"
    d = creer_donnees(local / "Colomb", pigeons=1, photos=0, lang="en")
    connexion = sqlite3.connect(d.base)
    connexion.execute("PRAGMA user_version = 99")
    connexion.commit()
    connexion.close()
    processus = lancer_sans_fenetre(local, port_libre(), langue=None)   # langue de config.json
    try:
        assert processus.wait(timeout=60) == 3
    finally:
        tuer(processus)
    journal = lire_journal(local)
    assert "langue en)" in journal
    assert "Colomb cannot be opened.\nColomb's database is at version 99" in journal
    assert "Traceback (most recent call last)" in journal          # trace : journal seulement


# ── Icône près de l'horloge et fin de session ────────────────────────────────

def fenetre_de_colomb(pid, delai=10):
    """Fenêtre cachée de l'icône (zone_notification.py) du processus pid."""
    import ctypes
    from ctypes import wintypes
    import zone_notification
    user32 = ctypes.WinDLL("user32")
    trouvees = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def chaque(hwnd, _):
        classe = ctypes.create_unicode_buffer(64)
        user32.GetClassNameW(hwnd, classe, 64)
        processus = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(processus))
        if classe.value == zone_notification.CLASSE and processus.value == pid:
            trouvees.append(hwnd)
        return True

    limite = time.monotonic() + delai
    while time.monotonic() < limite:
        trouvees.clear()
        user32.EnumWindows(chaque, 0)
        if trouvees:
            return trouvees[0]
        time.sleep(0.1)
    return None


def envoyer(hwnd, message, wparam, delai_ms=15000):
    """SendMessageTimeout : comme Windows à la fin d'une session."""
    import ctypes
    from ctypes import wintypes
    user32 = ctypes.WinDLL("user32")
    user32.SendMessageTimeoutW.argtypes = (wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
                                           wintypes.UINT, wintypes.UINT, ctypes.POINTER(ctypes.c_size_t))
    resultat = ctypes.c_size_t()
    ok = user32.SendMessageTimeoutW(hwnd, message, wparam, 0, 0x0002, delai_ms, ctypes.byref(resultat))
    assert ok, "pas de réponse de la fenêtre de Colomb"
    return resultat.value


@sans_fenetre
def test_quitter_par_l_icone(tmp_path):
    import ctypes
    import zone_notification
    local = tmp_path / "local"
    port = port_libre()
    processus = lancer_sans_fenetre(local, port, langue="nl")
    try:
        attendre_colomb(port, processus)
        en_cours = attendre_pret(local)
        hwnd = fenetre_de_colomb(en_cours["pid"])
        assert hwnd, "fenêtre de l'icône introuvable"
        ctypes.WinDLL("user32").PostMessageW(hwnd, zone_notification.WM_COMMAND, zone_notification.ID_QUITTER, 0)
        assert processus.wait(timeout=30) == 0
    finally:
        tuer(processus)
    journal = lire_journal(local)
    assert "« Quitter Colomb » (icône)" in journal and "Colomb is gesloten." in journal
    # Affichée sur un vrai bureau ; sans barre des tâches, Colomb tourne quand même.
    assert "Icône affichée près de l'horloge" in journal or "Icône impossible à afficher" in journal
    assert fenetre_de_colomb(en_cours["pid"], delai=1) is None
    assert not (local / "Colomb" / "colomb-en-cours.json").exists()


@sans_fenetre
def test_fin_de_session_windows_arret_propre(tmp_path):
    import zone_notification
    local = tmp_path / "local"
    creer_donnees(local / "Colomb", pigeons=2, photos=1)
    port = port_libre()
    processus = lancer_sans_fenetre(local, port)
    try:
        attendre_colomb(port, processus)
        en_cours = attendre_pret(local)
        urllib.request.urlopen(f"http://127.0.0.1:{port}/api/pigeons/", timeout=10).read()
        hwnd = fenetre_de_colomb(en_cours["pid"])
        assert hwnd
        assert envoyer(hwnd, zone_notification.WM_QUERYENDSESSION, 0) == 1     # ne s'y oppose pas
        debut = time.monotonic()
        envoyer(hwnd, zone_notification.WM_ENDSESSION, 1)
        # Rendu la main une fois Colomb arrêté (Windows peut couper ensuite).
        assert time.monotonic() - debut < 5
        assert processus.wait(timeout=10) == 0
    finally:
        tuer(processus)
    journal = lire_journal(local)
    assert "Fin de la session Windows : arrêt de Colomb" in journal and "Colomb est fermé." in journal
    # Arrêt propre : journal SQLite reporté dans colomb.db, plus de fichier -wal.
    assert not (local / "Colomb" / "colomb.db-wal").exists()
    assert not (local / "Colomb" / "colomb-en-cours.json").exists()
