"""Dossier installable (installateur/) : mêmes versions partout, tout figé
avec empreintes, rien de ce qui ne sert qu'à Docker ou aux tests chez
l'utilisateur. La construction elle-même : installateur/construire.py
(--essai lance toute la suite avec le Python embarqué).
"""
import ast
import importlib.util
import re
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
DEPOT = BACKEND.parent
INSTALLATEUR = DEPOT / "installateur"
pytestmark = pytest.mark.skipif(not INSTALLATEUR.is_dir(), reason="dossier installateur/ absent (conteneur, dossier installé)")

PIN = re.compile(r"^(?P<nom>[A-Za-z0-9_.-]+)(\[[^\]]+\])?==(?P<version>\S+)")
VERROU = re.compile(r"^(?P<nom>[a-z0-9-]+)==(?P<version>\S+) --hash=sha256:[0-9a-f]{64}$")
JAMAIS_CHEZ_L_UTILISATEUR = {"asyncpg", "psycopg2", "psycopg2-binary", "alembic", "pytest", "httpx", "httpx2"}


def normaliser(nom):
    return re.sub(r"[-_.]+", "-", nom).lower()


def versions(fichier, motif=PIN):
    resultat = {}
    for ligne in Path(fichier).read_text(encoding="utf-8").splitlines():
        ligne = ligne.split("#")[0].strip() if motif is PIN else ligne.strip()
        if not ligne or ligne.startswith("#"):
            continue
        m = motif.match(ligne)
        assert m, f"{Path(fichier).name} : ligne inattendue « {ligne} »"
        resultat[normaliser(m["nom"])] = m["version"]
    return resultat


def test_memes_versions_que_requirements():
    developpement = versions(BACKEND / "requirements.txt")
    for entree in ("dependances-bureau.in", "dependances-essai.in"):
        for nom, version in versions(INSTALLATEUR / entree).items():
            assert developpement.get(nom) == version, (entree, nom, version, developpement.get(nom))


def test_tout_est_fige_avec_empreintes():
    bureau = versions(INSTALLATEUR / "dependances-bureau.txt", VERROU)
    essai = versions(INSTALLATEUR / "dependances-essai.txt", VERROU)
    for entree, verrou in (("dependances-bureau.in", bureau), ("dependances-essai.in", essai)):
        for nom, version in versions(INSTALLATEUR / entree).items():
            assert verrou.get(nom) == version, (entree, nom)
    assert not set(bureau) & set(essai)                       # les tests ne remplacent rien
    assert not set(bureau) & JAMAIS_CHEZ_L_UTILISATEUR
    assert {"pytest", "httpx2"} <= set(essai)


def test_meme_python_partout():
    construire = (INSTALLATEUR / "construire.py").read_text(encoding="utf-8")
    version = re.search(r'^PYTHON_VERSION = "(\d+\.\d+\.\d+)"$', construire, re.M)[1]
    assert re.search(r'^PYTHON_SHA256 = "[0-9a-f]{64}"$', construire, re.M)
    dockerfile = next(BACKEND.glob("[Dd]ockerfile")).read_text(encoding="utf-8")
    assert f"FROM python:{version}-slim" in dockerfile
    assert f"Python {version}" in (BACKEND / "requirements.txt").read_text(encoding="utf-8")
    mineure = ".".join(version.split(".")[:2])
    assert f'"--python-version", "{mineure}"' in construire
    assert f'"--python-version", "{mineure}"' in (INSTALLATEUR / "figer.py").read_text(encoding="utf-8")
    assert f"py -{mineure} -m venv .venv" in (DEPOT / "README.md").read_text(encoding="utf-8")


def test_rien_de_docker_ni_des_tests_dans_le_dossier():
    construire = (INSTALLATEUR / "construire.py").read_text(encoding="utf-8")
    for exclu in ("backend/tests/", "backend/alembic/", "backend/uploads/", "backend/requirements.txt", "backend/.env"):
        assert f'"{exclu}"' in construire
    # Chemins du Python embarqué : les siens seulement, sans « import site »
    # (qui ajouterait les paquets « pip install --user » de l'utilisateur).
    assert '"python314.zip\\n.\\n..\\\\backend\\nLib\\\\site-packages\\n"' in construire
    assert "import site" not in construire.split("python314._pth")[1].split("\n")[0]


def charger_construire():
    spec = importlib.util.spec_from_file_location("construire", INSTALLATEUR / "construire.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def noms_importes(fichier):
    """Modules importés par un fichier, et chaînes qui ressemblent à un nom
    de module (imports dynamiques : importlib, SEED_MODULES…)."""
    noms = set()
    for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(noeud, ast.Import):
            noms |= {a.name.split(".")[0] for a in noeud.names}
        elif isinstance(noeud, ast.ImportFrom) and noeud.module and noeud.level == 0:
            noms.add(noeud.module.split(".")[0])
        elif isinstance(noeud, ast.Constant) and isinstance(noeud.value, str):
            noms.add(noeud.value)
    return noms


def test_scripts_retires_que_rien_n_importe():
    """Les scripts ponctuels retirés du dossier installable : aucun module qui y
    reste ne les importe, même par leur nom en chaîne."""
    exclus = charger_construire().EXCLUS
    retires = {Path(e).stem for e in exclus if e.startswith("backend/") and e.endswith(".py")}
    assert {"seed", "seed_sport", "seed_nutrition", "seed_nutrition_v2", "verify_seed", "check_structure",
            "migrate_ingredient_nutrition", "migrate_plan_days_to_text"} <= retires
    for fichier in BACKEND.rglob("*.py"):
        relatif = fichier.relative_to(DEPOT).as_posix()
        if "__pycache__" in fichier.parts or relatif.startswith(exclus):
            continue
        assert not noms_importes(fichier) & retires, relatif
    for indispensable in ("colomb_bureau.py", "main.py", "seed_outils.py", "seed_fr.py", "migrate_statut_ancetre.py"):
        assert not f"backend/{indispensable}".startswith(exclus), indispensable


# ── DLL demandées par les .pyd, .dll et .exe (PC neuf) ───────────────────────

def fabriquer_pe(chemin, importations=(), differees=(), machine=0x8664, ancien_format=False):
    """Petit fichier PE 64 bits (en-têtes, une section) avec une table
    d'importation et une table d'importation différée, pour le lecteur de
    construire.py. ancien_format : nom de DLL différée donné en adresse
    virtuelle (ImageBase + RVA) plutôt qu'en RVA."""
    import struct
    base, rva_section, brut, taille = 0x10000000, 0x1000, 0x200, 0x400
    section = bytearray(taille)
    suivant = 0x200

    def nom(texte):
        nonlocal suivant
        position = suivant
        section[position:position + len(texte) + 1] = texte.encode("ascii") + b"\0"
        suivant += len(texte) + 1
        return rva_section + position

    for i, dll in enumerate(importations):
        struct.pack_into("<5I", section, 20 * i, 0, 0, 0, nom(dll), 0)
    for i, dll in enumerate(differees):
        rva = nom(dll)
        struct.pack_into("<8I", section, 0x100 + 32 * i, 0 if ancien_format else 1,
                         base + rva if ancien_format else rva, 0, 0, 0, 0, 0, 0)
    entetes = bytearray(brut)
    entetes[0:2] = b"MZ"
    struct.pack_into("<I", entetes, 0x3C, 0x80)
    entetes[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<HHIIIHH", entetes, 0x84, machine, 1, 0, 0, 0, 240, 0x2022)
    optionnel = 0x98
    struct.pack_into("<H", entetes, optionnel, 0x20B)
    struct.pack_into("<Q", entetes, optionnel + 24, base)
    struct.pack_into("<I", entetes, optionnel + 108, 16)
    if importations:
        struct.pack_into("<II", entetes, optionnel + 112 + 8 * 1, rva_section, 20 * (len(importations) + 1))
    if differees:
        struct.pack_into("<II", entetes, optionnel + 112 + 8 * 13, rva_section + 0x100, 32 * (len(differees) + 1))
    struct.pack_into("<8sIIII", entetes, optionnel + 240, b".rdata", taille, rva_section, taille, brut)
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin).write_bytes(bytes(entetes) + bytes(section))


def test_lecture_des_tables_d_importation(tmp_path):
    construire = charger_construire()
    fabriquer_pe(tmp_path / "a.pyd", ["KERNEL32.dll", "python314.dll"], ["ole32.dll", "MSVCP140.dll"])
    assert construire.importations_pe(tmp_path / "a.pyd") == {
        "machine": 0x8664, "importations": ["KERNEL32.dll", "python314.dll"],
        "differees": ["ole32.dll", "MSVCP140.dll"]}
    fabriquer_pe(tmp_path / "b.dll", differees=["concrt140.dll"], ancien_format=True)
    assert construire.importations_pe(tmp_path / "b.dll")["differees"] == ["concrt140.dll"]
    (tmp_path / "c.pyd").write_bytes(b"pas un PE")
    with pytest.raises(ValueError):
        construire.importations_pe(tmp_path / "c.pyd")


def test_lecture_d_un_vrai_module_de_python():
    """Sur un vrai fichier de python.org (Windows) : _wmi.pyd charge ole32.dll
    en différé, _ssl.pyd importe libssl-3.dll."""
    import sys
    construire = charger_construire()
    dossiers = [Path(sys.base_prefix) / "DLLs", Path(sys.base_prefix)]
    wmi = next((d / "_wmi.pyd" for d in dossiers if (d / "_wmi.pyd").is_file()), None)
    ssl = next((d / "_ssl.pyd" for d in dossiers if (d / "_ssl.pyd").is_file()), None)
    if wmi is None or ssl is None:
        pytest.skip("pas de Python de python.org pour Windows ici")
    assert "ole32.dll" in [n.lower() for n in construire.importations_pe(wmi)["differees"]]
    assert "libssl-3.dll" in [n.lower() for n in construire.importations_pe(ssl)["importations"]]


def petit_dossier(racine):
    """Dossier installable miniature : python\\ (python314.dll, vcruntime140.dll)
    et un module compilé de paquet dans site-packages."""
    crt = "api-ms-win-crt-runtime-l1-1-0.dll"
    fabriquer_pe(racine / "python" / "python.exe", ["python314.dll", "KERNEL32.dll", crt])
    fabriquer_pe(racine / "python" / "python314.dll", ["KERNEL32.dll", "VCRUNTIME140.dll", crt])
    fabriquer_pe(racine / "python" / "vcruntime140.dll", ["KERNEL32.dll", crt])
    module = racine / "python" / "Lib" / "site-packages" / "paquet" / "_module.cp314-win_amd64.pyd"
    fabriquer_pe(module, ["python314.dll", "VCRUNTIME140.dll", "KERNEL32.dll", crt], ["MSVCP140.dll"])
    return module


def test_une_dll_manquante_fait_echouer_la_construction(tmp_path):
    construire = charger_construire()
    module = petit_dossier(tmp_path)
    problemes = construire.dll_manquantes(tmp_path)
    assert len(problemes) == 1
    assert "_module.cp314-win_amd64.pyd importe en différé MSVCP140.dll" in problemes[0]
    with pytest.raises(SystemExit, match="MSVCP140.dll"):
        construire.verifier_dll(tmp_path)
    # Ailleurs dans le dossier (dans un autre paquet) : Windows ne la trouverait pas.
    fabriquer_pe(tmp_path / "python" / "Lib" / "site-packages" / "autre" / "msvcp140.dll", ["KERNEL32.dll"])
    assert len(construire.dll_manquantes(tmp_path)) == 1
    # À côté du module, ou dans python\ (dossier de python.exe) : trouvée.
    fabriquer_pe(module.parent / "msvcp140.dll", ["KERNEL32.dll", "VCRUNTIME140.dll"])
    assert construire.dll_manquantes(tmp_path) == []
    construire.verifier_dll(tmp_path)
    (module.parent / "msvcp140.dll").unlink()
    fabriquer_pe(tmp_path / "python" / "msvcp140.dll", ["KERNEL32.dll"])
    assert construire.dll_manquantes(tmp_path) == []


def test_une_dll_32_bits_ou_illisible_fait_echouer(tmp_path):
    construire = charger_construire()
    petit_dossier(tmp_path)
    fabriquer_pe(tmp_path / "python" / "vieux.dll", ["KERNEL32.dll"], machine=0x14C)
    (tmp_path / "python" / "abime.pyd").write_bytes(b"MZ" + bytes(100))
    problemes = "\n".join(construire.dll_manquantes(tmp_path))
    assert "vieux.dll : pas un fichier Windows 64 bits" in problemes
    assert "abime.pyd : illisible" in problemes


def test_aucun_chemin_de_la_machine_de_construction(tmp_path):
    """Le dossier livré ne doit contenir ni le chemin du dépôt, ni le dossier
    personnel (nom d'utilisateur) de la machine qui construit."""
    construire = charger_construire()
    chemin = r"C:\Users\quelquun\Documents\depot"
    (tmp_path / "propre.pyc").write_bytes(b"backend\\main.py")
    (tmp_path / "a" / "b").mkdir(parents=True)
    (tmp_path / "a" / "b" / "utf8.pyc").write_bytes(b"\xe3" + chemin.upper().encode() + b"\\main.py")
    (tmp_path / "utf16.dll").write_bytes(b"MZ" + (chemin + "\\x").encode("utf-16-le"))
    assert construire.fichiers_avec_chemin_de_construction(tmp_path, [chemin]) == [
        f"{Path('a', 'b', 'utf8.pyc')} : {chemin}", f"utf16.dll : {chemin}"]
    assert str(construire.DEPOT) in construire.chemins_de_construction()
    assert str(Path.home()) in construire.chemins_de_construction()


def test_seuls_les_fichiers_repris_tels_quels_echappent_au_controle_des_chemins(tmp_path):
    """Un fichier d'un paquet vérifié (roue PyPI, archive de python.org) peut
    contenir le chemin de la machine qui l'a compilé (pydantic-core est compilé
    sur une machine de GitHub, comme Colomb) : il n'échappe au contrôle que si
    son contenu est identique à son empreinte d'origine. Ce que la
    construction écrit (.pyc, ._pth…) est toujours contrôlé, et un fichier de
    paquet modifié fait échouer la construction."""
    import zipfile
    construire = charger_construire()
    chemin = r"C:\Users\runneradmin"
    binaire = b"MZ " + chemin.encode() + rb"\.cargo\registry\src\regex"
    dossier = tmp_path / "Colomb"
    site = dossier / "python" / "Lib" / "site-packages"
    (site / "paquet" / "__pycache__").mkdir(parents=True)
    (site / "paquet" / "_rapide.pyd").write_bytes(binaire)
    (site / "paquet" / "__pycache__" / "a.cpython-314.pyc").write_bytes(chemin.encode() + b"\\a.py")
    (site / "paquet-1.0.dist-info").mkdir()
    (site / "paquet-1.0.dist-info" / "RECORD").write_text(
        f"paquet/_rapide.pyd,{construire.empreinte_record(binaire)},{len(binaire)}\n"
        "paquet-1.0.dist-info/RECORD,,\n", encoding="utf-8")
    archive = tmp_path / "python.zip"
    with zipfile.ZipFile(archive, "w") as zip_:
        zip_.writestr("python314.dll", binaire)
        zip_.writestr("python314._pth", "python314.zip\n.\n")
    (dossier / "python" / "python314.dll").write_bytes(binaire)
    (dossier / "python" / "python314._pth").write_text(chemin + "\n", encoding="utf-8")   # réécrit

    origine, problemes = construire.fichiers_d_origine(dossier, archive)
    assert problemes == []
    assert origine == {Path("python/Lib/site-packages/paquet/_rapide.pyd"), Path("python/python314.dll")}
    trouves = construire.fichiers_avec_chemin_de_construction(dossier, [chemin], exemptes=origine)
    assert trouves == [f"{Path('python/Lib/site-packages/paquet/__pycache__/a.cpython-314.pyc')} : {chemin}",
                       f"{Path('python/python314._pth')} : {chemin}"]
    # Fichier de paquet modifié après son installation : problème, plus d'exemption.
    (site / "paquet" / "_rapide.pyd").write_bytes(binaire + b" modifie")
    origine, problemes = construire.fichiers_d_origine(dossier, archive)
    assert Path("python/Lib/site-packages/paquet/_rapide.pyd") not in origine
    assert len(problemes) == 1 and "paquet-1.0.dist-info/RECORD" in problemes[0]


def test_fichiers_identiques_au_depot_fins_de_ligne_comprises(tmp_path):
    import shutil
    import subprocess
    if not shutil.which("git"):
        pytest.skip("git absent")
    construire = charger_construire()
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(["git", "config", "core.autocrlf", "false"], cwd=tmp_path, check=True)
    (tmp_path / "dossier").mkdir()
    (tmp_path / "dossier" / "été.txt").write_bytes(b"ligne 1\nligne 2\n")
    (tmp_path / "LICENSE").write_bytes(b"texte\n")
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    assert construire.differences_avec_le_depot(["dossier", "LICENSE"], depot=tmp_path) == []
    (tmp_path / "dossier" / "été.txt").write_bytes(b"ligne 1\r\nligne 2\r\n")   # conversion en CRLF
    assert construire.differences_avec_le_depot(["dossier", "LICENSE"], depot=tmp_path) == ["dossier/été.txt"]
    assert {"backend", "frontend", "installateur", "LICENSE"} <= set(construire.POUR_LA_CONSTRUCTION)


def test_les_dll_de_visual_cpp_ne_sont_pas_des_dll_de_windows():
    construire = charger_construire()
    assert construire.DLL_WINDOWS and all(n == n.lower() and n.endswith(".dll") for n in construire.DLL_WINDOWS)
    for nom in construire.DLL_WINDOWS:
        assert not nom.startswith(("msvcp", "vcruntime", "concrt", "vcomp", "vccorlib", "mfc", "ucrtbased")), nom
    assert construire.JEUX_D_API == ("api-ms-win-",)


# ── Installateur Inno Setup (colomb.iss) ─────────────────────────────────────

def sections_iss():
    """{section en minuscules: [lignes]} de colomb.iss, sans les commentaires."""
    sections, courante = {}, None
    for ligne in (INSTALLATEUR / "colomb.iss").read_text(encoding="utf-8-sig").splitlines():
        if re.fullmatch(r"\[[A-Za-z]+\]", ligne.strip()):
            courante = sections.setdefault(ligne.strip()[1:-1].lower(), [])
        elif courante is not None and ligne.strip() and not ligne.lstrip().startswith(";"):
            courante.append(ligne)
    return sections


def test_installateur_ne_supprime_que_le_programme():
    """Données jamais supprimées : les suppressions visent le dossier du
    programme, et le code n'appelle aucune fonction de suppression."""
    sections = sections_iss()
    for section in ("installdelete", "uninstalldelete"):
        for ligne in sections[section]:
            cible = re.search(r'Name:\s*"([^"]+)"', ligne)[1]
            assert cible == "{app}" or cible.startswith("{app}\\"), f"[{section}] {cible}"
            assert cible not in ("{app}", "{app}\\") or "dirifempty" in ligne
    code = "\n".join(sections["code"])
    assert "function ArreterColomb" in code and len(sections["installdelete"]) >= 4
    for fonction in ("DelTree", "DeleteFile", "RemoveDir", "RenameFile"):
        assert fonction not in code, fonction
    assert re.search(r"^PrivilegesRequired=lowest$", "\n".join(sections["setup"]), re.M)


def test_installateur_quitte_tout_colomb_du_programme_par_son_icone():
    """Un Colomb lancé depuis le dossier du programme, que colomb-en-cours.json
    ne désigne pas (autre dossier de données, démarrage en cours), bloque des
    fichiers du programme : l'installateur et le désinstalleur le cherchent
    aussi, et lui envoient la commande « Quitter Colomb » de la fenêtre de son
    icône (mêmes classe et commande que zone_notification.py)."""
    import zone_notification
    code = "\n".join(sections_iss()["code"])
    assert f"ICONE_CLASSE = '{zone_notification.CLASSE}';" in code
    assert f"ICONE_WM_COMMAND = ${zone_notification.WM_COMMAND:04X};" in code
    assert f"ICONE_ID_QUITTER = {zone_notification.ID_QUITTER};" in code
    arreter = code[code.index("function ArreterColomb"):]
    arreter = arreter[:arreter.index("\nend;") + 5]
    assert arreter.count("ProcessusDuProgramme(Dossier, Pid)") == 2       # avant la question, puis après
    assert "ArreterParFenetre(Autres[I])" in arreter and "ArreterDeForce(Autres[I])" in arreter
    # Seulement des processus du dossier du programme.
    assert "Pos(Lowercase(AddBackslash(Dossier)), Lowercase(Programme)) = 1" in code


def bloc(code, debut):
    """Fonction ou procédure du [Code], de son en-tête à son « end; »."""
    corps = code[code.index(debut):]
    return corps[:corps.index("\nend;") + 5]


def test_installateur_accepte_les_restes_de_colomb_dans_le_dossier_par_defaut():
    """Après une désinstallation incomplète (fichiers bloqués par un antivirus,
    arrêt brutal), le dossier par défaut peut ne contenir que des restes de
    Colomb : la réinstallation y est acceptée si chaque élément de sa racine
    est l'un de ceux que l'installation y met, ceux que [InstallDelete]
    remplace, plus le désinstalleur unins000.*, et ceux que l'essai trouve dans
    le dossier installé. Un lien ou une jonction est refusé ; ailleurs, la règle
    reste : vide, ou contient Colomb."""
    sections = sections_iss()
    code = "\n".join(sections["code"])
    element = bloc(code, "function ElementDeColomb")
    lignes = [l for l in element.splitlines() if "Result := (Nom = " in l]
    dossiers, fichiers = (set(re.findall(r"Nom = '([^']+)'", l)) for l in lignes)
    assert "(Copy(Nom, 1, 9) = 'unins000.')" in lignes[1] and "FILE_ATTRIBUTE_REPARSE_POINT" in element
    remplaces = {re.search(r'Name:\s*"\{app\}\\([^"]+)"', l)[1].lower(): re.match(r"Type:\s*(\w+)", l)[1]
                 for l in sections["installdelete"]}
    assert {n for n, genre in remplaces.items() if genre == "filesandordirs"} == dossiers
    assert {n for n, genre in remplaces.items() if genre == "files"} == fichiers
    essai = (INSTALLATEUR / "essayer_installateur.py").read_text(encoding="utf-8")
    installes = ast.literal_eval(re.search(r"^ELEMENTS_INSTALLES = (\[.*?\])$", essai, re.M | re.S)[1])
    assert {n.lower() for n in installes} == dossiers | fichiers | {"unins000.dat", "unins000.exe"}
    # Restes : seulement dans le dossier par défaut, qui n'est ni un lien ni une jonction.
    assert re.search(r"^DefaultDirName=\{autopf\}\\Colomb$", "\n".join(sections["setup"]), re.M)
    assert "ExpandConstant('{autopf}\\Colomb')" in bloc(code, "function DossierParDefaut")
    assert "FILE_ATTRIBUTE_REPARSE_POINT" in bloc(code, "function EstLien")
    accepte = bloc(code, "function DossierAccepte")
    assert "Restes := DossierParDefaut(Dossier);" in accepte and "if Restes and EstLien(Dossier) then" in accepte
    assert "if Restes and ElementDeColomb(Recherche) then" in accepte
    # Vérifié à la page du dossier et avant l'installation ; en installation
    # silencieuse, le refus n'attend pas de réponse à une boîte de dialogue.
    suivant = bloc(code, "function NextButtonClick")
    assert "SuppressibleMsgBox(CustomMessage('DossierRefuse')" in suivant and "Noter('Dossier refusé : '" in suivant
    assert "DossierAccepte(ExpandConstant('{app}'))" in bloc(code, "function PrepareToInstall")


def test_desinstallation_tient_son_journal_et_dit_s_il_reste_des_fichiers():
    sections = sections_iss()
    code = "\n".join(sections["code"])
    assert re.search(r"^UninstallLogging=yes$", "\n".join(sections["setup"]), re.M)
    # Tout passe par Noter : journal d'Inno Setup et, à la désinstallation, le sien.
    noter = bloc(code, "procedure Noter")
    assert "Log(Texte);" in noter and "if IsUninstaller then" in noter
    assert "SaveStringsToUTF8FileWithoutBOM(JournalDesinstallation, Ligne, True)" in noter
    assert re.findall(r"\bLog\(", code) == ["Log("]
    nom = re.search(r"ExpandConstant\('\{%TEMP\}\\([^']+)'\)", bloc(code, "function JournalDesinstallation"))[1]
    assert f'"{nom}"' in (INSTALLATEUR / "essayer_installateur.py").read_text(encoding="utf-8")
    # Fichiers restés : dans le journal et dans le message final.
    fin = bloc(code, "procedure CurUninstallStepChanged")
    assert "Restes := ElementsDuDossier(ExpandConstant('{app}'));" in fin
    assert "Noter('Désinstallation incomplète : des fichiers du programme restent dans '" in fin
    assert "CustomMessage('DesinstallationIncomplete')" in fin and "CustomMessage('DonneesConservees')" in fin
    # Seules boîtes qu'une désinstallation ou installation silencieuse ne
    # supprime pas : les deux messages finaux, hors mode silencieux.
    assert code.count("MsgBox(") - code.count("SuppressibleMsgBox(") == 2 == fin.count("MsgBox(")
    assert "if not UninstallSilent then" in fin


def test_dossier_accepte_par_un_mini_installateur(tmp_path):
    """DossierAccepte de colomb.iss, compilé seul dans un mini-installateur qui
    n'installe rien (le dossier par défaut lui est donné en paramètre), sur
    des dossiers d'essai. Windows et Inno Setup (comme construire.py le
    trouve) seulement ; chez GitHub, dans la suite du mode bureau, qui
    installe Inno Setup (COLOMB_ISCC_OBLIGATOIRE)."""
    import os
    import subprocess
    import sys
    iscc = Path(os.environ.get("COLOMB_ISCC") or charger_construire().INNO_SETUP)
    if sys.platform != "win32" or not iscc.is_file():
        # Suite du mode bureau chez GitHub : Inno Setup y est installé, le
        # test ne doit pas être sauté sans qu'on le voie.
        if os.environ.get("COLOMB_ISCC_OBLIGATOIRE") == "1":
            pytest.fail(f"Inno Setup introuvable ({iscc}), alors que COLOMB_ISCC_OBLIGATOIRE=1")
        pytest.skip(f"Windows et Inno Setup ({iscc}) nécessaires")
    iss = (INSTALLATEUR / "colomb.iss").read_text(encoding="utf-8-sig").replace("\r\n", "\n")
    code = iss[iss.index("\n[Code]\n") + 8:]
    code = code[:code.index("// Nombre entier d'un JSON simple")]
    assert code.count("ExpandConstant('{autopf}\\Colomb')") == 1
    code = code.replace("ExpandConstant('{autopf}\\Colomb')", "ExpandConstant('{param:Defaut}')")
    (tmp_path / "mini.iss").write_text(f"""#define AppIdGuid "00000000-0000-0000-0000-000000000000"
[Setup]
AppName=Essai DossierAccepte
AppVersion=0
DefaultDirName={{tmp}}\\rien
CreateAppDir=no
Uninstallable=no
PrivilegesRequired=lowest
OutputDir={tmp_path}
OutputBaseFilename=mini
[Code]
{code}
function InitializeSetup: Boolean;
begin
  if DossierAccepte(ExpandConstant('{{param:Dossier}}')) then
    Log('RESULTAT ACCEPTE')
  else
    Log('RESULTAT REFUSE');
  Result := False;
end;
""", encoding="utf-8-sig")
    subprocess.run([str(iscc), "/Q", str(tmp_path / "mini.iss")], check=True, timeout=300)

    def fichier(chemin):
        chemin.parent.mkdir(parents=True, exist_ok=True)
        chemin.write_text("x", encoding="utf-8")

    def jonction(lien, cible):
        subprocess.run(["cmd", "/c", "mklink", "/J", str(lien), str(cible)], check=True, capture_output=True)
        jonctions.append(lien)

    def accepte(dossier, defaut):
        journal = tmp_path / f"cas-{len(resultats)}.log"
        subprocess.run([str(tmp_path / "mini.exe"), "/VERYSILENT", "/SUPPRESSMSGBOXES", f"/LOG={journal}",
                        f"/Dossier={dossier}", f"/Defaut={defaut}"], timeout=120)
        texte = journal.read_text(encoding="utf-8", errors="replace")
        resultats.append(texte)
        assert ("RESULTAT ACCEPTE" in texte) != ("RESULTAT REFUSE" in texte)
        return "RESULTAT ACCEPTE" in texte

    cas, resultats, jonctions = tmp_path / "cas", [], []
    try:
        restes = cas / "restes"
        for nom in ("python/python314.zip", "python/Lib/a.pyd", "backend/a.pyc", "frontend/index.html",
                    "LICENCES/a.txt", "LICENSE", "langue-installation.txt", "unins000.dat", "unins000.exe"):
            fichier(restes / nom)
        majuscules = cas / "majuscules"
        fichier(majuscules / "PYTHON" / "a.dll")
        fichier(majuscules / "Unins000.EXE")
        assert accepte(restes, restes), "restes de Colomb dans le dossier par défaut"
        assert accepte(f"{restes}\\", restes), "même dossier, avec une barre finale"
        assert accepte(majuscules, majuscules), "noms en majuscules"
        assert "seulement des restes de Colomb : accepté" in resultats[0]
        assert not accepte(restes, cas / "autre"), "restes dans un dossier choisi ailleurs : règle inchangée"
        for nom, inconnu in (("fichier", "Mes notes.txt"), ("dossier", "Documents/a.txt"), ("faux", "python")):
            dossier = cas / f"inconnu-{nom}"
            fichier(dossier / "unins000.dat")
            fichier(dossier / inconnu)           # « faux » : un fichier nommé python, pas un dossier
            assert not accepte(dossier, dossier), f"élément inconnu ({nom}) : refusé"
        cible = cas / "cible"
        fichier(cible / "python" / "a.dll")
        jonction(cas / "jonction", cible)
        assert not accepte(cas / "jonction", cas / "jonction"), "dossier par défaut en jonction : refusé"
        assert "c'est un lien ou une jonction" in resultats[-1]
        sous_jonction = cas / "sous-jonction"
        fichier(sous_jonction / "unins000.dat")
        jonction(sous_jonction / "python", cible / "python")
        assert not accepte(sous_jonction, sous_jonction), "« python » en jonction : refusé"
        (cas / "vide").mkdir()
        assert accepte(cas / "vide", cas / "autre") and accepte(cas / "absent", cas / "autre"), "vide ou absent"
        installe = cas / "installe"
        fichier(installe / "backend" / "colomb_bureau.py")
        fichier(installe / "Mes notes.txt")
        assert accepte(installe, cas / "autre"), "dossier où Colomb est installé"
        assert sorted(f.name for f in cible.rglob("*")) == ["a.dll", "python"], "cible des jonctions intacte"
    finally:
        for lien in reversed(jonctions):
            if lien.is_junction():
                os.rmdir(lien)                 # la jonction seulement


def test_installateur_trois_langues_et_identifiant():
    sections = sections_iss()
    langues = [re.search(r'Name:\s*"(\w+)"', l)[1] for l in sections["languages"]]
    assert sorted(langues) == ["en", "fr", "nl"]
    cles = {}
    for ligne in sections["custommessages"] + sections["messages"]:
        langue, cle = re.match(r"(\w+)\.(\w+)=", ligne).groups()
        cles.setdefault(cle, set()).add(langue)
    assert all(presentes == set(langues) for presentes in cles.values()), cles
    # « Quitter Colomb » : même libellé que le menu de Colomb, dans chaque langue.
    import json
    for langue in langues:
        libelle = json.loads((DEPOT / "frontend" / "locales" / f"{langue}.json")
                             .read_text(encoding="utf-8"))["quitter"]["menu"]
        message = next(l for l in sections["custommessages"] if l.startswith(f"{langue}.ColombNeSArretePas="))
        assert libelle in message, (langue, libelle)
    # Identifiant : jamais changé, le même que celui que l'essai vérifie.
    guid = re.search(r'#define AppIdGuid "([0-9A-F-]{36})"', (INSTALLATEUR / "colomb.iss").read_text(encoding="utf-8-sig"))[1]
    assert guid == "0E927C2B-21F7-4275-BB24-0A2E12B7C5D0"
    assert f'APP_ID = "{{{guid}}}"' in (INSTALLATEUR / "essayer_installateur.py").read_text(encoding="utf-8")
