"""Fabrication par GitHub Actions (.github/workflows/colomb.yml) : droits,
actions figées, déclencheurs, et le script du brouillon de version
(installateur/brouillon.sh), dont les refus ne peuvent pas être essayés chez
GitHub avant une vraie étiquette.
"""
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
DEPOT = BACKEND.parent
WORKFLOW = DEPOT / ".github" / "workflows" / "colomb.yml"
OUTILS = DEPOT / ".github" / "actions" / "outils-windows" / "action.yml"
BROUILLON = DEPOT / "installateur" / "brouillon.sh"
pytestmark = pytest.mark.skipif(not WORKFLOW.is_file(), reason=".github/ absent (conteneur, dossier installé)")

# Actions externes autorisées : celles de GitHub, et elles seules.
ACTIONS_AUTORISEES = {"actions/checkout", "actions/upload-artifact", "actions/download-artifact", "actions/attest"}


def lire(fichier):
    yaml = pytest.importorskip("yaml")
    return yaml.safe_load(fichier.read_text(encoding="utf-8"))


def etapes(workflow):
    for nom, tache in workflow["jobs"].items():
        for etape in tache.get("steps", []):
            yield nom, etape


def test_actions_externes_figees_par_empreinte():
    texte = WORKFLOW.read_text(encoding="utf-8")
    utilisees = re.findall(r"^\s*(?:-\s+)?uses:\s*(\S+)(.*)$", texte, re.M)
    assert utilisees
    for action, reste in utilisees:
        if action.startswith("./"):
            continue                                     # action du dépôt lui-même
        nom, _, version = action.partition("@")
        assert nom in ACTIONS_AUTORISEES, nom
        assert re.fullmatch(r"[0-9a-f]{40}", version), f"{action} : pas figée par une empreinte de commit"
        assert re.fullmatch(r"\s*# v\d+\.\d+\.\d+", reste), f"{action} : version en commentaire attendue"
    # Une même action : partout la même empreinte.
    empreintes = {}
    for action, _ in utilisees:
        nom, _, version = action.partition("@")
        assert empreintes.setdefault(nom, version) == version, nom
    assert "uses:" not in OUTILS.read_text(encoding="utf-8")   # l'action locale n'en appelle aucune


def test_droits_en_lecture_seule_sauf_le_brouillon():
    workflow = lire(WORKFLOW)
    assert workflow["permissions"] == {"contents": "read"}
    for nom, tache in workflow["jobs"].items():
        if nom == "brouillon":
            assert tache["permissions"] == {"contents": "write", "id-token": "write",
                                            "attestations": "write", "artifact-metadata": "write"}
        else:
            assert "permissions" not in tache, nom
    texte = WORKFLOW.read_text(encoding="utf-8")
    assert "pull_request_target" not in texte and "secrets." not in texte
    assert "workflow_dispatch" not in texte


def test_declencheurs_machines_et_annulation():
    workflow = lire(WORKFLOW)
    declencheurs = workflow.get("on", workflow.get(True))         # « on » lu comme True par YAML 1.1
    assert declencheurs == {"pull_request": {"branches": ["main"]},
                            "push": {"branches": ["main"], "tags": ["v*.*.*"]}}
    for nom, tache in workflow["jobs"].items():
        assert tache["runs-on"] in ("ubuntu-26.04", "windows-2025"), nom     # jamais « -latest »
        assert tache.get("timeout-minutes"), nom
    # Annulation automatique : seulement pour les pull requests, jamais pour
    # main ni pour une étiquette (un groupe par exécution).
    concurrence = workflow["concurrency"]
    assert concurrence["cancel-in-progress"] == "${{ github.event_name == 'pull_request' }}"
    assert "github.run_id" in concurrence["group"] and "pull_request.number" in concurrence["group"]


def test_extraction_sans_jeton_ni_conversion_et_historique_complet():
    workflow = lire(WORKFLOW)
    for nom, tache in workflow["jobs"].items():
        commandes = [e.get("run", "") for e in tache["steps"]]
        extraction = next(i for i, e in enumerate(tache["steps"]) if e.get("uses", "").startswith("actions/checkout@"))
        assert tache["steps"][extraction]["with"]["persist-credentials"] is False, nom
        if tache["runs-on"].startswith("windows"):
            # Git de Windows convertirait les fins de ligne : désactivé avant l'extraction.
            assert "git config --global core.autocrlf false" in commandes[:extraction], nom
        if nom in ("etiquette", "brouillon", "brouillon-a-blanc"):
            assert tache["steps"][extraction]["with"]["fetch-depth"] == 0, nom
    construction = next(e["run"] for _, e in etapes(workflow) if "construire.py" in e.get("run", ""))
    assert "--identique-au-depot" in construction and "--installateur" in construction and "--essai" in construction
    assert any("essayer_installateur.py" in e.get("run", "") for _, e in etapes(workflow))


def test_installateurs_d_essai_reconnaissables_et_gardes_7_jours():
    workflow = lire(WORKFLOW)
    tache = workflow["jobs"]["installateur"]
    nom = next(e["run"] for e in tache["steps"] if e.get("id") == "nom")
    assert '-essai-$($env:COMMIT.Substring(0, 7))' in nom and "refs/tags/*" in nom
    depot = next(e for e in tache["steps"] if e.get("uses", "").startswith("actions/upload-artifact@")
                 and e.get("if") is None)
    assert depot["with"]["retention-days"] == 7 and depot["with"]["name"] == "${{ steps.nom.outputs.nom }}"
    assert workflow["env"]["COMMIT"] == "${{ github.event.pull_request.head.sha || github.sha }}"


def test_mini_installateur_essaye_dans_la_suite_du_mode_bureau():
    """Le test qui compile un mini-installateur (test_installateur.py) n'est
    pas sauté chez GitHub : Inno Setup installé, et son absence est une erreur."""
    tache = lire(WORKFLOW)["jobs"]["bureau"]
    outils = next(e for e in tache["steps"] if e.get("uses") == "./.github/actions/outils-windows")
    assert outils["with"]["inno-setup"] == "true"
    suite = next(e for e in tache["steps"] if "pytest" in e.get("run", ""))
    assert suite["env"]["COLOMB_ISCC_OBLIGATOIRE"] == "1"
    assert "COLOMB_ISCC_OBLIGATOIRE" in (BACKEND / "tests" / "test_installateur.py").read_text(encoding="utf-8")


def test_outils_meme_version_que_la_construction():
    import importlib.util
    spec = importlib.util.spec_from_file_location("construire", DEPOT / "installateur" / "construire.py")
    construire = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(construire)
    outils = lire(OUTILS)
    python, inno = (e["env"] for e in outils["runs"]["steps"])
    assert python["PYTHON_VERSION"] == construire.PYTHON_VERSION
    assert re.fullmatch(r"[0-9a-f]{64}", python["PYTHON_SHA256"])
    assert inno["INNO_SETUP_VERSION"] == construire.INNO_SETUP_VERSION
    assert inno["INNO_SETUP_SHA256"] in (DEPOT / "installateur" / "LISEZMOI.md").read_text(encoding="utf-8")


# ── installateur/brouillon.sh ────────────────────────────────────────────────

def bash():
    """bash de Git pour Windows (pas celui de WSL), ou celui de Linux."""
    if sys.platform != "win32":
        return shutil.which("bash")
    git = shutil.which("git")
    if not git:
        return None
    # git.exe est dans <Git>\cmd, <Git>\bin ou <Git>\mingw64\bin.
    for racine in list(Path(git).resolve().parents)[:3]:
        for candidat in (racine / "bin" / "bash.exe", racine / "usr" / "bin" / "bash.exe"):
            if candidat.is_file():
                return str(candidat)
    return None


NOTES_ESSAI = "# Colomb 1.2.3 — notes de version\n\nNouveauté d'essai : les pigeons volent.\n"


@pytest.fixture
def depot_essai(tmp_path):
    """Petit dépôt git : backend/VERSION 1.2.3 et ses notes de version, un
    commit dans main (refs/remotes/origin/main), un commit hors de main ; un
    faux « gh » qui liste les versions GitHub de VERSIONS_GITHUB et garde les
    notes d'un « gh release create » dans NOTES_RECUES."""
    executable = bash()
    if not executable or not shutil.which("git"):
        pytest.skip("bash ou git absent")
    depot = tmp_path / "depot"
    (depot / "backend").mkdir(parents=True)
    (depot / "installateur").mkdir()
    shutil.copy2(BROUILLON, depot / "installateur" / "brouillon.sh")
    (depot / "backend" / "VERSION").write_text("1.2.3\n", encoding="utf-8")
    (depot / "notes-de-version").mkdir()
    (depot / "notes-de-version" / "1.2.3.md").write_text(NOTES_ESSAI, encoding="utf-8", newline="\n")

    def git(*args):
        return subprocess.run(["git", "-c", "user.name=Essai", "-c", "user.email=essai@example.invalid",
                               "-c", "commit.gpgsign=false", *args], cwd=depot, check=True,
                              capture_output=True, text=True).stdout.strip()

    git("init", "-q", "-b", "main")
    git("add", ".")
    git("commit", "-q", "-m", "dans main")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    faux = tmp_path / "faux"
    faux.mkdir()
    (faux / "gh").write_text(
        '#!/usr/bin/env bash\n'
        'if [[ $1 == release && $2 == create ]]; then\n'
        '    while [[ $# -gt 0 ]]; do [[ $1 == --notes-file ]] && cp "$2" "$NOTES_RECUES"; shift; done\n'
        '    exit 0\n'
        'fi\n'
        'printf "%s\\n" $VERSIONS_GITHUB\n', encoding="utf-8", newline="\n")
    (faux / "gh").chmod(0o755)

    def lancer(*args, versions="", dans=depot):
        env = dict(os.environ, VERSIONS_GITHUB=versions, GITHUB_REPOSITORY="essai/colomb",
                   NOTES_RECUES=str(tmp_path / "notes-recues.md"),
                   PATH=str(faux) + os.pathsep + os.environ.get("PATH", ""))
        return subprocess.run([executable, "installateur/brouillon.sh", *args], cwd=dans, env=env,
                              capture_output=True, text=True, encoding="utf-8")

    return depot, git, lancer


def test_brouillon_accepte_une_etiquette_conforme(depot_essai):
    _, _, lancer = depot_essai
    resultat = lancer("verifier", "v1.2.3", versions="v1.2.2 v1.0.0")
    assert resultat.returncode == 0, resultat.stderr
    assert "✓ commit" in resultat.stdout and "✓ aucune version GitHub pour v1.2.3" in resultat.stdout


@pytest.mark.parametrize("etiquette, motif", [
    ("v1.2", "forme attendue est vX.Y.Z"),
    ("1.2.3", "forme attendue est vX.Y.Z"),
    ("v1.2.3-essai", "forme attendue est vX.Y.Z"),
    ("v1.2.4", "backend/VERSION indique 1.2.3"),
])
def test_brouillon_refuse_une_etiquette_qui_ne_correspond_pas(depot_essai, etiquette, motif):
    _, _, lancer = depot_essai
    resultat = lancer("verifier", etiquette)
    assert resultat.returncode != 0 and motif in resultat.stderr, resultat.stderr


def test_brouillon_refuse_un_commit_hors_de_main_ou_une_version_existante(depot_essai):
    depot, git, lancer = depot_essai
    resultat = lancer("verifier", "v1.2.3", versions="v1.2.3")
    assert resultat.returncode != 0 and "existe déjà pour v1.2.3" in resultat.stderr
    (depot / "autre.txt").write_text("hors de main\n", encoding="utf-8")
    git("add", ".")
    git("commit", "-q", "-m", "hors de main")
    resultat = lancer("verifier", "v1.2.3")
    assert resultat.returncode != 0 and "n'est pas dans main" in resultat.stderr, resultat.stderr
    # À blanc (pull request) : affiché, pas refusé.
    resultat = lancer("a-blanc", "livraison", versions="v1.2.3")
    assert "(à blanc) commit" in resultat.stdout and "(à blanc) une version GitHub existe déjà" in resultat.stdout


def test_brouillon_refuse_un_historique_incomplet(depot_essai, tmp_path):
    depot, git, lancer = depot_essai
    git("commit", "-q", "--allow-empty", "-m", "suivant")
    superficiel = tmp_path / "superficiel"           # extraction superficielle, comme fetch-depth: 1
    subprocess.run(["git", "clone", "-q", "--depth", "1", depot.as_uri(), str(superficiel)], check=True,
                   capture_output=True)
    resultat = lancer("verifier", "v1.2.3", dans=superficiel)
    assert resultat.returncode != 0 and "Historique incomplet" in resultat.stderr, resultat.stderr


def test_brouillon_a_blanc_verifie_l_installateur_et_prepare_les_notes(depot_essai):
    depot, _, lancer = depot_essai
    livraison = depot / "livraison"
    livraison.mkdir()
    exe = livraison / "Colomb-Setup-1.2.3-essai-abcdef0.exe"
    exe.write_bytes(b"MZ essai")
    import hashlib
    empreinte = hashlib.sha256(exe.read_bytes()).hexdigest()
    (livraison / (exe.name + ".sha256")).write_bytes(f"{empreinte}  {exe.name}\n".encode())
    resultat = lancer("a-blanc", "livraison")
    assert resultat.returncode == 0, resultat.stderr
    assert empreinte in resultat.stdout and "gh attestation verify" in resultat.stdout
    assert "rien n'est envoyé" in resultat.stdout
    # Notes écrites à la main reprises, sans leur titre, avant le bloc technique.
    assert "Nouveauté d'essai : les pigeons volent." in resultat.stdout
    assert "# Colomb 1.2.3 — notes de version" not in resultat.stdout
    assert resultat.stdout.index("les pigeons volent") < resultat.stdout.index("## 💻 Installateur Windows")
    # Empreinte fausse : refus.
    (livraison / (exe.name + ".sha256")).write_bytes(f"{'0' * 64}  {exe.name}\n".encode())
    resultat = lancer("a-blanc", "livraison")
    assert resultat.returncode != 0 and "incorrecte" in resultat.stderr


def installateur_essai(depot, nom):
    import hashlib
    livraison = depot / "livraison"
    livraison.mkdir(exist_ok=True)
    exe = livraison / nom
    exe.write_bytes(b"MZ essai")
    (livraison / (nom + ".sha256")).write_bytes(f"{hashlib.sha256(b'MZ essai').hexdigest()}  {nom}\n".encode())
    return exe


def test_brouillon_reprend_les_notes_de_version(depot_essai, tmp_path):
    depot, _, lancer = depot_essai
    installateur_essai(depot, "Colomb-Setup-1.2.3.exe")
    resultat = lancer("creer", "v1.2.3", "livraison")
    assert resultat.returncode == 0, resultat.stderr
    recues = (tmp_path / "notes-recues.md").read_text(encoding="utf-8")
    assert recues.startswith("Nouveauté d'essai : les pigeons volent.\n")
    assert "## 💻 Installateur Windows" in recues and "Colomb-Setup-1.2.3.exe" in recues


@pytest.mark.parametrize("contenu", [None, ""])
def test_brouillon_refuse_sans_notes_de_version(depot_essai, tmp_path, contenu):
    depot, git, lancer = depot_essai
    notes = depot / "notes-de-version" / "1.2.3.md"
    if contenu is None:
        notes.unlink()
    else:
        notes.write_text(contenu, encoding="utf-8")
    git("add", "-A")
    git("commit", "-q", "-m", "sans notes")
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    installateur_essai(depot, "Colomb-Setup-1.2.3.exe")
    for args in (("creer", "v1.2.3", "livraison"), ("a-blanc", "livraison")):
        resultat = lancer(*args)
        assert resultat.returncode != 0, args
        assert "Notes de version absentes ou vides : notes-de-version/1.2.3.md" in resultat.stderr, resultat.stderr
    assert not (tmp_path / "notes-recues.md").exists()       # rien n'a été envoyé


def test_notes_de_la_version_du_depot():
    """Les notes de la version de backend/VERSION existent, en français avec un
    résumé en néerlandais et en anglais, et disent la licence et le passage
    depuis Docker."""
    version = (BACKEND / "VERSION").read_text(encoding="utf-8").strip()
    notes = DEPOT / "notes-de-version" / f"{version}.md"
    assert notes.is_file(), notes
    texte = notes.read_text(encoding="utf-8")
    assert texte.startswith(f"# Colomb {version} — notes de version\n")
    for attendu in ("## Samenvatting (Nederlands)", "## Summary (English)", "GNU AGPL",
                    "Vous utilisez déjà Colomb avec Docker", "contact@colombier-et-basse-cour.fr"):
        assert attendu in texte, attendu
