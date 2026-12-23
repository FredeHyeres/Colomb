"""Copies de sécurité d'avant restauration (restauration.py) : liste, retour à
ces données, suppression à la demande.

Point clé : revenir à une copie ne la modifie jamais. Ses fichiers sont copiés
dans la préparation ; si le retour échoue ou est coupé, les données d'avant le
retour reviennent (par la nouvelle copie de sécurité) et la copie choisie est
toujours entière, octet pour octet.
"""
import hashlib
import json
import os
import sqlite3
import stat
import sys
from contextlib import closing
from datetime import date, timedelta

import pytest

import archive_colomb
import copies_auto
import restauration
from archive_colomb import SauvegardeRefusee
from donnees_essai import contenu_base, creer_donnees, instantane
from restauration import (Donnees, RestaurationEchouee, Source, appliquer, au_demarrage,
                          lister_copies_securite, preparer_copie, preparer_retour,
                          supprimer_copie_securite)
from test_restauration import (ETAPES, Coupure, actuelles, ajoute_colonne, colonnes,  # noqa: F401
                               fichier_sauvegarde, preparer_source)


def empreinte(dossier):
    """Chaque fichier du dossier (chemin relatif → sha256) : rien d'ajouté,
    d'enlevé ni de modifié si deux empreintes sont égales."""
    return {chemin.relative_to(dossier).as_posix(): hashlib.sha256(chemin.read_bytes()).hexdigest()
            for chemin in sorted(dossier.rglob("*")) if chemin.is_file()}


def restaurer_fichier(d, fichier):
    """Restauration complète : renvoie la copie de sécurité (données d'avant)."""
    return appliquer(preparer_source(d, fichier), d)


def restaurer_base_seule(d, base):
    preparation = d.travail / "base-seule"
    preparation.mkdir(parents=True)
    archive_colomb.copier_base(base, preparation / "colomb.db")
    preparer_copie(preparation / "colomb.db", d.base)
    return appliquer(Source(preparation / "colomb.db"), d)


def preparer(d, nom, **options):
    dossier = d.travail / f"retour-{len(list(d.travail.glob('retour-*'))) if d.travail.exists() else 0}"
    dossier.mkdir(parents=True)
    return preparer_retour(d, nom, dossier, **options)


@pytest.fixture
def apres_restauration(actuelles, fichier_sauvegarde):
    """Données A remplacées par la sauvegarde B : la copie X garde A."""
    fichier, b = fichier_sauvegarde
    a = instantane(actuelles)
    x = restaurer_fichier(actuelles, fichier)
    assert instantane(actuelles) == b
    return actuelles, x, a, b


# --- Liste -----------------------------------------------------------------------

def test_liste_des_copies(apres_restauration, tmp_path):
    d, x, a, _ = apres_restauration
    # Une restauration de la base seule : sa copie ne contient pas les photos.
    y = restaurer_base_seule(d, x / "colomb.db")
    # Ce qui n'est pas une copie de sécurité est ignoré ; une copie abîmée est signalée.
    (d.sauvegardes / "avant-restauration-20260101-000000.txt").write_text("fichier")
    (d.sauvegardes / "avant-restauration-pas-une-date").mkdir()
    (d.sauvegardes / "avant-restauration-20260102-000000").mkdir()
    (d.sauvegardes / "avant-restauration-20260103-000000").mkdir()
    (d.sauvegardes / "avant-restauration-20260103-000000" / "colomb.db").write_bytes(b"pas une base" * 10)
    recente = d.sauvegardes / "avant-restauration-20260104-000000"
    recente.mkdir()
    archive_colomb.copier_base(d.base, recente / "colomb.db")
    with closing(sqlite3.connect(recente / "colomb.db")) as c:
        c.execute("PRAGMA user_version = 99")

    copies = {c["nom"]: c for c in lister_copies_securite(d)}
    assert set(copies) == {x.name, y.name, "avant-restauration-20260102-000000",
                           "avant-restauration-20260103-000000", recente.name}
    assert [c["nom"] for c in lister_copies_securite(d)][:2] == sorted([x.name, y.name], reverse=True)
    cx = copies[x.name]
    assert (cx["pigeons"], cx["photos"], cx["reglages"], cx["etat"]) == (3, len(a["photos"]), True, "ok")
    assert cx["taille"] == restauration.taille_dossier(x) > (x / "colomb.db").stat().st_size
    assert cx["date"] == restauration.date_copie_securite(x.name).isoformat()
    cy = copies[y.name]
    assert (cy["pigeons"], cy["photos"], cy["reglages"], cy["etat"]) == (7, None, True, "ok")
    assert copies["avant-restauration-20260102-000000"]["etat"] == "illisible"
    assert copies["avant-restauration-20260103-000000"]["etat"] == "illisible"
    assert copies[recente.name]["etat"] == "trop_recente"


# --- Revenir à une copie ---------------------------------------------------------

def test_retour_complet_la_copie_reste_intacte(apres_restauration):
    d, x, a, b = apres_restauration
    empreinte_x = empreinte(x)
    retour = preparer(d, x.name)
    assert (retour.copie.pigeons, retour.photos, retour.reglages) == (3, len(a["photos"]), True)
    assert instantane(d) == b and empreinte(x) == empreinte_x          # préparer ne touche à rien
    z = appliquer(retour.source, d)

    assert instantane(d) == a                     # base, photos et réglages d'avant
    assert empreinte(x) == empreinte_x            # la copie choisie est toujours entière
    assert z != x and contenu_base(z / "colomb.db") == b["base"]       # B a sa propre copie
    assert {c["nom"] for c in lister_copies_securite(d)} == {x.name, z.name}
    # On peut y revenir une seconde fois : elle n'a pas été consommée.
    appliquer(preparer(d, z.name).source, d)
    assert instantane(d) == b
    appliquer(preparer(d, x.name).source, d)
    assert instantane(d) == a and empreinte(x) == empreinte_x


def test_retour_a_une_copie_sans_photos(apres_restauration):
    """Copie faite avant la restauration d'une copie automatique (base seule) :
    base et réglages de la copie, photos actuelles conservées."""
    d, x, _, b = apres_restauration
    y = restaurer_base_seule(d, x / "colomb.db")         # base A, photos et réglages B
    assert not (y / "uploads").exists()
    photo_b = next(iter(sorted(b["photos"])))
    (d.dossier / photo_b).unlink()                      # une photo utilisée par la base B a disparu
    (d.photos / "nouvelle.jpg").write_bytes(b"ajoutee")
    photos_avant = instantane(d)["photos"]
    empreinte_y = empreinte(y)

    retour = preparer(d, y.name)
    assert (retour.photos, retour.reglages, retour.photos_manquantes) == (None, True, 1)
    appliquer(retour.source, d)
    apres = instantane(d)
    assert apres["base"] == b["base"] and apres["config"] == b["config"]
    assert apres["photos"] == photos_avant
    assert empreinte(y) == empreinte_y


@pytest.mark.parametrize("etape", ETAPES)
def test_retour_en_echec_a_chaque_etape(apres_restauration, monkeypatch, etape):
    d, x, _, b = apres_restauration
    empreinte_x = empreinte(x)
    retour = preparer(d, x.name)

    def point(e):
        if e == etape:
            raise OSError(f"échec simulé à l'étape {e}")
    monkeypatch.setattr(restauration, "point_de_controle", point)
    with pytest.raises(RestaurationEchouee):
        appliquer(retour.source, d)
    assert instantane(d) == b and not d.marqueur.exists()
    assert empreinte(x) == empreinte_x


@pytest.mark.parametrize("etape", ETAPES)
def test_retour_coupe_a_chaque_etape_puis_demarrage(apres_restauration, monkeypatch, etape):
    d, x, a, b = apres_restauration
    empreinte_x = empreinte(x)
    retour = preparer(d, x.name)

    def point(e):
        if e == etape:
            raise Coupure()
    monkeypatch.setattr(restauration, "point_de_controle", point)
    with pytest.raises(Coupure):
        appliquer(retour.source, d)
    assert d.marqueur.exists()
    assert empreinte(x) == empreinte_x            # même au milieu de l'échange des photos

    monkeypatch.undo()
    rapport = au_demarrage(d)
    assert rapport is not None and rapport.copie != x.resolve()   # remise par la nouvelle copie
    assert instantane(d) == b and not d.marqueur.exists()
    assert empreinte(x) == empreinte_x
    # Et le retour peut être refait ensuite.
    appliquer(preparer(d, x.name).source, d)
    assert instantane(d) == a and empreinte(x) == empreinte_x


def test_copie_d_une_version_precedente_mise_a_jour_sur_la_preparation(apres_restauration):
    d, x, _, b = apres_restauration
    empreinte_x = empreinte(x)
    retour = preparer(d, x.name, version_app=2, migrations={2: ajoute_colonne})
    assert retour.copie.migree and "bague_test" in colonnes(retour.source.base)
    assert "bague_test" not in colonnes(x / "colomb.db")
    assert instantane(d) == b and empreinte(x) == empreinte_x


def test_migration_en_echec_rien_n_est_touche(apres_restauration):
    d, x, _, b = apres_restauration
    empreinte_x = empreinte(x)

    def echoue(conn):
        raise RuntimeError("migration en panne")
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer(d, x.name, version_app=2, migrations={2: echoue})
    assert erreur.value.motif == "migration"
    assert instantane(d) == b and empreinte(x) == empreinte_x


def test_copie_endommagee_ou_trop_recente_refusee(apres_restauration):
    d, x, _, b = apres_restauration
    abimee = d.sauvegardes / "avant-restauration-20260103-000000"
    abimee.mkdir()
    (abimee / "colomb.db").write_bytes(b"pas une base" * 100)
    sans_base = d.sauvegardes / "avant-restauration-20260102-000000"
    sans_base.mkdir()
    for nom, motif in [(abimee.name, "base_endommagee"), (sans_base.name, "base_absente")]:
        with pytest.raises(SauvegardeRefusee) as erreur:
            preparer(d, nom)
        assert erreur.value.motif == motif
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer(d, x.name, version_app=0)
    assert erreur.value.motif == "base_recente"
    assert instantane(d) == b


def test_espace_disque_verifie_avant_de_commencer(apres_restauration, monkeypatch):
    d, x, _, b = apres_restauration
    empreinte_x = empreinte(x)
    monkeypatch.setattr(archive_colomb, "espace_libre", lambda dossier: 10 * archive_colomb.MIO)
    with pytest.raises(SauvegardeRefusee) as erreur:
        preparer(d, x.name)
    assert erreur.value.motif == "espace_disque"
    assert erreur.value.params["libre_mo"] == 10
    assert instantane(d) == b and empreinte(x) == empreinte_x


NOMS_REFUSES = ["../Colomb", "..", "", "avant-restauration-2026", "avant-restauration-20261399-999999",
                "colomb-20261222-010101-quotidienne.db", "avant-restauration-20260101-000000/../..",
                "avant-restauration-20260101-000000\\..\\..", "C:\\Windows", "/etc"]


@pytest.mark.parametrize("nom", NOMS_REFUSES)
def test_noms_refuses(apres_restauration, nom):
    d, x, _, b = apres_restauration
    for action in (lambda: preparer(d, nom), lambda: supprimer_copie_securite(d, nom)):
        with pytest.raises(SauvegardeRefusee) as erreur:
            action()
        assert erreur.value.motif == "copie_introuvable"
    assert instantane(d) == b and x.is_dir()


@pytest.mark.skipif(sys.platform != "win32", reason="jonction NTFS")
def test_jonction_vers_un_autre_dossier_ignoree(apres_restauration, tmp_path):
    import _winapi
    d, x, _, b = apres_restauration
    ailleurs = tmp_path / "ailleurs"
    ailleurs.mkdir()
    archive_colomb.copier_base(x / "colomb.db", ailleurs / "colomb.db")
    (ailleurs / "precieux.txt").write_text("à garder")
    lien = d.sauvegardes / "avant-restauration-20260105-000000"
    _winapi.CreateJunction(str(ailleurs), str(lien))

    assert lien.name not in {c["nom"] for c in lister_copies_securite(d)}
    for action in (lambda: preparer(d, lien.name), lambda: supprimer_copie_securite(d, lien.name)):
        with pytest.raises(SauvegardeRefusee):
            action()
    assert (ailleurs / "precieux.txt").read_text() == "à garder"


# --- Suppression -----------------------------------------------------------------

def test_suppression_d_une_copie(apres_restauration):
    d, x, _, _ = apres_restauration
    y = restaurer_base_seule(d, x / "colomb.db")
    quotidienne = d.sauvegardes / "colomb-20261220-080000-quotidienne.db"
    archive_colomb.copier_base(d.base, quotidienne)
    # Un fichier en lecture seule n'empêche pas la suppression.
    photo = next(p for p in (x / "uploads").rglob("*") if p.is_file())
    os.chmod(photo, stat.S_IREAD)
    donnees = instantane(d)

    supprimer_copie_securite(d, x.name)
    assert not x.exists()
    assert [c["nom"] for c in lister_copies_securite(d)] == [y.name]
    assert quotidienne.is_file() and instantane(d) == donnees
    assert not list(d.travail.glob("suppression-*"))
    with pytest.raises(SauvegardeRefusee) as erreur:
        supprimer_copie_securite(d, x.name)
    assert erreur.value.motif == "copie_introuvable"


def test_pas_de_suppression_pendant_une_restauration(apres_restauration):
    d, x, _, _ = apres_restauration
    d.marqueur.write_text(json.dumps({"copie": f"sauvegardes/{x.name}"}), encoding="utf-8")
    empreinte_x = empreinte(x)
    with pytest.raises(SauvegardeRefusee) as erreur:
        supprimer_copie_securite(d, x.name)
    assert erreur.value.motif == "occupe"
    assert empreinte(x) == empreinte_x


def test_jamais_effacees_automatiquement(apres_restauration):
    """Ni la rotation des copies quotidiennes, ni le démarrage n'y touchent."""
    d, x, _, _ = apres_restauration
    empreinte_x = empreinte(x)
    for jour in range(12):
        quand = date(2026, 1, 1) + timedelta(days=jour)
        (d.sauvegardes / f"colomb-{quand:%Y%m%d}-080000-quotidienne.db").write_bytes(b"x")
    copies_auto.copie_du_jour(d.base)                 # copie du jour, puis rotation
    au_demarrage(d)
    assert len(list(d.sauvegardes.glob("colomb-*-quotidienne.db"))) == copies_auto.A_GARDER
    assert empreinte(x) == empreinte_x
    assert [c["nom"] for c in lister_copies_securite(d)] == [x.name]
