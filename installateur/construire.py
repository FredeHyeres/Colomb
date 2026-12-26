"""construire.py — Construit le dossier installable de Colomb pour Windows.

    .venv\\Scripts\\python installateur\\construire.py           dist\\Colomb-<version>\\
    .venv\\Scripts\\python installateur\\construire.py --essai   et la suite de tests avec ce Python
    .venv\\Scripts\\python installateur\\construire.py --installateur
                                                     et dist\\Colomb-Setup-<version>.exe (Inno Setup)

Contenu du dossier (c'est lui que l'installateur copiera) :
    python\\                   Python embarquable officiel (python.org), empreinte vérifiée
    python\\Lib\\site-packages\\  dépendances du mode bureau (dependances-bureau.txt, empreintes vérifiées)
    backend\\                  code de Colomb, sans les tests ni ce qui ne sert qu'à Docker
    frontend\\                 pages, scripts, traductions, bibliothèques, polices, icône
    LICENSE                   licence de Colomb (GNU AGPL v3 ou ultérieure)
    LICENCES\\                 licences de Python et de ses composants, de chaque paquet,
                              des bibliothèques et polices des pages ; LISEZMOI.txt les résume
Lancement sans fenêtre : python\\pythonw.exe backend\\colomb_bureau.py

Aucun exécutable fait maison : python.exe et pythonw.exe sont ceux de
python.org (signés par la Python Software Foundation), les lanceurs .exe que
pip crée pour les commandes des paquets sont retirés. Le code de Colomb reste
en fichiers .py lisibles (compilés en plus en .pyc vérifiés par empreinte).

La construction échoue si une empreinte ne correspond pas, si un composant
n'a pas de texte de licence ou a une licence hors de LICENCES_AUTORISEES, si
une DLL demandée par un .pyd, .dll ou .exe (importations normales ou
différées) ne serait pas trouvée sur un PC neuf (ni dans le dossier, ni parmi
les DLL de Windows 10 de base, DLL_WINDOWS), si un fichier du dossier
contient un chemin de la machine qui construit (dépôt, dossier personnel,
dossier temporaire : les .pyc enregistrent des chemins relatifs), ou si le
Colomb construit ne démarre pas. Composants contrôlés pour les licences :
chaque paquet Python installé (licence et textes lus dans ses métadonnées),
chaque composant de Python (inventaire SPDX publié par python.org) et chaque
DLL de son paquet, les bibliothèques et polices des pages.

--identique-au-depot (GitHub Actions) : refuse de construire si un fichier
livré, testé ou comparé par empreinte diffère, octet pour octet, de celui du
dépôt (par exemple converti en CRLF par Git pour Windows).

--installateur : compile installateur\\colomb.iss avec Inno Setup (ISCC.exe de la
variable COLOMB_ISCC, sinon de .outils\\InnoSetup-7.1.1), après avoir écrit la page de
licence de l'installateur dans chaque langue : présentation de la licence de
Colomb, puis texte officiel de la GNU AGPL (LICENSE).

--essai : copie le dossier dans dist\\Colomb-<version>-essai\\, y ajoute pytest
(dependances-essai.txt), les tests et les quelques fichiers du dépôt qu'ils
relisent (README, manuels…), puis lance toute la suite avec le Python embarqué.
Cette copie n'est jamais installée chez l'utilisateur.
"""
import argparse
import base64
import csv
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from email.parser import Parser
from pathlib import Path

ICI = Path(__file__).resolve().parent
DEPOT = ICI.parent
DIST = DEPOT / "dist"
TELECHARGEMENTS = DEPOT / ".outils" / "telechargements"

# Python embarquable : version figée, empreintes de la page de la version sur
# python.org (https://www.python.org/downloads/release/python-31411/).
PYTHON_VERSION = "3.14.11"
PYTHON_ZIP = f"python-{PYTHON_VERSION}-embed-amd64.zip"
PYTHON_URL = f"https://www.python.org/ftp/python/{PYTHON_VERSION}/{PYTHON_ZIP}"
PYTHON_SHA256 = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
# Inventaire SPDX des composants de ce Python (même page) ; empreinte relevée
# au premier téléchargement.
PYTHON_SBOM = f"{PYTHON_ZIP}.spdx.json"
PYTHON_SBOM_URL = f"{PYTHON_URL}.spdx.json"
PYTHON_SBOM_SHA256 = "7183fc1df472e219e802993ea8d0bd71349e9abda58e4af4cee200f8d4c5b40a"

CIBLE = ["--only-binary=:all:", "--platform", "win_amd64", "--python-version", "3.14",
         "--implementation", "cp", "--abi", "cp314"]

# Fichiers suivis par git copiés dans backend\ et frontend\, sauf ce qui ne
# sert qu'à Docker, aux tests ou au développement, et les scripts ponctuels
# qu'aucun module du mode bureau n'importe (test_installateur.py le vérifie) :
EXCLUS = ("backend/tests/", "backend/alembic/", "backend/uploads/", "backend/dockerfile",
          "backend/Dockerfile", "backend/requirements.txt", "backend/pytest.ini", "backend/.env",
          "backend/seed.py", "backend/seed_sport.py", "backend/seed_nutrition.py",
          "backend/seed_nutrition_v2.py", "backend/verify_seed.py", "backend/check_structure.py",
          "backend/migrate_ingredient_nutrition.py", "backend/migrate_plan_days_to_text.py")
# Fichiers du dépôt que relisent les tests (copie d'essai seulement).
POUR_LES_TESTS = ("README.md", "MANUEL_UTILISATION.md", "MANUEL_UTILISATION.html", "fabriquer_manuel.py", ".gitattributes",
                  "docs/index.html", "docs/consanguinite/index.html")

# Licences acceptées : permissives, compatibles avec la GNU AGPL v3 ; polices
# sous OFL ; domaine public ; conditions de Microsoft pour son environnement
# d'exécution Visual C++, redistribué avec Python (texte dans Python.txt).
LICENCES_AUTORISEES = {"MIT", "MIT-CMU", "BSD-2-Clause", "BSD-3-Clause", "Apache-2.0", "ISC", "PSF-2.0",
                       "Unlicense", "MPL-2.0", "Zlib", "bzip2-1.0.6", "OFL-1.1", "domaine public",
                       "conditions Microsoft"}

# Composants de Python. Le LICENSE.txt du paquet embarquable (Python.txt) ne
# contient pas les textes d'OpenSSL, expat, mpdecimal, zlib-ng ni HACL* : ils
# sont pris dans les sources de CPython à la même version, empreintes vérifiées.
CPYTHON = f"https://raw.githubusercontent.com/python/cpython/v{PYTHON_VERSION}"
TEXTES_CPYTHON = (
    ("Python-logiciels-incorpores.txt", "Doc/license.rst",
     "8a7329b25131f64b2bea284155f0824876b1af9f4a2f970e6335751d97dfa6dd"),
    ("Python-HACL.txt", "Modules/_hacl/Hacl_Hash_SHA2.c",          # en-tête : licence MIT de HACL*
     "f8af382de7e29a73c726f9c70770498ddd99e2c4702489ed6e634f0b68597c95"),
)
DOMAINE_PUBLIC = "Python-domaine-public.txt"
# Chaque composant de l'inventaire SPDX et chaque DLL du paquet doit figurer
# ici : (licence, fichier de LICENCES\ qui en contient le texte, repère que ce
# fichier doit contenir). Sinon, la construction échoue.
COMPOSANTS_PYTHON = {
    "CPython": ("PSF-2.0", "Python.txt", "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2"),
    # ctypes.macholib : code de py2app, « MIT ou PSF » au choix (son README.ctypes).
    "macholib": ("PSF-2.0", "Python.txt", "PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2"),
    "Microsoft": ("conditions Microsoft", "Python.txt", "Additional Conditions for this Windows binary build"),
    "bzip2": ("bzip2-1.0.6", "Python.txt", "libbzip2"),
    "libffi": ("MIT", "Python.txt", "libffi - Copyright"),
    "zstd": ("BSD-3-Clause", "Python.txt", "For Zstandard software"),
    "openssl": ("Apache-2.0", "Python-logiciels-incorpores.txt", "the Apache License v2 applies"),
    "expat": ("MIT", "Python-logiciels-incorpores.txt", "Thai Open Source Software Center"),
    "mpdecimal": ("BSD-2-Clause", "Python-logiciels-incorpores.txt", "Stefan Krah"),
    "zlib-ng": ("Zlib", "Python-logiciels-incorpores.txt", "Jean-loup Gailly"),
    "hacl-star": ("MIT", "Python-HACL.txt", "HACL* Contributors"),
    "sqlite": ("domaine public", DOMAINE_PUBLIC, "SQLite"),
    "xz": ("domaine public", DOMAINE_PUBLIC, "liblzma"),
    "libtommath": ("domaine public", DOMAINE_PUBLIC, "libtommath"),
}
# Dans l'inventaire de CPython, mais absents du paquet embarquable (vérifié :
# ni tkinter, ni DLL de Tcl/Tk).
ABSENTS_DU_PAQUET = {"tcl", "tk"}
DLL_PYTHON = {"python3.dll": "CPython", "python314.dll": "CPython", "vcruntime140.dll": "Microsoft",
              "vcruntime140_1.dll": "Microsoft", "libcrypto-3.dll": "openssl", "libssl-3.dll": "openssl",
              "libffi-8.dll": "libffi", "sqlite3.dll": "sqlite", "libtommath.dll": "libtommath"}
TEXTE_DOMAINE_PUBLIC = """\
Composants de Python placés dans le domaine public : aucune licence à reproduire.

SQLite (sqlite3.dll, module sqlite3)
  Placé dans le domaine public par ses auteurs : https://sqlite.org/copyright.html

liblzma, de XZ Utils 5.2.5 (_lzma.pyd, module lzma)
  Domaine public (fichier COPYING de XZ Utils 5.2.5) : https://tukaani.org/xz/

libtommath (libtommath.dll ; ne sert qu'à Tcl/Tk, absents de ce paquet)
  Domaine public (« The LibTom license », texte de The Unlicense) :
  https://github.com/libtom/libtommath
"""
# Paquets dont les métadonnées ne donnent pas l'identifiant SPDX exact (texte
# de licence lu et vérifié).
LICENCES_PRECISEES = {"colorama": "BSD-3-Clause"}
CLASSIFICATEURS = {"MIT License": "MIT", "Apache Software License": "Apache-2.0", "ISC License (ISCL)": "ISC",
                   "The Unlicense (Unlicense)": "Unlicense",
                   "Mozilla Public License 2.0 (MPL 2.0)": "MPL-2.0"}
# Bibliothèques et polices des pages (frontend/vendor), avec leur licence.
COMPOSANTS_PAGES = (("Chart.js", "MIT", "frontend/vendor/chart.js/LICENSE.md"),
                    ("jsPDF", "MIT", "frontend/vendor/jspdf/LICENSE"),
                    ("Police Inter", "OFL-1.1", "frontend/vendor/polices/inter/LICENSE"),
                    ("Police Playfair Display", "OFL-1.1", "frontend/vendor/polices/playfair-display/LICENSE"))
REPERES_PAGES = {"MIT": "permission is hereby granted", "OFL-1.1": "sil open font license"}
FICHIER_LICENCE = re.compile(r"(LICEN[CS]E|COPYING|NOTICE|AUTHORS)", re.I)

# DLL de Windows 10 de base (System32 d'une installation neuve) que les
# fichiers .pyd, .dll et .exe du dossier ont le droit de demander sans les
# livrer : celles qu'ils demandent aujourd'hui, chacune vérifiée comme
# composant du système (« Microsoft® Windows® Operating System » ; propsys.dll,
# système de propriétés de Windows, est marquée « Windows® Search »). Une
# nouvelle DLL demandée fait échouer la construction jusqu'à ce qu'on l'ait
# vérifiée et ajoutée ici, ou livrée dans le dossier.
# Les DLL de Visual C++ (msvcp140.dll, vcruntime140.dll, vcruntime140_1.dll,
# concrt140.dll, vcomp140.dll…) n'en font PAS partie : elles viennent du
# « redistribuable Visual C++ », absent d'un PC neuf, et doivent être dans le
# dossier (vcruntime140.dll et vcruntime140_1.dll sont livrées par python.org).
# Les noms api-ms-win-* (jeux d'API, dont le CRT universel ucrtbase.dll, inclus
# dans Windows 10) sont résolus par Windows lui-même.
DLL_WINDOWS = {
    "advapi32.dll", "bcrypt.dll", "bcryptprimitives.dll", "crypt32.dll", "gdi32.dll", "iphlpapi.dll",
    "kernel32.dll", "ntdll.dll", "ole32.dll", "oleaut32.dll", "propsys.dll", "psapi.dll", "rpcrt4.dll",
    "user32.dll", "version.dll", "winmm.dll", "ws2_32.dll",
}
JEUX_D_API = ("api-ms-win-",)


def etape(texte: str) -> None:
    print(f"• {texte}", flush=True)


def empreinte(fichier: Path) -> str:
    return hashlib.sha256(Path(fichier).read_bytes()).hexdigest()


# ── DLL demandées par les fichiers compilés ──────────────────────────────────

def importations_pe(fichier: Path) -> dict:
    """Lit un fichier PE (.exe, .dll, .pyd) : architecture, DLL de sa table
    d'importation et de sa table d'importation différée (chargées au premier
    appel, mais tout aussi nécessaires)."""
    donnees = Path(fichier).read_bytes()

    def u16(position):
        return int.from_bytes(donnees[position:position + 2], "little")

    def u32(position):
        return int.from_bytes(donnees[position:position + 4], "little")

    if donnees[:2] != b"MZ" or donnees[u32(0x3C):u32(0x3C) + 4] != b"PE\0\0":
        raise ValueError(f"pas un fichier PE : {fichier}")
    entete = u32(0x3C) + 4
    machine, nb_sections, taille_optionnel = u16(entete), u16(entete + 2), u16(entete + 16)
    optionnel = entete + 20
    pe32plus = u16(optionnel) == 0x20B
    base = (int.from_bytes(donnees[optionnel + 24:optionnel + 32], "little") if pe32plus
            else u32(optionnel + 28))
    nb_repertoires = u32(optionnel + (108 if pe32plus else 92))
    repertoires = optionnel + (112 if pe32plus else 96)
    sections = [(u32(s + 12), max(u32(s + 8), u32(s + 16)), u32(s + 20))
                for s in range(optionnel + taille_optionnel, optionnel + taille_optionnel + 40 * nb_sections, 40)]

    def position(rva):
        for adresse, taille, brut in sections:
            if adresse <= rva < adresse + taille:
                return rva - adresse + brut
        raise ValueError(f"adresse 0x{rva:x} hors des sections : {fichier}")

    def nom(rva):
        debut = position(rva)
        return donnees[debut:donnees.index(b"\0", debut)].decode("ascii")

    def repertoire(index):
        return u32(repertoires + 8 * index) if index < nb_repertoires else 0

    normales, differees = [], []
    if rva := repertoire(1):                      # IMAGE_DIRECTORY_ENTRY_IMPORT
        descripteur = position(rva)
        while any(donnees[descripteur:descripteur + 20]):
            normales.append(nom(u32(descripteur + 12)))
            descripteur += 20
    if rva := repertoire(13):                     # IMAGE_DIRECTORY_ENTRY_DELAY_IMPORT
        descripteur = position(rva)
        while u32(descripteur + 4):
            attributs, adresse = u32(descripteur), u32(descripteur + 4)
            differees.append(nom(adresse if attributs & 1 else adresse - base))
            descripteur += 32
    return {"machine": machine, "importations": normales, "differees": differees}


def dll_manquantes(dossier: Path) -> list:
    """Pour chaque .pyd, .dll et .exe du dossier installable, chaque DLL
    demandée (importations normales et différées) doit être trouvable par
    Windows sur un PC neuf : dans le dossier du fichier, dans python\\ (dossier
    de python.exe et pythonw.exe, où Windows cherche aussi), ou parmi les DLL
    de Windows 10 de base. Python charge ses modules compilés en limitant la
    recherche à ces endroits (LOAD_LIBRARY_SEARCH_DLL_LOAD_DIR et
    _DEFAULT_DIRS) : le PATH n'est pas consulté, et une DLL présente par
    hasard dans System32 (redistribuable Visual C++) ne compte pas.
    Renvoie les problèmes, un par ligne ; liste vide si tout est trouvé."""
    dossier = Path(dossier)
    programme = dossier / "python"
    presentes = {}
    for fichier in dossier.rglob("*"):
        if fichier.suffix.lower() in (".pyd", ".dll", ".exe") and fichier.is_file():
            presentes.setdefault(fichier.parent, set()).add(fichier.name.lower())
    problemes = []
    for repertoire_, noms in sorted(presentes.items()):
        for nom_fichier in sorted(noms):
            fichier = next(f for f in repertoire_.iterdir() if f.name.lower() == nom_fichier)
            relatif = fichier.relative_to(dossier)
            try:
                lu = importations_pe(fichier)
            except (ValueError, IndexError) as erreur:
                problemes.append(f"{relatif} : illisible ({erreur})")
                continue
            if lu["machine"] != 0x8664:
                problemes.append(f"{relatif} : pas un fichier Windows 64 bits (machine 0x{lu['machine']:x})")
            for genre, demandees in (("importe", lu["importations"]), ("importe en différé", lu["differees"])):
                for demandee in demandees:
                    cle = demandee.lower()
                    if (cle in noms or cle in presentes.get(programme, set()) or cle in DLL_WINDOWS
                            or cle.startswith(JEUX_D_API)):
                        continue
                    problemes.append(f"{relatif} {genre} {demandee} : absente du dossier "
                                     f"(ni à côté du fichier, ni dans python\\) et pas une DLL de Windows 10")
    return problemes


def chemins_de_construction() -> list:
    """Chemins propres à la machine qui construit (dépôt, dossier personnel,
    dossier temporaire) : aucun fichier livré ne doit les contenir."""
    chemins = {str(DEPOT), str(DEPOT.resolve()), str(Path.home()), tempfile.gettempdir(),
               os.path.realpath(tempfile.gettempdir())}
    return sorted(c for c in chemins if len(c) > 6)


def fichiers_avec_chemin_de_construction(dossier: Path, chemins=None, exemptes=frozenset()) -> list:
    """Fichiers du dossier (sauf ceux d'exemptes, chemins relatifs) qui
    contiennent un de ces chemins (UTF-8 ou UTF-16, sans tenir compte des
    majuscules), avec le chemin trouvé : « fichier : chemin »."""
    chemins = chemins if chemins is not None else chemins_de_construction()
    motifs = [(c, m) for c in chemins for m in (c.lower().encode("utf-8"), c.lower().encode("utf-16-le"))]
    trouves = []
    for fichier in sorted(Path(dossier).rglob("*")):
        relatif = fichier.relative_to(dossier)
        if fichier.is_file() and relatif not in exemptes:
            contenu = fichier.read_bytes().lower()
            for chemin, motif in motifs:
                if motif in contenu:
                    trouves.append(f"{relatif} : {chemin}")
                    break
    return trouves


def empreinte_record(contenu: bytes) -> str:
    """Empreinte au format des fichiers RECORD des paquets Python (PEP 376)."""
    return "sha256=" + base64.urlsafe_b64encode(hashlib.sha256(contenu).digest()).rstrip(b"=").decode("ascii")


def fichiers_d_origine(dossier: Path, archive_python=None) -> tuple:
    """Fichiers repris tels quels d'un paquet vérifié par empreinte, et dont
    le contenu le prouve encore :
    - fichier d'un paquet Python identique à l'empreinte de son RECORD (liste
      tirée de la roue, elle-même vérifiée par --require-hashes) ; les
      métadonnées .dist-info, en partie écrites par pip, n'en font pas partie ;
    - fichier du Python embarquable identique à celui de l'archive de
      python.org (vérifiée par empreinte) ; python314._pth, réécrit, n'en fait
      pas partie.
    Ces fichiers ont été compilés ailleurs (PyPI, python.org) et peuvent
    contenir les chemins de la machine qui les a fabriqués : ils ne disent rien
    de la nôtre. Tout ce que la construction écrit (.pyc, ._pth, LICENCES,
    code de Colomb…) reste contrôlé.
    Renvoie (chemins relatifs au dossier, problèmes) : un fichier de paquet qui
    ne correspond plus à son RECORD est un problème."""
    dossier = Path(dossier)
    origine, problemes = set(), []
    site_packages = dossier / "python" / "Lib" / "site-packages"
    for record in sorted(site_packages.glob("*.dist-info/RECORD")):
        for ligne in csv.reader(record.read_text(encoding="utf-8").splitlines()):
            if len(ligne) < 2 or not ligne[1].startswith("sha256=") or ligne[0].split("/")[0].endswith(".dist-info"):
                continue
            fichier = site_packages / ligne[0]
            if not fichier.is_file():
                continue                                  # lanceurs .exe retirés (bin\)
            relatif = fichier.resolve().relative_to(dossier.resolve())
            if empreinte_record(fichier.read_bytes()) == ligne[1]:
                origine.add(relatif)
            else:
                problemes.append(f"{relatif} : différent de l'empreinte de {record.parent.name}/RECORD")
    archive = Path(archive_python) if archive_python else TELECHARGEMENTS / PYTHON_ZIP
    with zipfile.ZipFile(archive) as zip_:
        for membre in zip_.infolist():
            fichier = dossier / "python" / membre.filename
            if not membre.is_dir() and fichier.is_file() and fichier.read_bytes() == zip_.read(membre):
                origine.add(fichier.relative_to(dossier))
    return origine, problemes


def verifier_chemins(dossier: Path) -> None:
    etape("Vérification : aucun chemin de la machine de construction dans le dossier")
    origine, problemes = fichiers_d_origine(dossier)
    if problemes:
        raise SystemExit("Fichiers de paquets modifiés depuis leur installation :\n  " + "\n  ".join(problemes))
    trouves = fichiers_avec_chemin_de_construction(dossier, exemptes=origine)
    if trouves:
        raise SystemExit("Fichiers qui contiennent un chemin de cette machine (" + ", ".join(chemins_de_construction())
                         + ") :\n  " + "\n  ".join(trouves[:20]) + ("\n  …" if len(trouves) > 20 else ""))
    ecrits = sum(1 for f in Path(dossier).rglob("*") if f.is_file()) - len(origine)
    etape(f"  aucun dans les {ecrits} fichiers écrits par la construction (dépôt, dossier personnel, dossier "
          f"temporaire) ; {len(origine)} fichiers repris tels quels de paquets vérifiés (python.org, PyPI), "
          "contenu identique à leur empreinte d'origine")


# Fichiers du dépôt qui servent à construire, à tester ou sont livrés : ils
# doivent être, octet pour octet, ceux du dépôt (--identique-au-depot).
POUR_LA_CONSTRUCTION = ("backend", "frontend", "installateur", "LICENSE", *POUR_LES_TESTS)


def differences_avec_le_depot(chemins=POUR_LA_CONSTRUCTION, depot: Path = DEPOT) -> list:
    """Fichiers suivis dont le contenu sur le disque diffère, octet pour octet,
    de celui enregistré dans git (fins de ligne comprises) : git hash-object
    --no-filters calcule l'empreinte du fichier tel quel, sans conversion."""
    sortie = subprocess.run(["git", "ls-files", "-s", "-z", "--", *chemins], cwd=depot,
                            capture_output=True, check=True)
    attendus = {}
    for entree in sortie.stdout.decode("utf-8").split("\0"):
        if entree:
            infos, chemin = entree.split("\t", 1)
            attendus[chemin] = infos.split()[1]
    calcul = subprocess.run(["git", "hash-object", "--no-filters", "--stdin-paths"], cwd=depot,
                            input=("\n".join(attendus) + "\n").encode("utf-8"), capture_output=True, check=True)
    obtenus = calcul.stdout.decode("ascii").split()
    return [chemin for (chemin, attendu), obtenu in zip(attendus.items(), obtenus) if attendu != obtenu]


def verifier_identique_au_depot() -> None:
    etape("Vérification : fichiers identiques au dépôt, octet pour octet (fins de ligne comprises)")
    differents = differences_avec_le_depot()
    if differents:
        raise SystemExit(f"{len(differents)} fichiers diffèrent de ceux du dépôt (conversion des fins de ligne "
                         "par git ?) :\n  " + "\n  ".join(differents[:20])
                         + ("\n  …" if len(differents) > 20 else "")
                         + "\nExtraire le dépôt avec « git config --global core.autocrlf false » avant le clone.")
    etape("  tous identiques")


def verifier_dll(dossier: Path) -> None:
    etape("Vérification : DLL demandées par les fichiers .pyd, .dll et .exe")
    problemes = dll_manquantes(dossier)
    if problemes:
        raise SystemExit(
            "Des DLL manqueraient sur un PC neuf (Colomb ne démarrerait pas, ou un module ne se chargerait pas) :\n  "
            + "\n  ".join(problemes)
            + "\nLivrez la DLL dans le dossier (source officielle, empreinte, licence), ou, si c'est une DLL "
              "de Windows 10 de base (pas de Visual C++), ajoutez-la à DLL_WINDOWS après vérification.")
    nombre = sum(1 for f in Path(dossier).rglob("*") if f.suffix.lower() in (".pyd", ".dll", ".exe"))
    etape(f"  {nombre} fichiers : chaque DLL demandée est dans le dossier ou fait partie de Windows 10")


def telecharger(url: str, nom: str, attendue: str) -> Path:
    """Fichier de .outils/telechargements (téléchargé s'il manque), empreinte vérifiée."""
    TELECHARGEMENTS.mkdir(parents=True, exist_ok=True)
    fichier = TELECHARGEMENTS / nom
    if not fichier.is_file():
        etape(f"Téléchargement de {url}")
        partiel = fichier.with_suffix(fichier.suffix + ".partiel")
        with urllib.request.urlopen(url, timeout=120) as reponse, open(partiel, "wb") as sortie:
            shutil.copyfileobj(reponse, sortie)
        partiel.replace(fichier)
    obtenue = empreinte(fichier)
    if obtenue != attendue:
        raise SystemExit(f"Empreinte inattendue pour {nom} :\n  attendue {attendue}\n  obtenue  {obtenue}\n"
                         f"Fichier refusé (supprimez-le de {TELECHARGEMENTS} pour le retélécharger).")
    return fichier


def fichiers_suivis(*dossiers) -> list:
    sortie = subprocess.run(["git", "ls-files", "-z", *dossiers], cwd=DEPOT, check=True, capture_output=True)
    return [f for f in sortie.stdout.decode("utf-8").split("\0") if f]


def copier(chemins, destination: Path) -> int:
    for chemin in chemins:
        cible = destination / chemin
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DEPOT / chemin, cible)
    return len(chemins)


def installer_paquets(liste: Path, site_packages: Path) -> None:
    subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
                    "--no-deps", "--require-hashes", "--no-compile", "--target", str(site_packages), *CIBLE,
                    "-r", str(liste)], check=True)
    # Lanceurs .exe des commandes des paquets (uvicorn.exe…) : inutiles, et
    # ce seraient les seuls exécutables qui ne viennent pas de python.org.
    shutil.rmtree(site_packages / "bin", ignore_errors=True)
    restants = [p.relative_to(site_packages) for p in site_packages.rglob("*.exe")]
    if restants:
        raise SystemExit(f"Exécutables inattendus dans les paquets : {restants}")


# ── Licences ─────────────────────────────────────────────────────────────────

def licence_du_paquet(nom: str, metadonnees) -> str:
    if nom in LICENCES_PRECISEES:
        return LICENCES_PRECISEES[nom]
    if metadonnees.get("License-Expression"):
        return metadonnees["License-Expression"].strip()
    # Sinon, toutes les licences déclarées (champ License s'il est court,
    # classificateurs) : il faudra que chacune soit autorisée.
    declarees = {CLASSIFICATEURS.get(c, c) for c in
                 (c.split("::")[-1].strip() for c in metadonnees.get_all("Classifier") or []
                  if c.startswith("License ::"))}
    licence = (metadonnees.get("License") or "").strip()
    if licence and "\n" not in licence:                    # (pas le texte complet d'une licence)
        declarees.add(licence)
    return " AND ".join(sorted(declarees)) or "inconnue"


def licence_autorisee(expression: str) -> bool:
    if expression in LICENCES_AUTORISEES:                   # y compris « domaine public »
        return True
    identifiants = [m for m in re.split(r"\s+|\(|\)", expression) if m and m not in ("AND", "OR")]
    return bool(identifiants) and all(i in LICENCES_AUTORISEES for i in identifiants)


def entete_c(source: str) -> str:
    """Premier commentaire /* … */ d'un fichier C, sans ses astérisques."""
    debut = source.index("/*")
    lignes = source[debut + 2:source.index("*/", debut)].splitlines()
    return "\n".join(re.sub(r"^\s*\*? ?", "", ligne) for ligne in lignes).strip() + "\n"


def licences_python(dossier: Path, licences: Path, problemes: list) -> list:
    """Textes de licence de Python et de ses composants ; chaque composant de
    l'inventaire SPDX et chaque DLL doit être connu, avec son texte."""
    shutil.copy2(dossier / "python" / "LICENSE.txt", licences / "Python.txt")
    shutil.copy2(TELECHARGEMENTS / PYTHON_SBOM, licences / "Python-composants.spdx.json")
    for fichier, chemin, attendue in TEXTES_CPYTHON:
        source = telecharger(f"{CPYTHON}/{chemin}", f"cpython-{PYTHON_VERSION}-{Path(chemin).name}", attendue)
        texte = source.read_text(encoding="utf-8")
        (licences / fichier).write_text(entete_c(texte) if chemin.endswith(".c") else texte, encoding="utf-8")
    (licences / DOMAINE_PUBLIC).write_text(TEXTE_DOMAINE_PUBLIC, encoding="utf-8")

    inventaire = json.loads((TELECHARGEMENTS / PYTHON_SBOM).read_text(encoding="utf-8"))
    versions = {}
    for paquet in inventaire["packages"]:
        versions.setdefault(paquet["name"], []).append(paquet.get("versionInfo", "")[:12])
    fichiers = {f.name.lower() for f in (dossier / "python").iterdir()}
    with zipfile.ZipFile(dossier / "python" / "python314.zip") as zip_:
        fichiers |= {n.lower() for n in zip_.namelist()}
    for nom in ABSENTS_DU_PAQUET:
        if any(nom in f for f in fichiers if f.endswith((".dll", ".pyd")) or f.startswith(("tkinter/", "tcl"))):
            problemes.append(f"Python : {nom} est présent dans le paquet, sans licence prévue")
    utilises = set(versions) - ABSENTS_DU_PAQUET | {"Microsoft"}
    for dll in sorted(f for f in fichiers if f.endswith(".dll")):
        if dll not in DLL_PYTHON:
            problemes.append(f"Python : {dll} n'a pas de composant ni de licence connus")
        else:
            utilises.add(DLL_PYTHON[dll])

    composants = []
    for nom in ["CPython"] + sorted(utilises - {"CPython"}, key=str.lower):
        if nom not in COMPOSANTS_PYTHON:
            problemes.append(f"Python : composant « {nom} » sans licence connue")
            continue
        licence, fichier, repere = COMPOSANTS_PYTHON[nom]
        if repere not in (licences / fichier).read_text(encoding="utf-8"):
            problemes.append(f"Python : texte de licence de {nom} introuvable dans {fichier}")
        if not licence_autorisee(licence):
            problemes.append(f"Python : {nom}, licence « {licence} » hors de la liste autorisée")
        libelle = f"{nom} {', '.join(versions[nom])}" if nom in versions else nom
        if nom == "Microsoft":
            libelle = "Environnement d'exécution Microsoft Visual C++"
        composants.append((libelle if nom == "CPython" else f"  {libelle}", licence, fichier))
    return composants


def rassembler_licences(dossier: Path) -> list:
    """LICENCES\\ : textes de licence, et la liste des composants. Échoue si un
    composant n'a pas de texte ou une licence non autorisée."""
    licences = dossier / "LICENCES"
    licences.mkdir()
    composants = [("Colomb", "AGPL-3.0-or-later", "Colomb.txt")]
    shutil.copy2(DEPOT / "LICENSE", licences / "Colomb.txt")
    problemes = []
    composants += licences_python(dossier, licences, problemes)

    site_packages = dossier / "python" / "Lib" / "site-packages"
    for info in sorted(site_packages.glob("*.dist-info")):
        metadonnees = Parser().parsestr((info / "METADATA").read_text(encoding="utf-8"))
        nom, version = metadonnees["Name"], metadonnees["Version"]
        cle = re.sub(r"[-_.]+", "-", nom).lower()
        licence = licence_du_paquet(cle, metadonnees)
        textes = [f for f in info.rglob("*") if f.is_file() and FICHIER_LICENCE.search(f.name)]
        if not textes:
            problemes.append(f"{nom} {version} : aucun texte de licence")
        if not licence_autorisee(licence):
            problemes.append(f"{nom} {version} : licence « {licence} » hors de la liste autorisée")
        destination = licences / "paquets" / f"{nom}-{version}"
        for texte in textes:
            relatif = texte.relative_to(info)
            if relatif.parts[0] == "licenses":
                relatif = Path(*relatif.parts[1:])
            (destination / relatif).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(texte, destination / relatif)
        composants.append((f"{nom} {version}", licence, f"paquets/{nom}-{version}/"))

    for nom, licence, chemin in COMPOSANTS_PAGES:
        fichier = f"pages/{nom.replace(' ', '-')}.txt"
        (licences / fichier).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(DEPOT / chemin, licences / fichier)
        if REPERES_PAGES[licence] not in (licences / fichier).read_text(encoding="utf-8").lower():
            problemes.append(f"{nom} : le fichier {chemin} n'est pas le texte de la licence {licence}")
        composants.append((nom, licence, fichier))
    if problemes:
        raise SystemExit("Licences : construction refusée.\n  " + "\n  ".join(problemes))

    largeur = max(len(c[0]) for c in composants)
    largeur_licence = max(len(c[1]) for c in composants)
    lignes = ["Colomb et les composants qu'il contient, chacun sous sa propre licence.",
              "Copyright (C) 2025-2026 Fred Tourneur. Colomb : GNU Affero General Public License,",
              "version 3 ou (à votre choix) toute version ultérieure. Code source :",
              "https://github.com/FredeHyeres/Colomb", "",
              f"{'Composant':<{largeur}}  {'Licence':<{largeur_licence}}  Texte (dans ce dossier)", ""]
    for nom, licence, chemin in composants:
        lignes.append(f"{nom:<{largeur}}  {licence:<{largeur_licence}}  {chemin}")
    (licences / "LISEZMOI.txt").write_text("\r\n".join(lignes) + "\r\n", encoding="utf-8-sig")
    return composants


# ── Construction ─────────────────────────────────────────────────────────────

def construire(dossier: Path) -> None:
    if dossier.exists():
        shutil.rmtree(dossier)
    dossier.mkdir(parents=True)

    etape(f"Python {PYTHON_VERSION} embarquable (empreinte vérifiée)")
    archive = telecharger(PYTHON_URL, PYTHON_ZIP, PYTHON_SHA256)
    telecharger(PYTHON_SBOM_URL, PYTHON_SBOM, PYTHON_SBOM_SHA256)
    python = dossier / "python"
    with zipfile.ZipFile(archive) as zip_:
        zip_.extractall(python)
    # Chemins du Python embarqué, et eux seuls : bibliothèque standard, ce
    # dossier, le code de Colomb, ses dépendances. Le fichier ._pth écarte
    # PYTHONPATH, PYTHONHOME et le registre. Pas de « import site » : il
    # ajouterait, avant Lib\site-packages, les paquets installés par
    # l'utilisateur pour son propre Python 3.14 (pip install --user, dans
    # %APPDATA%\Python\Python314), qui remplaceraient ceux de Colomb.
    (python / "python314._pth").write_text("python314.zip\n.\n..\\backend\nLib\\site-packages\n",
                                           encoding="utf-8")

    etape("Dépendances du mode bureau (empreintes vérifiées)")
    installer_paquets(ICI / "dependances-bureau.txt", python / "Lib" / "site-packages")

    etape("Code de Colomb")
    suivis = [f for f in fichiers_suivis("backend", "frontend") if not f.startswith(EXCLUS)]
    nombre = copier(suivis, dossier)
    shutil.copy2(DEPOT / "LICENSE", dossier / "LICENSE")
    modifies = subprocess.run(["git", "status", "--porcelain", "backend", "frontend"], cwd=DEPOT,
                              capture_output=True, text=True).stdout.strip()
    if modifies:
        print("  Attention : fichiers modifiés ou non suivis (les fichiers suivis sont copiés tels quels) :\n"
              + "\n".join(f"    {l}" for l in modifies.splitlines()))
    etape(f"  {nombre} fichiers ; compilation en .pyc de Colomb et des paquets (vérifiés par empreinte)")
    # -s : chemins enregistrés relatifs au dossier (backend\main.py), jamais celui
    # de la machine de construction ; Python les remplace au chargement par le
    # vrai chemin du fichier source.
    subprocess.run([str(python / "python.exe"), "-m", "compileall", "-q", "-j", "0",
                    "--invalidation-mode", "checked-hash", "-s", str(dossier),
                    str(dossier / "backend"), str(python / "Lib" / "site-packages")], check=True)

    etape("Licences")
    composants = rassembler_licences(dossier)
    etape(f"  {len(composants)} composants, tous sous une licence autorisée, avec leur texte")


# Importe toute l'application (mode bureau) et donne les chemins de recherche
# et les fichiers de tous les modules chargés.
INVENTAIRE_MODULES = """
import json, sys
import colomb_bureau, main  # noqa: F401
fichiers = sorted({f for m in list(sys.modules.values()) if (f := getattr(m, "__file__", None))})
print(json.dumps({"chemins": sys.path, "fichiers": fichiers, "site": "site" in sys.modules}))
"""


def environnement_isole(local: str) -> dict:
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("COLOMB_", "POSTGRES_", "DATABASE_URL", "PYTHON"))}
    env.update(LOCALAPPDATA=local, COLOMB_SANS_DIALOGUE="1", COLOMB_LANGUE="fr")
    return env


def verifier(dossier: Path) -> None:
    """Vérifie que le Python du dossier ne charge que des modules du dossier
    (jamais ceux d'un Python de l'utilisateur), puis démarre le Colomb
    construit (pythonw.exe, sans fenêtre, données dans un dossier temporaire),
    vérifie qu'il répond avec la bonne version et l'arrête par « Quitter Colomb »."""
    verifier_dll(dossier)
    verifier_chemins(dossier)
    etape("Vérification : modules chargés par le Python du dossier")
    racine = str(dossier.resolve()).lower() + os.sep
    with tempfile.TemporaryDirectory() as local:
        env = environnement_isole(local)
        env["PYTHONPATH"] = str(DEPOT / "backend")          # doit être ignoré
        env["COLOMB_MODE"] = "bureau"
        sortie = subprocess.run([str(dossier / "python" / "python.exe"), "-c", INVENTAIRE_MODULES],
                                cwd=local, env=env, capture_output=True, text=True, encoding="utf-8")
    if sortie.returncode != 0:
        raise SystemExit(f"L'application ne s'importe pas avec le Python du dossier :\n{sortie.stderr}")
    inventaire = json.loads(sortie.stdout.strip().splitlines()[-1])
    dehors = [c for c in inventaire["chemins"] + inventaire["fichiers"]
              if not str(Path(c).resolve()).lower().startswith(racine)]
    if dehors or inventaire["site"]:
        raise SystemExit("Le Python du dossier charge des modules hors du dossier :\n  " + "\n  ".join(dehors))
    etape(f"  {len(inventaire['fichiers'])} modules, tous dans le dossier")

    etape("Vérification : démarrage du Colomb construit")
    version = (dossier / "backend" / "VERSION").read_text(encoding="utf-8").strip()
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    with tempfile.TemporaryDirectory() as local:
        env = environnement_isole(local)
        processus = subprocess.Popen([str(dossier / "python" / "pythonw.exe"), "backend\\colomb_bureau.py",
                                      "--port", str(port), "--sans-navigateur"], cwd=dossier, env=env)
        try:
            en_cours = Path(local) / "Colomb" / "colomb-en-cours.json"
            limite = time.monotonic() + 90
            while not en_cours.is_file():
                if processus.poll() is not None or time.monotonic() > limite:
                    journal = Path(local) / "Colomb" / "journaux" / "colomb.log"
                    raise SystemExit("Le Colomb construit n'a pas démarré.\n"
                                     + (journal.read_text(encoding="utf-8") if journal.is_file() else ""))
                time.sleep(0.2)
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=10) as reponse:
                sante = json.load(reponse)
            programme = Path(json.loads(en_cours.read_text(encoding="utf-8"))["programme"])
            if sante.get("version") != version or sante.get("mode") != "bureau":
                raise SystemExit(f"Réponse inattendue : {sante}")
            if programme.resolve() != (dossier / "python" / "pythonw.exe").resolve():
                raise SystemExit(f"Colomb ne tourne pas avec le Python du dossier : {programme}")
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=10) as reponse:
                accueil = reponse.read().decode("utf-8")
            if "js/config.js" not in accueil:
                raise SystemExit("La page d'accueil de Colomb n'est pas servie.")
            requete = urllib.request.Request(f"http://127.0.0.1:{port}/api/bureau/quitter", method="POST",
                                             data=b"", headers={"Origin": f"http://127.0.0.1:{port}"})
            urllib.request.urlopen(requete, timeout=10).close()
            if processus.wait(timeout=30) != 0:
                raise SystemExit(f"Arrêt inattendu (code {processus.returncode})")
        finally:
            if processus.poll() is None:
                processus.kill()
                processus.wait()
    etape(f"  Colomb {version} a démarré avec pythonw.exe du dossier, a servi sa page d'accueil, "
          "puis s'est arrêté proprement")


def essai(dossier: Path) -> int:
    """Copie d'essai avec pytest, et toute la suite de tests avec ce Python."""
    copie = dossier.with_name(dossier.name + "-essai")
    etape(f"Copie d'essai : {copie.relative_to(DEPOT)}")
    if copie.exists():
        shutil.rmtree(copie)
    shutil.copytree(dossier, copie)
    site_packages = copie / "python" / "Lib" / "site-packages"
    shutil.rmtree(site_packages / "__pycache__", ignore_errors=True)   # pip --target ne le complète pas
    installer_paquets(ICI / "dependances-essai.txt", site_packages)
    copier([f for f in fichiers_suivis("backend/tests", "backend/pytest.ini")], copie)
    copier(list(POUR_LES_TESTS), copie)
    etape("Suite de tests avec le Python embarqué")
    env = {k: v for k, v in os.environ.items() if not k.startswith(("COLOMB_", "PYTHON"))}
    env["PYTHONIOENCODING"] = "utf-8"
    return subprocess.run([str(copie / "python" / "python.exe"), "-m", "pytest", "-q", "-p", "no:cacheprovider"],
                          cwd=copie / "backend", env=env).returncode


# Inno Setup : version figée (installateur/LISEZMOI.md pour l'installer).
INNO_SETUP_VERSION = "7.1.1"
INNO_SETUP = DEPOT / ".outils" / f"InnoSetup-{INNO_SETUP_VERSION}" / "ISCC.exe"

# Page de licence de l'installateur : présentation dans la langue choisie,
# puis le texte officiel (anglais) de la GNU AGPL.
PRESENTATION_LICENCE = {
    "fr": """Colomb {version}
Copyright (C) 2025-2026 Fred Tourneur

Colomb est un logiciel libre : vous pouvez le redistribuer et le modifier selon les termes de la GNU Affero General Public License, version 3 ou (à votre choix) toute version ultérieure, publiée par la Free Software Foundation.

Colomb est distribué dans l'espoir qu'il sera utile, mais SANS AUCUNE GARANTIE.

Vous n'avez pas à accepter cette licence pour installer ou utiliser Colomb : elle fixe vos droits si vous le copiez, le modifiez ou le redistribuez.

Code source : https://github.com/FredeHyeres/Colomb

Colomb contient d'autres logiciels libres (Python, bibliothèques, polices), chacun sous sa propre licence : la liste et les textes sont dans le dossier LICENCES du programme installé.

Texte officiel de la licence (en anglais) :
""",
    "nl": """Colomb {version}
Copyright (C) 2025-2026 Fred Tourneur

Colomb is vrije software: u mag het verspreiden en wijzigen onder de voorwaarden van de GNU Affero General Public License, versie 3 of (naar uw keuze) een latere versie, gepubliceerd door de Free Software Foundation.

Colomb wordt verspreid in de hoop dat het nuttig is, maar ZONDER ENIGE GARANTIE.

U hoeft deze licentie niet te aanvaarden om Colomb te installeren of te gebruiken: ze bepaalt uw rechten als u het kopieert, wijzigt of verspreidt.

Broncode: https://github.com/FredeHyeres/Colomb

Colomb bevat andere vrije software (Python, bibliotheken, lettertypen), elk onder een eigen licentie: de lijst en de teksten staan in de map LICENCES van het geïnstalleerde programma.

Officiële tekst van de licentie (in het Engels):
""",
    "en": """Colomb {version}
Copyright (C) 2025-2026 Fred Tourneur

Colomb is free software: you can redistribute it and/or modify it under the terms of the GNU Affero General Public License as published by the Free Software Foundation, either version 3 of the License, or (at your option) any later version.

Colomb is distributed in the hope that it will be useful, but WITHOUT ANY WARRANTY.

You do not need to accept this license to install or use Colomb: it sets out your rights if you copy, modify or redistribute it.

Source code: https://github.com/FredeHyeres/Colomb

Colomb includes other free software (Python, libraries, fonts), each under its own license: the list and the texts are in the LICENCES folder of the installed program.

Official text of the license:
""",
}


def compiler_installateur(dossier: Path, version: str) -> Path:
    """dist\\Colomb-Setup-<version>.exe, à partir du dossier installable."""
    iscc = Path(os.environ.get("COLOMB_ISCC") or INNO_SETUP)
    if not iscc.is_file():
        raise SystemExit(f"Inno Setup {INNO_SETUP_VERSION} introuvable : {iscc}\n"
                         "Voir installateur/LISEZMOI.md (ou la variable COLOMB_ISCC).")
    etape(f"Installateur : Inno Setup ({iscc})")
    textes = DIST / f"Colomb-{version}-textes-installateur"
    if textes.exists():
        shutil.rmtree(textes)
    textes.mkdir(parents=True)
    agpl = (DEPOT / "LICENSE").read_text(encoding="utf-8")
    for langue, presentation in PRESENTATION_LICENCE.items():
        texte = presentation.format(version=version) + "\n" + agpl
        (textes / f"licence-{langue}.txt").write_text(texte.replace("\r\n", "\n").replace("\n", "\r\n"),
                                                      encoding="utf-8-sig", newline="")
    sortie = DIST / f"Colomb-Setup-{version}.exe"
    sortie.unlink(missing_ok=True)
    resultat = subprocess.run([str(iscc), "--quiet", "--messages-jsonl", f"--define=Version={version}",
                               f"--define=Source={dossier}", f"--define=Textes={textes}",
                               f"--output-dir={DIST}", str(ICI / "colomb.iss")],
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
    messages = []
    for ligne in (resultat.stdout + "\n" + resultat.stderr).splitlines():
        try:
            message = json.loads(ligne)
            messages.append((message.get("severity"), message.get("message")))
        except ValueError:
            if ligne.strip():
                messages.append(("texte", ligne.strip()))
    # Erreurs et avertissements (message manquant dans une traduction, etc.) : refusés.
    if resultat.returncode != 0 or not sortie.is_file() or any(g != "texte" for g, _ in messages):
        sortie.unlink(missing_ok=True)
        raise SystemExit(f"Inno Setup (code {resultat.returncode}) :\n"
                         + "\n".join(f"  {texte}" for _, texte in messages))
    etape(f"  {sortie.name} : {sortie.stat().st_size / 1e6:.0f} Mo, SHA-256 {empreinte(sortie)}")
    return sortie


def main(argv=None) -> int:
    options = argparse.ArgumentParser(description="Construit le dossier installable de Colomb.")
    options.add_argument("--essai", action="store_true", help="puis lance les tests avec le Python embarqué")
    options.add_argument("--installateur", action="store_true", help="puis compile l'installateur (Inno Setup)")
    options.add_argument("--identique-au-depot", action="store_true",
                         help="refuse de construire si un fichier diffère du dépôt, octet pour octet "
                              "(fins de ligne comprises) ; utilisé par GitHub Actions")
    args = options.parse_args(argv)
    if sys.platform != "win32" or sys.version_info[:2] != (3, 14):
        raise SystemExit("construire.py se lance sous Windows avec Python 3.14 (.venv\\Scripts\\python).")
    version = (DEPOT / "backend" / "VERSION").read_text(encoding="utf-8").strip()
    dossier = DIST / f"Colomb-{version}"
    print(f"Colomb {version} → {dossier.relative_to(DEPOT)}", flush=True)
    if args.identique_au_depot:
        verifier_identique_au_depot()
    construire(dossier)
    verifier(dossier)
    taille = sum(f.stat().st_size for f in dossier.rglob("*") if f.is_file())
    print(f"Dossier prêt : {dossier} ({taille / 1e6:.0f} Mo)", flush=True)
    if args.installateur:
        compiler_installateur(dossier, version)
    if args.essai:
        code = essai(dossier)
        print("Tests avec le Python embarqué : " + ("réussis" if code == 0 else f"ÉCHEC (code {code})"))
        return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
