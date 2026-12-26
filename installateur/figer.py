"""figer.py — Fige les dépendances du dossier installable, avec leurs empreintes.

Lit dependances-bureau.in et dependances-essai.in, résout toutes les
dépendances (y compris indirectes) pour Windows 64 bits et Python 3.14, en
paquets déjà compilés (« wheels ») uniquement, et écrit :
- dependances-bureau.txt : ce qui est installé chez l'utilisateur ;
- dependances-essai.txt  : en plus, pour les tests (pytest…).
Chaque ligne : « nom==version --hash=sha256:… ». construire.py installe avec
--require-hashes : un paquet modifié sur le serveur est refusé.

Usage (depuis la racine du dépôt, avec l'environnement .venv en Python 3.14) :
    .venv\\Scripts\\python installateur\\figer.py
"""
import hashlib
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ICI = Path(__file__).resolve().parent
CIBLE = ["--only-binary=:all:", "--platform", "win_amd64", "--python-version", "3.14",
         "--implementation", "cp", "--abi", "cp314"]
WHEEL = re.compile(r"^(?P<nom>[^-]+)-(?P<version>[^-]+)(-\d[^-]*)?-[^-]+-[^-]+-[^-]+\.whl$")


def normaliser(nom: str) -> str:
    return re.sub(r"[-_.]+", "-", nom).lower()


def resoudre(entrees) -> dict:
    """{nom normalisé: (version, empreinte)} de toutes les dépendances."""
    with tempfile.TemporaryDirectory() as dossier:
        commande = [sys.executable, "-m", "pip", "download", "--quiet", "--dest", dossier, *CIBLE]
        for entree in entrees:
            commande += ["-r", str(entree)]
        subprocess.run(commande, check=True)
        paquets = {}
        for fichier in sorted(Path(dossier).iterdir()):
            m = WHEEL.match(fichier.name)
            if m is None:
                raise SystemExit(f"Pas un paquet compilé : {fichier.name}")
            paquets[normaliser(m["nom"])] = (m["version"], hashlib.sha256(fichier.read_bytes()).hexdigest())
        return paquets


def ecrire(fichier: Path, origine: str, paquets: dict) -> None:
    lignes = [f"# Généré par installateur/figer.py à partir de {origine} : ne pas modifier à la main.",
              "# Windows 64 bits, Python 3.14, paquets compilés uniquement.", ""]
    for nom in sorted(paquets):
        version, empreinte = paquets[nom]
        lignes.append(f"{nom}=={version} --hash=sha256:{empreinte}")
    fichier.write_text("\n".join(lignes) + "\n", encoding="utf-8", newline="\n")


def main() -> int:
    if sys.version_info[:2] != (3, 14):
        raise SystemExit("figer.py se lance avec Python 3.14 (.venv\\Scripts\\python).")
    bureau = resoudre([ICI / "dependances-bureau.in"])
    ensemble = resoudre([ICI / "dependances-bureau.in", ICI / "dependances-essai.in"])
    differents = [n for n in bureau if ensemble.get(n) != bureau[n]]
    if differents:
        raise SystemExit(f"Les dépendances des tests changent des versions du mode bureau : {differents}")
    essai = {n: v for n, v in ensemble.items() if n not in bureau}
    ecrire(ICI / "dependances-bureau.txt", "dependances-bureau.in", bureau)
    ecrire(ICI / "dependances-essai.txt", "dependances-essai.in", essai)
    print(f"{len(bureau)} paquets pour le mode bureau, {len(essai)} en plus pour les tests.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
