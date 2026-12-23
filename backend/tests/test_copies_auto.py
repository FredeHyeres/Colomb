"""Copies automatiques quotidiennes de la base (copies_auto.py)."""
import re
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pytest

import copies_auto
import sauvegarde_sqlite
from copies_auto import copie_du_jour, faire_tourner, lister
from donnees_essai import contenu_base, creer_donnees, instantane


@pytest.fixture
def donnees(tmp_path):
    return creer_donnees(tmp_path / "Jean-François Lefèvre" / "Colomb", pigeons=4, photos=1)


def quotidiennes(dossier):
    return sorted(p.name for p in dossier.glob("colomb-*.db")
                  if re.fullmatch(r"colomb-\d{8}-\d{6}-quotidienne(-\d+)?\.db", p.name))


def test_une_copie_par_jour(donnees):
    etat = copie_du_jour(donnees.base)
    assert etat.statut == "faite" and etat.fichier.parent.name == "sauvegardes"
    assert contenu_base(etat.fichier) == contenu_base(donnees.base)
    assert copie_du_jour(donnees.base).statut == "deja_faite"
    assert len(quotidiennes(donnees.dossier / "sauvegardes")) == 1


def test_seules_les_7_dernieres_copies_quotidiennes_sont_gardees(donnees):
    dossier = donnees.dossier / "sauvegardes"
    dossier.mkdir()
    for jour in range(1, 11):
        (dossier / f"colomb-202612{jour:02d}-080000-quotidienne.db").write_bytes(b"x")
    autres = ["colomb-20261101-080000-avant-migration-v1-vers-v2.db", "colomb-20261101-090000-avant-reset.db",
              "colomb-20261101-100000-quotidienne-photo.db", "Colomb-sauvegarde-2026-11-01.zip",
              "notes.txt"]
    for nom in autres:
        (dossier / nom).write_bytes(b"y")
    (dossier / "avant-restauration-20261101-110000").mkdir()

    supprimees = faire_tourner(dossier)
    assert [p.name for p in supprimees] == [f"colomb-202612{j:02d}-080000-quotidienne.db" for j in (1, 2, 3)]
    assert quotidiennes(dossier) == [f"colomb-202612{j:02d}-080000-quotidienne.db" for j in range(4, 11)]
    for nom in autres:
        assert (dossier / nom).exists(), nom
    assert (dossier / "avant-restauration-20261101-110000").is_dir()


def test_rotation_apres_la_copie_du_jour(donnees):
    dossier = donnees.dossier / "sauvegardes"
    dossier.mkdir()
    for jour in range(1, 8):
        (dossier / f"colomb-201001{jour:02d}-080000-quotidienne.db").write_bytes(b"x")
    copie_du_jour(donnees.base)
    restantes = quotidiennes(dossier)
    assert len(restantes) == 7 and "colomb-20100101-080000-quotidienne.db" not in restantes
    assert restantes[-1].startswith(f"colomb-{date.today():%Y%m%d}-")


def test_dossier_impossible_a_creer_colomb_continue(donnees):
    (donnees.dossier / "sauvegardes").write_text("un fichier à la place du dossier", encoding="utf-8")
    avant = instantane(donnees)
    etat = copie_du_jour(donnees.base)
    assert etat.statut == "echec" and "sauvegardes" in etat.erreur
    assert copies_auto.ETAT is etat
    assert instantane(donnees) == avant
    assert "Colomb démarre quand même" in copies_auto.message_echec(etat)


def test_disque_plein_colomb_continue(donnees, monkeypatch):
    def plein(source, cible):
        raise sauvegarde_sqlite.SauvegardeImpossible("database or disk is full")
    monkeypatch.setattr(sauvegarde_sqlite, "copier_base", plein)
    etat = copie_du_jour(donnees.base)
    assert etat.statut == "echec" and "disk is full" in etat.erreur


def test_liste_des_copies(donnees):
    dossier = donnees.dossier / "sauvegardes"
    dossier.mkdir()
    sauvegarde_sqlite.copier_base(donnees.base, dossier / "colomb-20261201-080000-quotidienne.db")
    sauvegarde_sqlite.copier_base(donnees.base, dossier / "colomb-20261130-100000-avant-migration-v1-vers-v2.db")
    recente = dossier / "colomb-20261202-080000-quotidienne.db"
    sauvegarde_sqlite.copier_base(donnees.base, recente)
    with closing(sqlite3.connect(recente)) as c:
        c.execute("PRAGMA user_version = 9")
    (dossier / "colomb-20261203-080000-quotidienne.db").write_bytes(b"pas une base" * 200)
    (dossier / "autre.db").write_bytes(b"ignoree")

    copies = lister(dossier, version_app=1)
    assert [(c["nom"][7:22], c["type"], c["pigeons"], c["etat"]) for c in copies] == [
        ("20261203-080000", "quotidienne", None, "illisible"),
        ("20261202-080000", "quotidienne", 4, "trop_recente"),
        ("20261201-080000", "quotidienne", 4, "ok"),
        ("20261130-100000", "avant_migration", 4, "ok"),
    ]
    assert copies[2]["date"] == "2026-12-01T08:00:00"


def test_nom_de_copie_valide():
    assert copies_auto.nom_de_copie_valide("colomb-20261201-080000-quotidienne.db")
    for nom in ("../colomb-20261201-080000-quotidienne.db", "colomb.db", "colomb-x.db",
                "sous/colomb-20261201-080000-quotidienne.db"):
        assert not copies_auto.nom_de_copie_valide(nom), nom


def test_lanceur_demarre_malgre_une_copie_impossible(tmp_path):
    from test_lanceur import arreter, attendre_colomb, lancer, obtenir, port_libre

    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    donnees = creer_donnees(local / "Colomb", pigeons=2, photos=0)
    (donnees.dossier / "sauvegardes").write_text("un fichier à la place du dossier", encoding="utf-8")
    port = port_libre()
    colomb = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, colomb)
        statut, _ = obtenir(port, "/api/pigeons/")
        assert statut == 200
    finally:
        code, sortie = arreter(colomb)
    assert code == 0, sortie
    assert "La copie automatique de la base n'a pas pu être faite" in sortie
    assert "Traceback" not in sortie


def test_lanceur_fait_la_copie_du_jour(tmp_path):
    from test_lanceur import arreter, attendre_colomb, lancer, port_libre

    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    donnees = creer_donnees(local / "Colomb", pigeons=2, photos=0)
    port = port_libre()
    colomb = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, colomb)
    finally:
        code, sortie = arreter(colomb)
    assert code == 0, sortie
    copies = quotidiennes(donnees.dossier / "sauvegardes")
    assert len(copies) == 1 and copies[0].startswith(f"colomb-{date.today():%Y%m%d}-")
