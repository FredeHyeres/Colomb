"""Dossiers de données de Colomb pour les tests de sauvegarde et de restauration."""
import hashlib
import json
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import version_base
from archive_colomb import FORMAT, MANIFESTE, VERSION_FORMAT, lister_photos


@dataclass
class Dossier:
    """Dossier de données de Colomb (mode bureau) : base, photos, réglages."""
    dossier: Path

    @property
    def base(self):
        return self.dossier / "colomb.db"

    @property
    def photos(self):
        return self.dossier / "uploads"

    @property
    def config(self):
        return self.dossier / "config.json"


def creer_donnees(dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1, catalogue=True):
    """Base (version actuelle), fiche éleveur, pigeons, photos et config.json.

    Comme une vraie base, elle a un catalogue (ici un seul ingrédient) : au
    démarrage, Colomb ne charge le catalogue de base que s'il est entièrement
    vide (catalogue=False pour ce cas)."""
    d = Dossier(Path(dossier))
    version_base.preparer(d.base)
    with closing(sqlite3.connect(d.base)) as c, c:
        if catalogue:
            c.execute("INSERT INTO feed_ingredients (name, created_at) VALUES (?, '2026-01-01 00:00:00')",
                      (f"Maïs de {nom}",))
        c.execute("INSERT INTO eleveur (id, nom, prenom, ville, email, photo_colombier) VALUES "
                  "('e1', ?, 'Hélène', 'Namur', 'essai@example.com', '/uploads/colombier/colombier.jpg')",
                  (nom,))
        for i in range(1, pigeons + 1):
            c.execute("INSERT INTO pigeons (id, date_creation, matricule, annee_naissance, sexe, statut,"
                      " titre_propriete, photo) VALUES (?, '2026-01-01 00:00:00', ?, 2020, 'male', 'actif', 1, ?)",
                      (f"{nom}-p{i}", f"BE-{graine}-{i:04d}", f"/uploads/{nom}-p{i}.jpg" if i <= photos else None))
    (d.photos / "colombier").mkdir(parents=True, exist_ok=True)
    for i in range(1, photos + 1):
        (d.photos / f"{nom}-p{i}.jpg").write_bytes(hashlib.sha256(f"{nom}{i}{graine}".encode()).digest() * 500)
    (d.photos / "colombier" / "colombier.jpg").write_bytes(f"colombier de {nom}".encode() * 300)
    d.config.write_text(json.dumps({"lang": lang, "nom": nom}, ensure_ascii=False), encoding="utf-8")
    return d


def instantane(d):
    """Tout ce que voit l'utilisateur : contenu de la base, photos, réglages."""
    with closing(sqlite3.connect(d.base)) as c:
        base = list(c.iterdump())
        version = c.execute("PRAGMA user_version").fetchone()[0]
    photos = {nom: hashlib.sha256(chemin.read_bytes()).hexdigest() for nom, chemin in lister_photos(d.photos)}
    config = d.config.read_bytes() if d.config.exists() else None
    return {"base": base, "version": version, "photos": photos, "config": config}


def contenu_base(fichier):
    with closing(sqlite3.connect(fichier)) as c:
        return list(c.iterdump())


def nombre_pigeons(fichier):
    with closing(sqlite3.connect(fichier)) as c:
        return c.execute("SELECT count(*) FROM pigeons").fetchone()[0]


def fabriquer_zip(chemin, fichiers, manifeste="auto", reglage=None):
    """Zip « à la main » : fichiers {nom: octets}. manifeste : "auto" (correct),
    None (absent) ou un dict. reglage(nom, ZipInfo) peut modifier une entrée."""
    chemin = Path(chemin)
    if manifeste == "auto":
        manifeste = {"format": FORMAT, "version_format": VERSION_FORMAT, "cree_le": "2026-12-01T10:00:00+01:00",
                     "version_colomb": "4.0.0", "version_base": 1, "pigeons": 0, "photos": 0,
                     "fichiers": {nom: {"taille": len(o), "sha256": hashlib.sha256(o).hexdigest()}
                                  for nom, o in fichiers.items()}}
    with zipfile.ZipFile(chemin, "w") as zf:
        for nom, octets in fichiers.items():
            info = zipfile.ZipInfo(nom, date_time=(2026, 12, 1, 10, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            if reglage:
                reglage(nom, info)
            zf.writestr(info, octets)
        if manifeste is not None:
            zf.writestr(MANIFESTE, json.dumps(manifeste))
    return chemin
