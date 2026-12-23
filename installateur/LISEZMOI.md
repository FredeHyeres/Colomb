# Dossier installable de Colomb (Windows)

Ce dossier construit `dist\Colomb-<version>\` : Colomb prêt à copier sur un
ordinateur Windows 10 ou 11 (64 bits), sans Python ni Docker installés.
L'installateur (étape suivante) copiera ce dossier dans
`%LOCALAPPDATA%\Programs\Colomb\` ; les données restent dans
`%LOCALAPPDATA%\Colomb\`.

## Construire

Depuis la racine du dépôt, avec l'environnement `.venv` en Python 3.14 (voir
le README, mode bureau) :

```powershell
.venv\Scripts\python installateur\construire.py
```

Le script :

1. télécharge le Python embarquable officiel de python.org (une seule fois,
   dans `.outils\telechargements\`) et vérifie son empreinte SHA-256 ;
2. installe les dépendances de `dependances-bureau.txt`, chacune vérifiée par
   son empreinte (`--require-hashes`), paquets déjà compilés uniquement ;
3. copie le code de Colomb suivi par git (`backend\` sans les tests ni ce qui
   ne sert qu'à Docker, `frontend\`) et le compile en `.pyc` ;
4. rassemble les licences dans `LICENCES\` (résumé dans `LICENCES\LISEZMOI.txt`)
   et refuse la construction si un composant n'a pas de texte de licence ou une
   licence hors de la liste autorisée. Sont contrôlés : chaque paquet installé
   (licence et textes lus dans ses métadonnées) ; chaque composant de Python,
   d'après l'inventaire SPDX publié par python.org, et chaque DLL de son paquet
   (textes pris dans le `LICENSE.txt` de Python et, pour OpenSSL, expat,
   mpdecimal, zlib-ng et HACL\*, dans les sources de CPython à la même version,
   empreintes vérifiées) ; les bibliothèques et polices des pages ;
5. vérifie que le Python du dossier ne charge que des modules du dossier,
   puis démarre le Colomb construit avec son `pythonw.exe` (données dans un
   dossier temporaire), vérifie sa version et sa page d'accueil, et l'arrête.

Le Python du dossier ne voit que ses propres chemins (`python\python314._pth`) :
ni `PYTHONPATH`, ni le registre, ni les paquets qu'un utilisateur aurait
installés pour son propre Python 3.14 (`pip install --user`). Pour cela, le
fichier `._pth` n'a pas de ligne `import site`, qui les ajouterait avant ceux
de Colomb.

Avec `--essai`, il fait ensuite une copie `dist\Colomb-<version>-essai\`, y
ajoute pytest (`dependances-essai.txt`) et les tests, et lance toute la suite
avec le Python embarqué. Cette copie n'est jamais distribuée.

```powershell
.venv\Scripts\python installateur\construire.py --essai
```

## Contenu

| | |
|---|---|
| `python\` | Python embarquable de python.org (`python.exe` et `pythonw.exe` signés par la Python Software Foundation) |
| `python\Lib\site-packages\` | dépendances du mode bureau (sans asyncpg, psycopg2, alembic ni pytest) |
| `backend\`, `frontend\` | Colomb, en fichiers lisibles |
| `LICENSE` | licence de Colomb (GNU AGPL v3 ou ultérieure) |
| `LICENCES\` | licences de Python et de ses composants, de chaque paquet, des bibliothèques et polices des pages |

Lancement sans fenêtre : `python\pythonw.exe backend\colomb_bureau.py`.

Aucun exécutable fait maison : les seuls `.exe` sont ceux de python.org (les
lanceurs `.exe` que pip crée pour les commandes des paquets sont retirés).

## Mettre à jour

- **Une dépendance** : changer sa version dans `backend\requirements.txt` et
  dans `dependances-bureau.in` (ou `dependances-essai.in`), puis
  `.venv\Scripts\python installateur\figer.py`, qui réécrit les deux fichiers
  `.txt` avec les empreintes. Un test vérifie que les versions concordent.
- **Python** : changer `PYTHON_VERSION`, `PYTHON_SHA256` (page de la version
  sur python.org, « Windows embeddable package (64-bit) »),
  `PYTHON_SBOM_SHA256` et les empreintes de `TEXTES_CPYTHON` dans
  `construire.py`, l'image du `Dockerfile` et l'environnement `.venv`. Un test
  vérifie que la version est la même partout ; la construction signale tout
  nouveau composant de Python à ajouter à `COMPOSANTS_PYTHON`.
