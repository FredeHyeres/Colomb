"""Aucun nom, e-mail ni matricule dans le journal (journal.py), même quand
une erreur de base de données contient ces valeurs.

Une erreur SQLAlchemy recopie les paramètres de la requête (« [parameters:
('Vandermolen', …)] »), PostgreSQL cite la valeur refusée (« Key (matricule)=
(BE-…) »), un pigeon s'affiche avec son matricule (<Pigeon BE-…>), une
conversion ratée cite ce qu'elle n'a pas pu lire. Chaque test vérifie d'abord
que l'erreur contient bien les valeurs, puis qu'elles n'arrivent pas dans le
journal, alors que la trace (fichiers, lignes, type d'erreur) y est toujours.
"""
import json
import os
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from contextlib import closing
from pathlib import Path

import pytest

from donnees_essai import creer_donnees
from test_lanceur import arreter, attendre_colomb, attendre_pret, lancer, port_libre

BACKEND = Path(__file__).resolve().parents[1]

# Données saisies par l'utilisateur, jamais dans le journal.
NOM, PRENOM, VILLE = "Vandermolen", "Gwendoline", "Zoutleeuw"
EMAIL = "gwendoline.vandermolen@exemple-prive.be"
TELEPHONE, LICENCE = "+32 470 12 34 56", "LIC-998877"
MATRICULE = "BE-2026-7654321"
SECRETS = (NOM, PRENOM, VILLE, EMAIL, TELEPHONE, LICENCE, MATRICULE,
           "7654321", "exemple-prive", "998877", "470 12 34")


def contenu_journaux(dossier: Path) -> str:
    """Tous les fichiers du journal (colomb.log, anciens, plantage.log)."""
    return "\n".join(f.read_text(encoding="utf-8", errors="replace")
                     for f in sorted(Path(dossier).glob("*")) if f.is_file())


def aucun_secret(texte: str):
    trouves = [s for s in SECRETS if s.lower() in texte.lower()]
    assert not trouves, f"données personnelles dans le journal : {trouves}"


# ── Avec le vrai Colomb (SQLite) ─────────────────────────────────────────────

# La base refuse le pigeon et la fiche : SQLAlchemy recopie alors les valeurs
# envoyées dans le texte de l'erreur (« [parameters: (…)] »). Message fixe :
# SQLite n'accepte une expression dans RAISE() que depuis la version 3.47.
PIEGES = """
CREATE TRIGGER piege_pigeon BEFORE INSERT ON pigeons
BEGIN SELECT RAISE(ABORT, 'pigeon refusé'); END;
CREATE TRIGGER piege_eleveur BEFORE UPDATE ON eleveur
BEGIN SELECT RAISE(ABORT, 'fiche refusée'); END;
"""
FICHE = {"nom": NOM, "prenom": PRENOM, "ville": VILLE, "email": EMAIL, "telephone": TELEPHONE,
         "numero_licence": LICENCE}


def envoyer_json(port, methode, chemin, corps):
    requete = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}", method=methode,
                                     data=json.dumps(corps).encode("utf-8"),
                                     headers={"Content-Type": "application/json",
                                              "Origin": f"http://127.0.0.1:{port}"})
    try:
        with urllib.request.urlopen(requete, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as erreur:
        with erreur:
            return erreur.code


def test_erreurs_de_base_dans_les_requetes(tmp_path):
    local = tmp_path / "local"
    donnees = local / "Colomb"
    creer_donnees(donnees, nom="Essai", pigeons=1, photos=0)
    base = donnees / "colomb.db"
    with closing(sqlite3.connect(base)) as c:
        c.executescript(PIEGES)

    # Les erreurs contiennent bien les valeurs (message de la base et
    # paramètres recopiés par SQLAlchemy).
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import IntegrityError
    moteur = create_engine(f"sqlite:///{base}")
    with pytest.raises(IntegrityError) as insertion, moteur.begin() as connexion:
        connexion.execute(text("INSERT INTO pigeons (id, date_creation, matricule, annee_naissance, sexe, statut,"
                               " titre_propriete) VALUES ('x', '2026-01-01', :m, 2025, 'male', 'actif', 1)"),
                          {"m": MATRICULE})
    with pytest.raises(IntegrityError) as modification, moteur.begin() as connexion:
        connexion.execute(text("UPDATE eleveur SET nom = :nom, email = :email, numero_licence = :licence,"
                               " telephone = :tel"),
                          {"nom": NOM, "email": EMAIL, "licence": LICENCE, "tel": TELEPHONE})
    moteur.dispose()
    assert MATRICULE in str(insertion.value)
    assert all(v in str(modification.value) for v in (NOM, EMAIL, LICENCE, TELEPHONE))

    port = port_libre()
    processus = lancer(local, port, BACKEND)
    try:
        attendre_colomb(port, processus)
        attendre_pret(local)
        assert envoyer_json(port, "POST", "/api/pigeons/",
                            {"matricule": MATRICULE, "annee_naissance": 2025, "sexe": "male"}) == 500
        assert envoyer_json(port, "PUT", "/api/eleveur/", FICHE) == 500
    finally:
        code, console = arreter(processus)
    assert code == 0, console
    aucun_secret(console)                                  # fenêtre de Colomb.bat non plus

    journal = contenu_journaux(donnees / "journaux")
    aucun_secret(journal)
    # Toujours utile : quelle requête, quelle erreur, où dans le code.
    assert "Erreur interne sur POST /api/pigeons/ (IntegrityError)" in journal
    assert "Erreur interne sur PUT /api/eleveur/ (IntegrityError)" in journal
    assert "Traceback" in journal and "sqlalchemy.exc.IntegrityError" in journal
    assert "sqlite3.IntegrityError" in journal and "SQLITE_CONSTRAINT_TRIGGER" in journal
    assert "pigeons.py" in journal and "eleveur.py" in journal


# ── Tous les chemins par lesquels une erreur arrive au journal ──────────────

ESSAI = r'''
import io, json, logging, os, sys, threading, warnings
from pathlib import Path

NOM, EMAIL, MATRICULE, TELEPHONE = json.loads(sys.argv[2])
dossier = Path(sys.argv[1])

# Un autre gestionnaire, appelé avant celui du journal, met la trace en forme
# (et la garde en cache dans l'enregistrement) : le journal la refait.
autre = io.StringIO()
avant = logging.StreamHandler(autre)
avant.setFormatter(logging.Formatter("%(message)s"))
logging.getLogger().addHandler(avant)

import journal
journal.configurer(dossier, console=False)
log = logging.getLogger("colomb.essai")
preuves = {}

def noter(nom, exc):
    preuves[nom] = str(exc)

# 1. Erreur SQLAlchemy (SQLite) avec ses paramètres
from sqlalchemy import create_engine, text
from sqlalchemy.exc import IntegrityError
moteur = create_engine("sqlite://")
with moteur.begin() as c:
    c.execute(text("CREATE TABLE eleveur (nom TEXT, email TEXT CHECK (email NOT LIKE '%@%'))"))
try:
    with moteur.begin() as c:
        c.execute(text("INSERT INTO eleveur VALUES (:n, :e)"), {"n": NOM, "e": EMAIL})
except IntegrityError as exc:
    noter("sqlalchemy", exc)
    erreur_base = exc
    log.error("Échec d'enregistrement", exc_info=True)
    log.warning("Échec : %s", exc)                          # l'erreur en paramètre du message
    log.error(exc)                                          # l'erreur comme message
    log.error("Échec : %(erreur)s", {"erreur": exc})

# 2. Erreurs qui citent la valeur
for nom, action in (("int", lambda: int(MATRICULE)),
                    ("cle", lambda: {}[NOM]),
                    ("valeur", lambda: (_ for _ in ()).throw(ValueError(f"adresse {EMAIL}")))):
    try:
        action()
    except Exception as exc:
        noter(nom, exc)
        log.exception("Erreur %s", nom)

# 3. Validation pydantic (la valeur reçue est recopiée)
from pydantic import BaseModel
class Fiche(BaseModel):
    annee: int
try:
    Fiche(annee=MATRICULE)
except Exception as exc:
    noter("pydantic", exc)
    log.error("Fiche refusée", exc_info=True)

# 4. Objet SQLAlchemy affiché avec son matricule (<Pigeon BE-…>)
import models
from sqlalchemy.orm.exc import DetachedInstanceError
pigeon = models.Pigeon(matricule=MATRICULE)
try:
    raise DetachedInstanceError(f"Instance {pigeon!r} is not bound to a Session")
except DetachedInstanceError as exc:
    noter("repr", exc)
    log.error("Pigeon détaché", exc_info=True)

# 5. Erreurs enchaînées et groupe d'erreurs
try:
    try:
        raise erreur_base
    except IntegrityError as exc:
        raise RuntimeError(f"reprise impossible pour {NOM}") from exc
except RuntimeError as exc:
    log.error("Erreurs enchaînées", exc_info=True)
try:
    raise ExceptionGroup("plusieurs", [ValueError(EMAIL), erreur_base])
except ExceptionGroup:
    log.error("Groupe d'erreurs", exc_info=True)

# 6. Restauration refusée : détail (texte d'une erreur de base) non recopié
import restauration
from routers.sauvegarde import _refus
try:
    try:
        raise erreur_base
    except IntegrityError as exc:
        raise restauration.SauvegardeRefusee("migration", detail=str(exc)[:300]) from exc
except restauration.SauvegardeRefusee as refus:
    noter("refus", refus.params["detail"])
    _refus(refus)

# 7. Fil d'exécution et erreur non gérée
def fil():
    raise ValueError(f"téléphone {TELEPHONE}")
f = threading.Thread(target=fil, name="essai"); f.start(); f.join()
try:
    raise LookupError(f"pigeon {MATRICULE}")
except LookupError:
    sys.excepthook(*sys.exc_info())

# 8. Avertissements : message masqué, sauf obsolescence (parle du code)
warnings.simplefilter("always")
warnings.warn(f"valeur inattendue {EMAIL}", UserWarning)
warnings.warn("fonction obsolète, utiliser la nouvelle", DeprecationWarning)

# 9. Erreur système : code et nom du fichier gardés
try:
    open(dossier / "absent.txt")
except OSError:
    log.error("Fichier absent", exc_info=True)

# 10. PostgreSQL (conteneur de test) : « Key (matricule)=(…) already exists »
url = os.environ.get("COLOMB_TEST_PG_URL")
if url:
    import asyncio
    from sqlalchemy.ext.asyncio import create_async_engine
    async def pg():
        moteur_pg = create_async_engine(url)
        try:
            async with moteur_pg.connect() as c:
                await c.execute(text("CREATE TEMP TABLE essai_journal (matricule TEXT UNIQUE, nom TEXT)"))
                await c.execute(text("INSERT INTO essai_journal VALUES (:m, :n)"), {"m": MATRICULE, "n": NOM})
                try:
                    await c.execute(text("INSERT INTO essai_journal VALUES (:m, :n)"), {"m": MATRICULE, "n": NOM})
                except IntegrityError as exc:
                    noter("postgresql", exc)
                    # asyncpg : « DETAIL: Key (matricule)=(…) » dans un attribut de l'erreur.
                    details, e = [], exc
                    while e is not None:
                        details.append(str(getattr(e, "detail", "") or ""))
                        e = e.__cause__ or getattr(e, "orig", None)
                    noter("postgresql_detail", " ".join(details))
                    log.error("Doublon PostgreSQL", exc_info=True)
        finally:
            await moteur_pg.dispose()
    asyncio.run(pg())

journal.fermer()
print("RESULTAT=" + json.dumps({"preuves": preuves, "autre": autre.getvalue()}))
'''


def test_tous_les_chemins_vers_le_journal(tmp_path):
    env = {k: v for k, v in os.environ.items() if not k.startswith("COLOMB_") or k == "COLOMB_TEST_PG_URL"}
    env.update(COLOMB_MODE="bureau", COLOMB_DATA_DIR=str(tmp_path / "donnees"), PYTHONIOENCODING="utf-8")
    dossier = tmp_path / "donnees"
    dossier.mkdir()
    sortie = subprocess.run([sys.executable, "-c", ESSAI, str(dossier), json.dumps([NOM, EMAIL, MATRICULE, TELEPHONE])],
                            cwd=BACKEND, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120)
    ligne = [l for l in sortie.stdout.splitlines() if l.startswith("RESULTAT=")]
    assert ligne, sortie.stdout + sortie.stderr
    resultat = json.loads(ligne[0][len("RESULTAT="):])
    preuves = resultat["preuves"]

    # Les erreurs contiennent bien les valeurs…
    assert NOM in preuves["sqlalchemy"] and EMAIL in preuves["sqlalchemy"]
    assert MATRICULE in preuves["int"] and NOM in preuves["cle"] and EMAIL in preuves["valeur"]
    assert MATRICULE in preuves["pydantic"] and MATRICULE in preuves["repr"] and NOM in preuves["refus"]
    # … comme dans ce que produit un journal ordinaire.
    assert NOM in resultat["autre"] and EMAIL in resultat["autre"]
    if os.environ.get("COLOMB_TEST_PG_URL"):
        assert MATRICULE in preuves["postgresql"] and NOM in preuves["postgresql"]
        assert f"(matricule)=({MATRICULE})" in preuves["postgresql_detail"]

    journal = contenu_journaux(dossier / "journaux")
    aucun_secret(journal)
    # La trace reste utile : types d'erreur, codes, fichiers et lignes.
    for attendu in ("Échec d'enregistrement", "sqlalchemy.exc.IntegrityError", "SQLITE_CONSTRAINT_CHECK",
                    "Échec : sqlalchemy.exc.IntegrityError", "Erreur int", "ValueError", "KeyError",
                    "pydantic_core._pydantic_core.ValidationError", "DetachedInstanceError",
                    "Erreurs enchaînées", "RuntimeError", "Groupe d'erreurs", "ExceptionGroup",
                    "Refus ou échec (migration, 422) : sqlalchemy.exc.IntegrityError",
                    "Erreur non gérée dans le fil essai", "Erreur non gérée", "LookupError",
                    "UserWarning (message masqué)", "fonction obsolète, utiliser la nouvelle",
                    "FileNotFoundError: [Errno 2]", "(absent.txt)", "Traceback (most recent call last)",
                    'File "<string>", line'):
        assert attendu in journal, attendu
    if os.environ.get("COLOMB_TEST_PG_URL"):
        assert "Doublon PostgreSQL" in journal and "UniqueViolationError" in journal and "23505" in journal
