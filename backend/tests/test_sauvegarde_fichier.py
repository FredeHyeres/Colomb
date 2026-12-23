"""Fichier de sauvegarde complète (archive_colomb.py) : création, aller-retour
identique, et refus de tout fichier douteux sans rien écrire hors du dossier
de préparation."""
import hashlib
import json
import sqlite3
import stat
import threading
import zipfile
from contextlib import closing
from pathlib import Path

import pytest

import archive_colomb
from archive_colomb import MESSAGES, SauvegardeRefusee, creer, extraire, nom_autorise
from donnees_essai import contenu_base, creer_donnees, fabriquer_zip, instantane, nombre_pigeons

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"


@pytest.fixture
def donnees(tmp_path):
    # Dossier au nom accentué, avec espaces, comme un profil Windows réel.
    return creer_donnees(tmp_path / "Jean-François Lefèvre" / "Colomb", nom="Lefèvre", pigeons=5, photos=3)


def sauvegarde(d, destination):
    return creer(d.base, d.photos, d.config, destination, "4.0.0")


def test_aller_retour_identique(donnees, tmp_path):
    avant = instantane(donnees)
    fichier = tmp_path / "Colomb-sauvegarde.zip"
    resume = sauvegarde(donnees, fichier)
    assert (resume.pigeons, resume.photos, resume.config, resume.version_base) == (5, 4, True, 1)
    assert resume.taille == fichier.stat().st_size > 0

    with zipfile.ZipFile(fichier) as zf:
        noms = set(zf.namelist())
        manifeste = json.loads(zf.read("manifeste.json"))
    assert noms == {"manifeste.json", "colomb.db", "config.json", "uploads/Lefèvre-p1.jpg",
                    "uploads/Lefèvre-p2.jpg", "uploads/Lefèvre-p3.jpg", "uploads/colombier/colombier.jpg"}
    assert manifeste["format"] == "colomb-sauvegarde" and manifeste["pigeons"] == 5

    contenu = extraire(fichier, tmp_path / "preparation")
    assert contenu_base(contenu.base) == avant["base"]
    assert contenu.config.read_bytes() == avant["config"]
    extraites = {nom: hashlib.sha256(c.read_bytes()).hexdigest()
                 for nom, c in archive_colomb.lister_photos(contenu.photos)}
    assert extraites == avant["photos"]
    # La sauvegarde n'a rien changé aux données, et la base copiée tient en un seul fichier.
    assert instantane(donnees) == avant
    assert not any(p.name.endswith(("-wal", "-shm")) for p in contenu.dossier.iterdir())
    assert list(tmp_path.glob("*.colomb.db")) == []


def test_sauvegarde_pendant_des_ecritures(donnees, tmp_path):
    """Colomb continue d'écrire pendant la sauvegarde : la base copiée reste
    cohérente (API de sauvegarde de SQLite, jamais une copie de fichier)."""
    arret = threading.Event()
    ecrits = []

    def ecrire():
        with closing(sqlite3.connect(donnees.base, timeout=30)) as c:
            i = 0
            while not arret.is_set():
                i += 1
                with c:
                    c.execute("INSERT INTO pigeons (id, date_creation, matricule, annee_naissance, sexe,"
                              " statut, titre_propriete) VALUES (?, '2026-01-01', ?, 2021, 'femelle', 'actif', 1)",
                              (f"w{i}", f"NL-W-{i:06d}"))
                ecrits.append(i)

    fil = threading.Thread(target=ecrire)
    fil.start()
    try:
        while len(ecrits) < 20:
            pass
        resume = sauvegarde(donnees, tmp_path / "pendant.zip")
    finally:
        arret.set()
        fil.join()
    contenu = extraire(tmp_path / "pendant.zip", tmp_path / "preparation")
    with closing(sqlite3.connect(contenu.base)) as c:
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
    assert 5 + 20 <= nombre_pigeons(contenu.base) == resume.pigeons <= 5 + len(ecrits)


def test_espace_disque_insuffisant_a_la_creation(donnees, tmp_path, monkeypatch):
    monkeypatch.setattr(archive_colomb, "espace_libre", lambda dossier: 50 * archive_colomb.MIO)
    with pytest.raises(SauvegardeRefusee) as erreur:
        sauvegarde(donnees, tmp_path / "plein.zip")
    assert erreur.value.motif == "espace_disque"
    assert erreur.value.params == {"necessaire_mo": pytest.approx(101, abs=1), "libre_mo": 50}
    assert not (tmp_path / "plein.zip").exists()


def test_taille_jamais_limitee_par_un_maximum_fixe(donnees, tmp_path, monkeypatch):
    """Une grosse sauvegarde de Colomb passe dès que le disque a la place :
    seule la place libre compte (ici, un fichier de 150 Mo dans les photos)."""
    with open(donnees.photos / "grosse.bin", "wb") as f:
        for _ in range(150):
            f.write(b"\0" * archive_colomb.MIO)
    sauvegarde(donnees, tmp_path / "grosse.zip")
    contenu = extraire(tmp_path / "grosse.zip", tmp_path / "preparation")
    assert (contenu.photos / "grosse.bin").stat().st_size == 150 * archive_colomb.MIO


# --- Refus ------------------------------------------------------------------

def base_minimale(tmp_path):
    base = tmp_path / "source" / "colomb.db"
    if not base.exists():
        creer_donnees(tmp_path / "source", nom="Source", pigeons=1, photos=0)
    return base.read_bytes()


def refus(archive, tmp_path, **options):
    preparation = tmp_path / "preparation"
    with pytest.raises(SauvegardeRefusee) as erreur:
        extraire(archive, preparation, **options)
    return erreur.value


@pytest.mark.parametrize("nom", [
    "../evil.txt", "/absolu.txt", "C:/Windows/evil.txt", "uploads/../../evil.txt", "uploads/./x.jpg",
    "uploads//x.jpg", "uploads/CON.jpg", "uploads/nul", "uploads/a:b.jpg", "uploads/fin.", "uploads/fin ",
    "autre.txt", "uploads", "sauvegardes/colomb.db", "uploads/a\x01b.jpg",
])
def test_nom_de_fichier_dangereux_refuse(tmp_path, nom):
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": base_minimale(tmp_path), nom: b"x"})
    erreur = refus(archive, tmp_path)
    assert erreur.motif == "chemin_interdit"
    assert not (tmp_path / "evil.txt").exists() and not (tmp_path / "preparation").exists()


def test_noms_admis():
    for nom in ("manifeste.json", "colomb.db", "config.json", "uploads/x.jpg", "uploads/colombier/c.png",
                "uploads/Photo d'été 2024.JPG", "uploads/a.b.c.jpg"):
        assert nom_autorise(nom), nom
    assert nom_autorise("uploads/", dossier=True) and nom_autorise("uploads/colombier/", dossier=True)
    assert not nom_autorise("colomb.db/", dossier=True)


def test_lien_symbolique_refuse(tmp_path):
    def lien(nom, info):
        if nom == "uploads/lien.jpg":
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": base_minimale(tmp_path),
                                                 "uploads/lien.jpg": b"/etc/passwd"}, reglage=lien)
    assert refus(archive, tmp_path).motif == "chemin_interdit"


def test_fichier_chiffre_refuse(tmp_path):
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": base_minimale(tmp_path), "uploads/a.jpg": b"x"})
    # zipfile n'écrit jamais l'indicateur « chiffré » : on le pose dans le
    # répertoire central du zip, là où il est lu.
    octets = bytearray(archive.read_bytes())
    position = octets.find(b"PK\x01\x02")
    while position >= 0:
        longueur = int.from_bytes(octets[position + 28:position + 30], "little")
        if octets[position + 46:position + 46 + longueur] == b"uploads/a.jpg":
            octets[position + 8] |= 0x1
        position = octets.find(b"PK\x01\x02", position + 4)
    archive.write_bytes(bytes(octets))
    assert refus(archive, tmp_path).motif == "chiffre"


def test_meme_nom_en_majuscules_et_minuscules_refuse(tmp_path):
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": base_minimale(tmp_path),
                                                 "uploads/Photo.jpg": b"1", "uploads/photo.JPG": b"2"})
    assert refus(archive, tmp_path).motif == "doublon"


def test_pas_un_zip_et_fichier_vide(tmp_path):
    texte = tmp_path / "texte.zip"
    texte.write_text("bonjour", encoding="utf-8")
    assert refus(texte, tmp_path).motif == "pas_un_zip"
    vide = tmp_path / "vide.zip"
    vide.write_bytes(b"")
    assert refus(vide, tmp_path).motif == "vide"
    base = tmp_path / "colomb.db"
    base.write_bytes(base_minimale(tmp_path))
    assert refus(base, tmp_path).motif == "pas_un_zip"      # la base seule n'est pas une sauvegarde complète


@pytest.mark.parametrize("manifeste, motif", [
    (None, "pas_colomb"),
    ({"format": "autre-logiciel", "version_format": 1, "fichiers": {}}, "pas_colomb"),
    ({"format": "colomb-sauvegarde", "version_format": "1", "fichiers": {}}, "pas_colomb"),
    ({"format": "colomb-sauvegarde", "version_format": 1, "fichiers": []}, "pas_colomb"),
    ({"format": "colomb-sauvegarde", "version_format": 99, "fichiers": {}}, "format_recent"),
])
def test_manifeste_absent_invalide_ou_trop_recent(tmp_path, manifeste, motif):
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": base_minimale(tmp_path)}, manifeste=manifeste)
    assert refus(archive, tmp_path).motif == motif


def test_manifeste_illisible(tmp_path):
    archive = tmp_path / "s.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.writestr("colomb.db", b"x")
        zf.writestr("manifeste.json", b"\xff{pas du json")
    assert refus(archive, tmp_path).motif == "pas_colomb"


def test_contenu_different_du_manifeste(tmp_path):
    octets = base_minimale(tmp_path)
    manifeste = {"format": "colomb-sauvegarde", "version_format": 1, "fichiers": {
        "colomb.db": {"taille": len(octets), "sha256": hashlib.sha256(octets).hexdigest()}}}
    # Fichier en trop
    archive = fabriquer_zip(tmp_path / "trop.zip", {"colomb.db": octets, "uploads/intrus.jpg": b"x"},
                            manifeste=manifeste)
    assert refus(archive, tmp_path).motif == "contenu_inattendu"
    # Fichier manquant
    manque = json.loads(json.dumps(manifeste))
    manque["fichiers"]["uploads/absente.jpg"] = {"taille": 1, "sha256": "0" * 64}
    archive = fabriquer_zip(tmp_path / "manque.zip", {"colomb.db": octets}, manifeste=manque)
    assert refus(archive, tmp_path).motif == "contenu_inattendu"
    # Taille différente
    faux = json.loads(json.dumps(manifeste))
    faux["fichiers"]["colomb.db"]["taille"] += 1
    archive = fabriquer_zip(tmp_path / "taille.zip", {"colomb.db": octets}, manifeste=faux)
    assert refus(archive, tmp_path).motif == "contenu_inattendu"


def test_empreinte_differente(tmp_path):
    octets = base_minimale(tmp_path)
    manifeste = {"format": "colomb-sauvegarde", "version_format": 1, "fichiers": {
        "colomb.db": {"taille": len(octets), "sha256": hashlib.sha256(b"autre").hexdigest()}}}
    archive = fabriquer_zip(tmp_path / "s.zip", {"colomb.db": octets}, manifeste=manifeste)
    erreur = refus(archive, tmp_path)
    assert erreur.motif == "fichier_altere" and erreur.params == {"nom": "colomb.db"}


def test_octets_abimes_dans_le_zip(donnees, tmp_path):
    """Un octet modifié au milieu des données compressées : refus, jamais une
    base à moitié juste."""
    fichier = tmp_path / "s.zip"
    sauvegarde(donnees, fichier)
    with zipfile.ZipFile(fichier) as zf:
        entree = zf.getinfo("colomb.db")
    octets = bytearray(fichier.read_bytes())
    debut = entree.header_offset + 30 + len(entree.filename.encode()) + len(entree.extra)
    octets[debut + entree.compress_size // 2] ^= 0xFF
    fichier.write_bytes(bytes(octets))
    assert refus(fichier, tmp_path).motif == "fichier_altere"


def test_base_absente(tmp_path):
    archive = fabriquer_zip(tmp_path / "s.zip", {"config.json": b"{}"})
    assert refus(archive, tmp_path).motif == "base_absente"


def test_espace_disque_controle_avant_d_extraire(donnees, tmp_path, monkeypatch):
    fichier = tmp_path / "s.zip"
    sauvegarde(donnees, fichier)
    monkeypatch.setattr(archive_colomb, "espace_libre", lambda dossier: 10 * archive_colomb.MIO)
    erreur = refus(fichier, tmp_path)
    assert erreur.motif == "espace_disque"
    assert not (tmp_path / "preparation").exists()


def test_taille_decompressee_declaree_au_dela_de_l_espace_libre(tmp_path, monkeypatch):
    """Zip « bombe » : la taille une fois décompressée est déclarée dans le zip
    et contrôlée avant d'écrire quoi que ce soit."""
    octets = base_minimale(tmp_path)
    enorme = b"\0" * (64 * archive_colomb.MIO)
    archive = fabriquer_zip(tmp_path / "bombe.zip", {"colomb.db": octets, "uploads/zero.jpg": enorme})
    assert archive.stat().st_size < 2 * archive_colomb.MIO
    monkeypatch.setattr(archive_colomb, "espace_libre", lambda dossier: 150 * archive_colomb.MIO)
    assert refus(archive, tmp_path).motif == "espace_disque"
    assert not (tmp_path / "preparation").exists()


# --- Textes -----------------------------------------------------------------

def test_messages_identiques_aux_traductions_francaises():
    if not FRONTEND.is_dir():
        pytest.skip("pages web absentes (conteneur Docker)")
    locales = {lang: json.loads((FRONTEND / "locales" / f"{lang}.json").read_text(encoding="utf-8"))
               for lang in ("fr", "nl", "en")}
    assert locales["fr"]["sauvegarde"]["erreurs"] == MESSAGES
    for lang in ("nl", "en"):
        assert set(locales[lang]["sauvegarde"]["erreurs"]) == set(MESSAGES), lang
