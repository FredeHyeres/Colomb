"""Journal du mode bureau (journal.py) : <dossier de données>/journaux/colomb.log.

- ce qui s'est passé (démarrage, base, copie du jour, arrêt), avec la trace
  complète des erreurs dans le fichier mais jamais à l'écran ;
- au plus cinq fichiers de 1 Mo ;
- dossier de l'utilisateur remplacé par %USERPROFILE% ;
- dossier de données inaccessible : journal dans le dossier temporaire ;
- jamais dans une sauvegarde.
Les fonctions du journal sont essayées dans un processus à part : elles
modifient la configuration de logging du processus.
"""
import json
import os
import sqlite3
from contextlib import closing
import subprocess
import sys
from pathlib import Path

import pytest

from donnees_essai import creer_donnees
from test_lanceur import (BACKEND, WINDOWS, arreter, attendre_colomb, attendre_pret, environnement,
                          lancer, lancer_et_attendre, port_libre)

ESSAI = r'''
import json, logging, os, sys, threading
sys.path.insert(0, sys.argv[1])
import journal
journal.TAILLE_MAX = int(sys.argv[3])
dossier = journal.configurer(sys.argv[2], console=sys.argv[4] == "oui")
log = logging.getLogger("colomb.essai")
log.info("Chemin : %s", os.path.join(os.environ.get("USERPROFILE", "/x"), "Documents", "colomb.db"))
try:
    1 / 0
except ZeroDivisionError:
    log.error("Erreur d'essai", exc_info=True)
logging.getLogger("colomb.lanceur").info("Message du lanceur")
fil = threading.Thread(target=lambda: [][1], name="fil-essai")
fil.start(); fil.join()
for i in range(int(sys.argv[5])):
    log.info("ligne %05d %s", i, "x" * 80)
fichier = str(journal.fichier())
journal.fermer()
print("RESULTAT=" + json.dumps({"dossier": str(dossier), "fichier": fichier}))
'''


def essayer(tmp_path, donnees, taille=1_000_000, console=False, lignes=0, env_en_plus=None):
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    env.update(env_en_plus or {})
    sortie = subprocess.run([sys.executable, "-c", ESSAI, str(BACKEND), str(donnees), str(taille),
                             "oui" if console else "non", str(lignes)],
                            env=env, capture_output=True, text=True, encoding="utf-8", timeout=60)
    ligne = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert ligne, sortie.stdout + sortie.stderr
    return json.loads(ligne[0][len("RESULTAT="):]), sortie


def test_contenu_et_traces(tmp_path):
    resultat, _ = essayer(tmp_path, tmp_path / "Colomb")
    assert Path(resultat["dossier"]) == tmp_path / "Colomb" / "journaux"
    texte = Path(resultat["fichier"]).read_text(encoding="utf-8")
    assert "INFO     colomb.essai : Chemin :" in texte
    assert "ERROR    colomb.essai : Erreur d'essai" in texte and "ZeroDivisionError" in texte
    assert "Traceback (most recent call last)" in texte
    assert "Message du lanceur" in texte
    assert "Erreur non gérée dans le fil fil-essai" in texte and "IndexError" in texte
    assert (tmp_path / "Colomb" / "journaux" / "plantage.log").is_file()


@pytest.mark.skipif(not WINDOWS, reason="dossier de l'utilisateur Windows")
def test_dossier_de_l_utilisateur_masque(tmp_path):
    resultat, _ = essayer(tmp_path, tmp_path / "Colomb")
    texte = Path(resultat["fichier"]).read_text(encoding="utf-8")
    profil = os.environ["USERPROFILE"]
    assert profil.lower() not in texte.lower()
    assert r"Chemin : %USERPROFILE%\Documents\colomb.db" in texte


def test_ecran_sans_trace_ni_messages_du_lanceur(tmp_path):
    _, sortie = essayer(tmp_path, tmp_path / "Colomb", console=True)
    assert "ERROR : Erreur d'essai" in sortie.stderr
    assert "Traceback" not in sortie.stderr and "Traceback" not in sortie.stdout
    assert "Message du lanceur" not in sortie.stderr      # déjà affiché par le lanceur


def test_cinq_fichiers_au_plus(tmp_path):
    resultat, _ = essayer(tmp_path, tmp_path / "Colomb", taille=5000, lignes=600)
    dossier = Path(resultat["dossier"])
    noms = sorted(f.name for f in dossier.iterdir() if f.name.startswith("colomb.log"))
    assert noms == ["colomb.log", "colomb.log.1", "colomb.log.2", "colomb.log.3", "colomb.log.4"]
    assert all(f.stat().st_size <= 5000 + 200 for f in dossier.glob("colomb.log*"))
    # Les lignes les plus récentes sont gardées.
    assert "ligne 00599" in (dossier / "colomb.log").read_text(encoding="utf-8")


def test_dossier_inaccessible_journal_dans_le_dossier_temporaire(tmp_path):
    bloque = tmp_path / "pas-un-dossier"
    bloque.write_text("fichier à la place du dossier de données", encoding="utf-8")
    temporaire = tmp_path / "temp"
    temporaire.mkdir()
    resultat, _ = essayer(tmp_path, bloque, env_en_plus={"TEMP": str(temporaire), "TMP": str(temporaire),
                                                         "TMPDIR": str(temporaire)})
    assert Path(resultat["dossier"]) == temporaire / "Colomb" / "journaux"
    assert "Erreur d'essai" in Path(resultat["fichier"]).read_text(encoding="utf-8")


def test_vrai_lanceur(tmp_path):
    local = tmp_path / "local"
    port = port_libre()
    processus = lancer(local, port, BACKEND)
    attendre_colomb(port, processus)
    attendre_pret(local)
    sortie = arreter(processus)
    journal = (local / "Colomb" / "journaux" / "colomb.log").read_text(encoding="utf-8")
    version = (BACKEND / "VERSION").read_text(encoding="utf-8").strip()
    for attendu in (f"colomb.lanceur : Colomb {version} démarre (Python ", f"port {port}, avec fenêtre, langue fr)",
                    "Base créée (version", "Colomb démarre…", "Copie du jour : faite",
                    f"Colomb est prêt : http://127.0.0.1:{port}/", "Colomb est fermé.",
                    "Fin du lanceur (code 0)"):
        assert attendu in journal, attendu
    assert "Traceback" not in sortie and "Traceback" not in journal
    if WINDOWS:
        assert os.environ["USERPROFILE"].lower() not in journal.lower()
        assert r"%USERPROFILE%" in journal


def test_erreur_de_demarrage_trace_dans_le_journal_seulement(tmp_path):
    local = tmp_path / "local"
    d = creer_donnees(local / "Colomb", pigeons=1, photos=0)
    with closing(sqlite3.connect(d.base)) as c, c:
        c.execute("PRAGMA user_version = 99")
    c.close()
    code, sortie = lancer_et_attendre(local, port_libre(), BACKEND)
    assert code == 3 and "Impossible d'ouvrir Colomb" in sortie and "Traceback" not in sortie
    journal = (local / "Colomb" / "journaux" / "colomb.log").read_text(encoding="utf-8")
    assert "ERROR    colomb.lanceur : Base refusée (BasePlusRecente)" in journal
    assert "Traceback (most recent call last)" in journal and "version 99" in journal
    assert "Fin du lanceur (code 3)" in journal


def test_jamais_dans_une_sauvegarde(tmp_path):
    import zipfile
    import archive_colomb
    d = creer_donnees(tmp_path / "Colomb", pigeons=1, photos=1)
    (d.dossier / "journaux").mkdir()
    (d.dossier / "journaux" / "colomb.log").write_text("journal", encoding="utf-8")
    fichier = tmp_path / "sauvegarde.zip"
    archive_colomb.creer(d.base, d.photos, d.config, fichier, "0.0.0")
    with zipfile.ZipFile(fichier) as z:
        assert not [n for n in z.namelist() if "journa" in n]
