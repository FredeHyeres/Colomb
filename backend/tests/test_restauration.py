"""Restauration (restauration.py) : remplacement complet ou de la base seule,
retour en arrière si une étape échoue, et reprise après une coupure brutale.

Les coupures sont simulées de deux façons :
- dans ce processus, en interrompant la restauration à une étape précise sans
  la laisser se rattraper (comme si le processus disparaissait) ;
- pour de vrai : un autre processus fait la restauration et est tué
  (TerminateProcess sous Windows) à l'étape voulue, puis le vrai lanceur de
  Colomb démarre et doit tout remettre en état avant toute autre chose.
"""
import json
import os
import sqlite3
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest

import archive_colomb
import restauration
from archive_colomb import SauvegardeRefusee
from donnees_essai import contenu_base, creer_donnees, instantane
from restauration import (Donnees, RecuperationImpossible, RestaurationEchouee, Source, appliquer,
                          au_demarrage, preparer_copie, recuperer)

BACKEND = Path(__file__).resolve().parents[1]
ETAPES = ["marqueur", "apres_base", "pendant_photos", "apres_photos", "avant_fin"]


class Coupure(BaseException):
    """Le processus disparaît : rien ne se rattrape (pas une Exception)."""


@pytest.fixture
def actuelles(tmp_path):
    """Données actuelles de Colomb, dans un profil au nom accentué avec espaces."""
    dossier = tmp_path / "Jean-François Lefèvre" / "Colomb"
    creer_donnees(dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1)
    return Donnees.du_dossier(dossier)


@pytest.fixture
def fichier_sauvegarde(tmp_path):
    """Sauvegarde complète d'autres données (autre éleveur, autre langue)."""
    autres = creer_donnees(tmp_path / "autre ordinateur", nom="Janssens", pigeons=7, photos=4, lang="nl",
                           graine=2)
    fichier = tmp_path / "Colomb-sauvegarde.zip"
    archive_colomb.creer(autres.base, autres.photos, autres.config, fichier, "4.0.0")
    return fichier, instantane(autres)


def preparer_source(d, fichier):
    contenu = archive_colomb.extraire(fichier, d.travail / "import", reserve=d.base.stat().st_size)
    preparer_copie(contenu.base, d.base)
    return Source(contenu.base, contenu.photos, contenu.config)


def copie_de_securite(d):
    copies = sorted(d.sauvegardes.glob("avant-restauration-*"))
    assert len(copies) == 1
    return copies[0]


# --- Restauration réussie ----------------------------------------------------

def test_restauration_complete(actuelles, fichier_sauvegarde):
    fichier, attendu = fichier_sauvegarde
    avant = instantane(actuelles)
    copie = appliquer(preparer_source(actuelles, fichier), actuelles)

    assert instantane(actuelles) == attendu
    assert not actuelles.marqueur.exists()
    # La copie de sécurité est l'état exact d'avant : base, photos, réglages.
    assert copie == copie_de_securite(actuelles)
    assert contenu_base(copie / "colomb.db") == avant["base"]
    assert (copie / "config.json").read_bytes() == avant["config"]
    sauvees = {n: c.read_bytes() for n, c in archive_colomb.lister_photos(copie / "uploads")}
    assert set(sauvees) == set(avant["photos"])
    assert (actuelles.photos / "colombier").is_dir()


def test_restauration_de_la_base_seule_garde_photos_et_reglages(actuelles, tmp_path):
    """Copie automatique : la base est remplacée, les photos actuelles et
    config.json restent tels quels."""
    copie_auto = tmp_path / "copie.db"
    archive_colomb.copier_base(actuelles.base, copie_auto)
    with closing(sqlite3.connect(actuelles.base)) as c, c:
        c.execute("DELETE FROM pigeons WHERE id = 'Lefèvre-p3'")
    (actuelles.photos / "nouvelle.jpg").write_bytes(b"photo ajoutee depuis")
    avant = instantane(actuelles)

    preparation = actuelles.travail / "copie"
    preparation.mkdir(parents=True)
    archive_colomb.copier_base(copie_auto, preparation / "colomb.db")
    prete = preparer_copie(preparation / "colomb.db", actuelles.base)
    assert prete.pigeons == 3
    appliquer(Source(preparation / "colomb.db"), actuelles)

    apres = instantane(actuelles)
    assert apres["base"] == contenu_base(copie_auto)
    assert apres["photos"] == avant["photos"] and apres["config"] == avant["config"]
    assert sorted(p.name for p in copie_de_securite(actuelles).iterdir()) == ["colomb.db", "config.json"]


def test_photos_utilisees_par_la_copie_mais_absentes(actuelles, tmp_path):
    copie = tmp_path / "copie.db"
    archive_colomb.copier_base(actuelles.base, copie)
    assert restauration.photos_referencees(copie) == {"Lefèvre-p1.jpg", "Lefèvre-p2.jpg",
                                                      "colombier/colombier.jpg"}


def test_restauration_apres_un_premier_lancement_sans_reglages(tmp_path, fichier_sauvegarde):
    """Assistant de premier lancement : base vide, pas encore de config.json."""
    fichier, attendu = fichier_sauvegarde
    neuves = Donnees.du_dossier(tmp_path / "neuf")
    restauration.version_base.preparer(neuves.base)
    appliquer(preparer_source(neuves, fichier), neuves)
    assert instantane(neuves) == attendu


# --- Préparation : rien n'est touché ------------------------------------------

def test_base_endommagee_pas_colomb_ou_trop_recente(actuelles, tmp_path):
    avant = instantane(actuelles)
    etrangere = tmp_path / "etrangere.db"
    with closing(sqlite3.connect(etrangere)) as c:
        c.execute("CREATE TABLE clients (id INTEGER)")
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer_copie(etrangere, actuelles.base)
    assert erreur.value.motif == "base_pas_colomb"

    recente = tmp_path / "recente.db"
    archive_colomb.copier_base(actuelles.base, recente)
    with closing(sqlite3.connect(recente)) as c:
        c.execute("PRAGMA user_version = 99")
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer_copie(recente, actuelles.base)
    assert erreur.value.motif == "base_recente"
    assert erreur.value.params == {"version_base": 99, "version_app": 1}

    abimee = tmp_path / "abimee.db"
    archive_colomb.copier_base(actuelles.base, abimee)
    with closing(sqlite3.connect(abimee)) as c, c:
        c.executemany("INSERT INTO lignees (id, nom) VALUES (?, ?)",
                      [(f"l{i}", f"{i:05d}" + "x" * 300) for i in range(3000)])
    with open(abimee, "r+b") as f:
        f.seek(4096 * 30)
        f.write(b"\xff" * 4096)
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer_copie(abimee, actuelles.base)
    assert erreur.value.motif == "base_endommagee"
    assert instantane(actuelles) == avant


def ajoute_colonne(conn):
    conn.exec_driver_sql("ALTER TABLE pigeons ADD COLUMN bague_test VARCHAR")


def colonnes(fichier):
    with closing(sqlite3.connect(fichier)) as c:
        return [r[1] for r in c.execute("PRAGMA table_info(pigeons)")]


def test_sauvegarde_ancienne_mise_a_jour_avant_de_remplacer(actuelles, fichier_sauvegarde):
    """Migration fictive (version 1 vers 2) : elle s'applique sur la copie
    extraite, les données actuelles ne sont pas touchées."""
    fichier, _ = fichier_sauvegarde
    avant, octets_fichier = instantane(actuelles), fichier.read_bytes()
    contenu = archive_colomb.extraire(fichier, actuelles.travail / "import")
    prete = preparer_copie(contenu.base, actuelles.base, version_app=2, migrations={2: ajoute_colonne})
    assert prete.migree and prete.version_avant == 1
    assert "bague_test" in colonnes(contenu.base)
    with closing(sqlite3.connect(contenu.base)) as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 2
    assert instantane(actuelles) == avant and fichier.read_bytes() == octets_fichier


def test_migration_en_echec_rien_n_est_touche(actuelles, fichier_sauvegarde):
    fichier, _ = fichier_sauvegarde
    avant = instantane(actuelles)
    contenu = archive_colomb.extraire(fichier, actuelles.travail / "import")

    def echoue(conn):
        conn.exec_driver_sql("ALTER TABLE pigeons ADD COLUMN bague_test VARCHAR")
        raise RuntimeError("migration fictive en échec")

    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer_copie(contenu.base, actuelles.base, version_app=2, migrations={2: echoue})
    assert erreur.value.motif == "migration" and "migration fictive en échec" in erreur.value.params["detail"]
    assert instantane(actuelles) == avant
    assert not list(actuelles.sauvegardes.glob("avant-restauration-*")) if actuelles.sauvegardes.exists() else True


def test_taille_de_page_differente_alignee(actuelles, tmp_path):
    """L'API de sauvegarde ne peut pas écrire dans une base WAL de taille de
    page différente : la copie préparée prend celle de la base actuelle."""
    autre = tmp_path / "page8k" / "colomb.db"
    autre.parent.mkdir()
    with closing(sqlite3.connect(autre)) as c:
        c.execute("PRAGMA page_size = 8192")
        c.execute("CREATE TABLE amorce (a)")
        c.execute("DROP TABLE amorce")
    creer_donnees(autre.parent, nom="Huit", pigeons=2, photos=0, graine=8)
    with closing(sqlite3.connect(autre)) as c:
        assert c.execute("PRAGMA page_size").fetchone()[0] == 8192
    preparation = actuelles.travail / "p"
    preparation.mkdir(parents=True)
    archive_colomb.copier_base(autre, preparation / "colomb.db")
    preparer_copie(preparation / "colomb.db", actuelles.base)
    appliquer(Source(preparation / "colomb.db"), actuelles)
    assert contenu_base(actuelles.base) == contenu_base(autre)


# --- Échecs pendant la restauration -------------------------------------------

def test_copie_de_securite_impossible_rien_n_est_modifie(actuelles, fichier_sauvegarde):
    fichier, _ = fichier_sauvegarde
    source = preparer_source(actuelles, fichier)
    avant = instantane(actuelles)
    actuelles.sauvegardes.write_text("un fichier à la place du dossier", encoding="utf-8")
    with pytest.raises(SauvegardeRefusee) as erreur:
        appliquer(source, actuelles)
    assert erreur.value.motif == "copie_securite"
    assert instantane(actuelles) == avant and not actuelles.marqueur.exists()


@pytest.mark.parametrize("etape", ETAPES)
def test_echec_a_chaque_etape_tout_est_remis(actuelles, fichier_sauvegarde, monkeypatch, etape):
    fichier, _ = fichier_sauvegarde
    source = preparer_source(actuelles, fichier)
    avant = instantane(actuelles)

    def point(e):
        if e == etape:
            raise OSError(f"échec simulé à l'étape {e}")
    monkeypatch.setattr(restauration, "point_de_controle", point)

    with pytest.raises(RestaurationEchouee, match="échec simulé"):
        appliquer(source, actuelles)
    assert instantane(actuelles) == avant
    assert not actuelles.marqueur.exists()


# --- Coupure brutale, puis démarrage -------------------------------------------

@pytest.mark.parametrize("etape", ETAPES)
def test_coupure_a_chaque_etape_puis_demarrage(actuelles, fichier_sauvegarde, monkeypatch, etape):
    fichier, _ = fichier_sauvegarde
    source = preparer_source(actuelles, fichier)
    avant = instantane(actuelles)

    def point(e):
        if e == etape:
            raise Coupure()
    monkeypatch.setattr(restauration, "point_de_controle", point)
    with pytest.raises(Coupure):
        appliquer(source, actuelles)
    assert actuelles.marqueur.exists()

    monkeypatch.undo()
    rapport = au_demarrage(actuelles)
    assert rapport is not None and rapport.copie == copie_de_securite(actuelles).resolve()
    assert instantane(actuelles) == avant
    assert not actuelles.marqueur.exists() and not actuelles.travail.exists()
    assert au_demarrage(actuelles) is None                     # rien de plus au démarrage suivant


def test_coupure_apres_les_reglages_sans_config_d_origine(tmp_path, fichier_sauvegarde, monkeypatch):
    """Premier lancement (pas de config.json) : après la remise en état, il
    n'y a de nouveau pas de config.json, et l'assistant se relance."""
    fichier, _ = fichier_sauvegarde
    neuves = Donnees.du_dossier(tmp_path / "neuf")
    restauration.version_base.preparer(neuves.base)
    source = preparer_source(neuves, fichier)
    avant = instantane(neuves)

    def point(e):
        if e == "avant_fin":
            raise Coupure()
    monkeypatch.setattr(restauration, "point_de_controle", point)
    with pytest.raises(Coupure):
        appliquer(source, neuves)
    assert neuves.config.exists()
    monkeypatch.undo()
    au_demarrage(neuves)
    assert instantane(neuves) == avant and not neuves.config.exists()


def test_remise_en_etat_interrompue_puis_reprise(actuelles, fichier_sauvegarde, monkeypatch):
    fichier, _ = fichier_sauvegarde
    source = preparer_source(actuelles, fichier)
    avant = instantane(actuelles)

    def point(e):
        if e == "apres_photos":
            raise Coupure()
    monkeypatch.setattr(restauration, "point_de_controle", point)
    with pytest.raises(Coupure):
        appliquer(source, actuelles)

    # La remise en état échoue à son tour (réglages) : le marqueur reste…
    def config_bloquee(source_, cible):
        raise PermissionError("config.json bloqué")
    monkeypatch.setattr(restauration, "_copier_fichier", config_bloquee)
    with pytest.raises(RecuperationImpossible):
        recuperer(actuelles)
    assert actuelles.marqueur.exists()

    # … et le démarrage suivant termine le travail.
    monkeypatch.undo()
    assert au_demarrage(actuelles) is not None
    assert instantane(actuelles) == avant


def test_marqueur_illisible_ou_copie_absente(actuelles):
    actuelles.marqueur.write_text("{pas du json", encoding="utf-8")
    with pytest.raises(RecuperationImpossible):
        au_demarrage(actuelles)
    actuelles.marqueur.write_text(json.dumps({"copie": "sauvegardes/avant-restauration-absente"}),
                                  encoding="utf-8")
    with pytest.raises(RecuperationImpossible):
        au_demarrage(actuelles)
    actuelles.marqueur.write_text(json.dumps({"copie": "../../ailleurs"}), encoding="utf-8")
    with pytest.raises(RecuperationImpossible):
        au_demarrage(actuelles)


# --- Processus réellement tué -------------------------------------------------

SCRIPT_TUE = r'''
import sys, time
from pathlib import Path
import restauration, archive_colomb

etape, signal_arrivee, dossier, fichier = sys.argv[1:5]

def point(e):
    if e == etape:
        Path(signal_arrivee).write_text(e)
        time.sleep(600)              # attend d'être tué
restauration.point_de_controle = point

d = restauration.Donnees.du_dossier(Path(dossier))
contenu = archive_colomb.extraire(Path(fichier), d.travail / "import", reserve=d.base.stat().st_size)
restauration.preparer_copie(contenu.base, d.base)
restauration.appliquer(restauration.Source(contenu.base, contenu.photos, contenu.config), d)
print("TERMINE")
'''


def environnement_bureau(local):
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("POSTGRES_", "COLOMB_", "DATABASE_URL", "UPLOAD_DIR", "CONFIG_DIR",
                                "FRONTEND_DIR"))}
    env.update(LOCALAPPDATA=str(local), COLOMB_MODE="bureau", PYTHONPATH=str(BACKEND),
               PYTHONIOENCODING="utf-8")
    return env


@pytest.mark.parametrize("etape", ["apres_base", "pendant_photos"])
def test_processus_tue_puis_vrai_demarrage_de_colomb(tmp_path, fichier_sauvegarde, etape):
    from test_lanceur import arreter, attendre_colomb, lancer, port_libre

    fichier, _ = fichier_sauvegarde
    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    d = Donnees.du_dossier(local / "Colomb")
    creer_donnees(d.dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1)
    avant = instantane(d)

    signal_arrivee = tmp_path / "arrivee.txt"
    processus = subprocess.Popen(
        [sys.executable, "-c", SCRIPT_TUE, etape, str(signal_arrivee), str(d.dossier), str(fichier)],
        cwd=tmp_path, env=environnement_bureau(local), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, encoding="utf-8")
    limite = time.monotonic() + 60
    while not signal_arrivee.exists():
        if processus.poll() is not None or time.monotonic() > limite:
            processus.kill()
            pytest.fail(processus.communicate()[0])
        time.sleep(0.05)
    processus.kill()                     # TerminateProcess : aucun nettoyage
    processus.communicate(timeout=30)    # (et ferme le tube de sa sortie)
    assert d.marqueur.exists()
    if etape == "pendant_photos":
        assert not d.photos.exists()     # coupé entre les deux renommages
    else:
        assert contenu_base(d.base) != avant["base"]   # la base était déjà remplacée

    port = port_libre()
    colomb = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, colomb)
    finally:
        code, sortie = arreter(colomb)
    assert code == 0, sortie
    assert "Une restauration de sauvegarde a été interrompue" in sortie
    assert "Traceback" not in sortie
    assert instantane(d) == avant
    assert not d.marqueur.exists() and not d.travail.exists()
