"""Sauvegarde et restauration par l'API, avec le vrai lanceur de Colomb
(mode bureau) dans un autre processus, comme depuis le navigateur."""
import io
import json
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

import archive_colomb
from donnees_essai import contenu_base, creer_donnees, instantane
from restauration import Donnees
from test_lanceur import arreter, attendre_colomb, environnement, lancer, obtenir, port_libre
from test_protection_locale import rejouer
from version_colomb import VERSION

BACKEND = Path(__file__).resolve().parents[1]
ETRANGER = "https://site-quelconque.example"


def appeler(port, methode, chemin, corps=None, origine="colomb", type_contenu=None, delai=120):
    """Requête comme le navigateur : les pages de Colomb envoient leur Origin."""
    if isinstance(corps, bytes):
        donnees = corps
    elif corps is not None:
        donnees, type_contenu = json.dumps(corps).encode("utf-8"), "application/json"
    else:
        donnees = b"" if methode == "POST" else None
    requete = urllib.request.Request(f"http://127.0.0.1:{port}{chemin}", data=donnees, method=methode)
    if type_contenu:
        requete.add_header("Content-Type", type_contenu)
    if origine:
        requete.add_header("Origin", f"http://127.0.0.1:{port}" if origine == "colomb" else origine)
    try:
        with urllib.request.urlopen(requete, timeout=delai) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read()
    except urllib.error.HTTPError as erreur:
        with erreur:
            return erreur.code, {k.lower(): v for k, v in erreur.headers.items()}, erreur.read()


def detail(corps):
    return json.loads(corps)["detail"]


@pytest.fixture
def colomb(tmp_path):
    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    d = Donnees.du_dossier(local / "Colomb")
    creer_donnees(d.dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1)
    port = port_libre()
    processus = lancer(local, port, tmp_path)
    attendre_colomb(port, processus)
    instance = SimpleNamespace(port=port, d=d, processus=processus, local=local, sortie="")
    yield instance
    if processus.poll() is None:
        instance.sortie = arreter(processus)[1]


def telecharger_sauvegarde(port):
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/creer")
    assert statut == 200, corps
    reponse = json.loads(corps)
    statut, entetes, fichier = appeler(port, "GET", f"/api/sauvegarde/telecharger/{reponse['jeton']}")
    assert statut == 200
    return reponse, entetes, fichier


def ajouter_pigeon(port, matricule):
    statut, _, corps = appeler(port, "POST", "/api/pigeons/",
                               {"matricule": matricule, "annee_naissance": 2025, "sexe": "male"})
    assert statut in (200, 201), corps


def matricules(port):
    return sorted(p["matricule"] for p in json.loads(obtenir(port, "/api/pigeons/")[1]))


def test_sauvegarde_puis_restauration_complete(colomb):
    port, d = colomb.port, colomb.d
    avant = instantane(d)

    etat = json.loads(obtenir(port, "/api/sauvegarde/etat")[1])
    assert etat["copie_du_jour"]["statut"] == "faite"
    assert [(c["type"], c["pigeons"], c["etat"]) for c in etat["copies"]] == [("quotidienne", 3, "ok")]

    reponse, entetes, fichier = telecharger_sauvegarde(port)
    assert (reponse["pigeons"], reponse["photos"]) == (3, 3) and reponse["taille"] == len(fichier)
    assert entetes["content-type"] == "application/zip"
    assert "attachment" in entetes["content-disposition"] and reponse["nom"] in entetes["content-disposition"]
    assert zipfile.ZipFile(io.BytesIO(fichier)).testzip() is None
    assert appeler(port, "GET", f"/api/sauvegarde/telecharger/{reponse['jeton']}")[0] == 404   # une seule fois
    time.sleep(0.5)
    assert not list((d.dossier / "temporaire").glob("telechargement-*"))

    # Changements après la sauvegarde
    ajouter_pigeon(port, "BE-2025-777777")
    (d.photos / "ajoutee.jpg").write_bytes(b"photo ajoutee apres la sauvegarde")

    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", fichier, type_contenu="application/zip")
    assert statut == 200, corps
    apercu = json.loads(corps)
    assert (apercu["type"], apercu["pigeons"], apercu["photos"], apercu["migree"]) == ("fichier", 3, 3, False)
    assert apercu["actuelles"] == {"pigeons": 4, "photos": 4} and apercu["version_colomb"] == VERSION

    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": apercu["jeton"], "lang": "nl"})
    assert statut == 200, corps
    resultat = json.loads(corps)
    assert resultat["pigeons"] == 3 and resultat["lang"] == "fr"
    assert "BE-2025-777777" not in matricules(port) and len(matricules(port)) == 3
    statut, _, photo = appeler(port, "GET", "/uploads/Lef%C3%A8vre-p1.jpg", origine=None)
    assert statut == 200 and photo == (d.photos / "Lefèvre-p1.jpg").read_bytes()

    copie = Path(resultat["copie_securite"])
    assert (copie / "uploads" / "ajoutee.jpg").is_file() and len(contenu_base(copie / "colomb.db")) > 0

    code, sortie = arreter(colomb.processus)
    assert code == 0 and "Traceback" not in sortie
    assert instantane(d) == avant
    assert not list((d.dossier / "temporaire").glob("*")) if (d.dossier / "temporaire").exists() else True


def test_restaurer_une_copie_automatique(colomb):
    port, d = colomb.port, colomb.d
    avant = instantane(d)
    ajouter_pigeon(port, "BE-2025-888888")
    (d.photos / "Lefèvre-p1.jpg").unlink()               # photo supprimée depuis la copie
    photos_actuelles = instantane(d)["photos"]

    nom = json.loads(obtenir(port, "/api/sauvegarde/etat")[1])["copies"][0]["nom"]
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier-copie", {"nom": nom})
    assert statut == 200, corps
    apercu = json.loads(corps)
    assert (apercu["type"], apercu["pigeons"], apercu["photos_manquantes"]) == ("copie", 3, 1)
    assert apercu["actuelles"]["pigeons"] == 4

    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": apercu["jeton"]})
    assert statut == 200, corps
    assert len(matricules(port)) == 3

    arreter(colomb.processus)
    apres = instantane(d)
    assert apres["base"] == avant["base"] and apres["config"] == avant["config"]
    assert apres["photos"] == photos_actuelles                # photos actuelles conservées


def test_revenir_a_une_copie_d_avant_restauration_puis_la_supprimer(colomb):
    from test_copies_securite import empreinte
    port, d = colomb.port, colomb.d
    _, _, fichier = telecharger_sauvegarde(port)              # données A : 3 pigeons
    ajouter_pigeon(port, "BE-2025-555555")                   # données C : 4 pigeons
    (d.photos / "ajoutee.jpg").write_bytes(b"photo ajoutee")
    avant_restauration = sorted(matricules(port))
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", fichier, type_contenu="application/zip")
    assert statut == 200, corps
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": json.loads(corps)["jeton"]})
    assert statut == 200 and len(matricules(port)) == 3, corps

    copies = json.loads(obtenir(port, "/api/sauvegarde/etat")[1])["copies_securite"]
    assert [(c["pigeons"], c["photos"], c["reglages"], c["etat"]) for c in copies] == [(4, 4, True, "ok")]
    x = d.sauvegardes / copies[0]["nom"]
    assert copies[0]["taille"] > 0 and x.is_dir()
    empreinte_x = empreinte(x)

    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier-copie-securite", {"nom": x.name})
    assert statut == 200, corps
    apercu = json.loads(corps)
    assert (apercu["type"], apercu["pigeons"], apercu["photos"], apercu["reglages"]) == ("securite", 4, 4, True)
    assert apercu["actuelles"] == {"pigeons": 3, "photos": 3} and apercu["date"].startswith(x.name[19:23])
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": apercu["jeton"]})
    assert statut == 200, corps
    assert sorted(matricules(port)) == avant_restauration and (d.photos / "ajoutee.jpg").is_file()
    assert empreinte(x) == empreinte_x

    noms = [c["nom"] for c in json.loads(obtenir(port, "/api/sauvegarde/etat")[1])["copies_securite"]]
    assert len(noms) == 2 and x.name in noms
    y = next(n for n in noms if n != x.name)
    for nom in ("../Colomb", "colomb.db", "avant-restauration-20260101-000000"):
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/supprimer-copie-securite", {"nom": nom})
        assert statut == 404 and detail(corps)["motif"] == "copie_introuvable", nom
    assert appeler(port, "POST", "/api/sauvegarde/supprimer-copie-securite", {"nom": y},
                   origine=ETRANGER)[0] == 403
    assert appeler(port, "POST", "/api/sauvegarde/supprimer-copie-securite", {"nom": y})[0] == 204
    restantes = [c["nom"] for c in json.loads(obtenir(port, "/api/sauvegarde/etat")[1])["copies_securite"]]
    assert restantes == [x.name] and empreinte(x) == empreinte_x


def test_refus_sans_rien_modifier(colomb):
    port, d = colomb.port, colomb.d
    avant = instantane(d)

    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", b"pas un zip" * 10,
                               type_contenu="application/zip")
    assert statut == 422 and detail(corps)["motif"] == "pas_un_zip" and detail(corps)["rien_modifie"]
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", b"", type_contenu="application/zip")
    assert statut == 422 and detail(corps)["motif"] == "vide"
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": "inconnu"})
    assert statut == 410 and detail(corps)["motif"] == "expiree"
    for nom in ("../colomb.db", "colomb.db", "colomb-20261201-080000-quotidienne.db"):
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier-copie", {"nom": nom})
        assert statut == 404 and detail(corps)["motif"] == "copie_introuvable", nom

    # Une base qui n'est pas celle de Colomb, dans une sauvegarde bien formée
    autre = Path(colomb.local).parent / "etranger.db"
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(autre)) as c, c:
        c.execute("CREATE TABLE clients (id INTEGER)")
    from donnees_essai import fabriquer_zip
    zip_etranger = fabriquer_zip(autre.with_suffix(".zip"), {"colomb.db": autre.read_bytes()})
    statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", zip_etranger.read_bytes(),
                               type_contenu="application/zip")
    assert statut == 422 and detail(corps)["motif"] == "base_pas_colomb"

    arreter(colomb.processus)
    assert instantane(d) == avant
    restes = list((d.dossier / "temporaire").iterdir()) if (d.dossier / "temporaire").exists() else []
    assert restes == []


def test_une_autre_page_ne_peut_ni_sauvegarder_ni_restaurer(colomb):
    port, d = colomb.port, colomb.d
    avant = instantane(d)
    for chemin, corps in (("/api/sauvegarde/creer", None), ("/api/sauvegarde/verifier", b"PK"),
                          ("/api/sauvegarde/verifier-copie", {"nom": "x"}),
                          ("/api/sauvegarde/verifier-copie-securite", {"nom": "x"}),
                          ("/api/sauvegarde/supprimer-copie-securite", {"nom": "x"}),
                          ("/api/sauvegarde/restaurer", {"jeton": "x"}), ("/api/sauvegarde/annuler", {"jeton": "x"})):
        for origine in (ETRANGER, "null", "http://localhost:8080"):
            statut, _, _ = appeler(port, "POST", chemin, corps, origine=origine)
            assert statut == 403, (chemin, origine)
    # Lecture : aucune autre origine n'est autorisée à lire les réponses (CORS)
    for chemin in ("/api/sauvegarde/etat", "/api/pigeons/", "/api/eleveur/"):
        for origine in (ETRANGER, "http://localhost:8080"):
            statut, entetes, _ = appeler(port, "GET", chemin, origine=origine)
            assert statut == 200 and "access-control-allow-origin" not in entetes, (chemin, origine)
    arreter(colomb.processus)
    assert instantane(d) == avant


def test_absent_sous_docker_et_cors_inchange(tmp_path):
    pytest.importorskip("asyncpg", reason="mode Docker : asyncpg n'est pas dans le dossier installable")
    r = rejouer(tmp_path, [
        ("etat", "GET", "/api/sauvegarde/etat", {}, {}),
        ("creer", "POST", "/api/sauvegarde/creer", {"origin": "http://localhost:8080"}, {}),
        ("restaurer", "POST", "/api/sauvegarde/restaurer", {"origin": "http://localhost:8080"},
         {"json": {"jeton": "x"}}),
        ("supprimer", "POST", "/api/sauvegarde/supprimer-copie-securite", {"origin": "http://localhost:8080"},
         {"json": {"nom": "avant-restauration-20260101-000000"}}),
        ("sante", "GET", "/health", {"origin": "http://localhost:8080"}, {}),
    ], mode="docker")
    assert r["etat"]["statut"] == r["creer"]["statut"] == r["restaurer"]["statut"] == 404
    assert r["supprimer"]["statut"] == 404
    assert r["sante"]["entetes"]["access-control-allow-origin"] == "http://localhost:8080"


# --- Pendant la restauration : requêtes en attente, puis processus tué ----------

LANCEUR_ARRETE = r'''
import sys, time
from pathlib import Path
import restauration

etape, signal_arrivee, port = sys.argv[1:4]

def point(e):
    if e == etape:
        Path(signal_arrivee).write_text(e)
        time.sleep(600)              # attend d'être tué
restauration.point_de_controle = point

import colomb_bureau
sys.exit(colomb_bureau.main(["--port", port, "--sans-navigateur"]))
'''


def test_requetes_en_attente_puis_colomb_tue_pendant_la_restauration(tmp_path):
    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    d = Donnees.du_dossier(local / "Colomb")
    creer_donnees(d.dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1)
    avant = instantane(d)
    autres = creer_donnees(tmp_path / "autre", nom="Janssens", pigeons=6, photos=3, lang="nl", graine=2)
    fichier = tmp_path / "Colomb-sauvegarde.zip"
    archive_colomb.creer(autres.base, autres.photos, autres.config, fichier, "4.0.0")

    port, signal_arrivee = port_libre(), tmp_path / "arrivee.txt"
    env = environnement(local)
    env.update(PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8")
    processus = subprocess.Popen([sys.executable, "-c", LANCEUR_ARRETE, "pendant_photos", str(signal_arrivee),
                                  str(port)], cwd=tmp_path, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8")
    try:
        attendre_colomb(port, processus)
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier", fichier.read_bytes(),
                                   type_contenu="application/zip")
        assert statut == 200, corps
        jeton = json.loads(corps)["jeton"]

        reponses = {}
        restaurer = threading.Thread(target=lambda: reponses.setdefault(
            "restaurer", _sans_erreur(appeler, port, "POST", "/api/sauvegarde/restaurer", {"jeton": jeton})))
        restaurer.start()
        limite = time.monotonic() + 60
        while not signal_arrivee.exists():
            assert time.monotonic() < limite and processus.poll() is None
            time.sleep(0.05)

        # Restauration arrêtée au milieu de l'échange des photos : une lecture attend…
        lecture = threading.Thread(target=lambda: reponses.setdefault(
            "lecture", _sans_erreur(obtenir, port, "/api/pigeons/")))
        lecture.start()
        lecture.join(2)
        assert lecture.is_alive() and "lecture" not in reponses
        assert obtenir(port, "/health")[0] == 200            # … Colomb répond toujours au lanceur
    finally:
        processus.kill()                                     # TerminateProcess : aucun nettoyage
        processus.communicate(timeout=30)                    # attend la fin et ferme sa sortie
    assert d.marqueur.exists() and not d.photos.exists()

    port = port_libre()
    colomb = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, colomb)
        assert len(matricules(port)) == 3
    finally:
        code, sortie = arreter(colomb)
    assert code == 0 and "Une restauration de sauvegarde a été interrompue" in sortie, sortie
    assert instantane(d) == avant


def test_colomb_tue_pendant_un_retour_a_une_copie_d_avant_restauration(tmp_path):
    """La copie choisie reste entière ; au démarrage suivant, les données
    d'avant le retour reviennent (par la nouvelle copie de sécurité)."""
    from test_copies_securite import empreinte, restaurer_fichier
    local = tmp_path / "Users" / "Jean-François Lefèvre" / "AppData" / "Local"
    d = Donnees.du_dossier(local / "Colomb")
    creer_donnees(d.dossier, nom="Lefèvre", pigeons=3, photos=2, lang="fr", graine=1)
    autres = creer_donnees(tmp_path / "autre", nom="Janssens", pigeons=6, photos=3, lang="nl", graine=2)
    fichier = tmp_path / "Colomb-sauvegarde.zip"
    archive_colomb.creer(autres.base, autres.photos, autres.config, fichier, "4.0.0")
    x = restaurer_fichier(d, fichier)               # X : 3 pigeons ; données actuelles : 6 pigeons
    avant, empreinte_x = instantane(d), empreinte(x)

    port, signal_arrivee = port_libre(), tmp_path / "arrivee.txt"
    env = environnement(local)
    env.update(PYTHONPATH=str(BACKEND), PYTHONIOENCODING="utf-8")
    processus = subprocess.Popen([sys.executable, "-c", LANCEUR_ARRETE, "pendant_photos", str(signal_arrivee),
                                  str(port)], cwd=tmp_path, env=env, stdout=subprocess.PIPE,
                                 stderr=subprocess.STDOUT, text=True, encoding="utf-8")
    try:
        attendre_colomb(port, processus)
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier-copie-securite", {"nom": x.name})
        assert statut == 200, corps
        jeton = json.loads(corps)["jeton"]
        threading.Thread(target=_sans_erreur, daemon=True,
                         args=(appeler, port, "POST", "/api/sauvegarde/restaurer", {"jeton": jeton})).start()
        limite = time.monotonic() + 60
        while not signal_arrivee.exists():
            assert time.monotonic() < limite and processus.poll() is None
            time.sleep(0.05)
    finally:
        processus.kill()                                     # TerminateProcess : aucun nettoyage
        processus.communicate(timeout=30)                    # attend la fin et ferme sa sortie
    assert d.marqueur.exists() and not d.photos.exists()
    assert empreinte(x) == empreinte_x

    port = port_libre()
    colomb = lancer(local, port, tmp_path)
    try:
        attendre_colomb(port, colomb)
        assert len(matricules(port)) == 6
        # Le retour peut être refait : la copie n'a pas été consommée.
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/verifier-copie-securite", {"nom": x.name})
        assert statut == 200, corps
        statut, _, corps = appeler(port, "POST", "/api/sauvegarde/restaurer", {"jeton": json.loads(corps)["jeton"]})
        assert statut == 200 and len(matricules(port)) == 3, corps
    finally:
        code, sortie = arreter(colomb)
    assert code == 0 and "Une restauration de sauvegarde a été interrompue" in sortie, sortie
    assert empreinte(x) == empreinte_x
    assert instantane(d)["base"] != avant["base"]          # données de X, remises à la fin


def _sans_erreur(fonction, *args, **kwargs):
    try:
        return fonction(*args, **kwargs)
    except OSError as erreur:
        return erreur
