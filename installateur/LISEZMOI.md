# Installateur Windows de Colomb

Ce dossier construit `dist\Colomb-<version>\` : Colomb prêt à copier sur un
ordinateur Windows 10 ou 11 (64 bits), sans Python ni Docker installés ; puis
l'installateur `dist\Colomb-Setup-<version>.exe` (Inno Setup), qui copie ce
dossier dans `%LOCALAPPDATA%\Programs\Colomb\`. Les données restent dans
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
5. lit la table d'importation (et celle des importations différées) de chaque
   `.pyd`, `.dll` et `.exe` du dossier, et refuse la construction si une DLL
   demandée ne serait pas trouvée sur un PC neuf : elle doit être à côté du
   fichier, dans `python\` (dossier de `python.exe`), ou faire partie de
   Windows 10 de base (liste `DLL_WINDOWS` de `construire.py`, chaque nom
   vérifié). Les DLL de Visual C++ (`msvcp140.dll`, `vcruntime140.dll`…) ne font
   pas partie de Windows : `vcruntime140.dll` et `vcruntime140_1.dll` sont
   livrées par python.org dans `python\`, et aucun module n'a besoin de
   `msvcp140.dll` (greenlet n'importe que `python314.dll` et `KERNEL32.dll`).
   Un PC qui a déjà le redistribuable Visual C++ (le vôtre, les machines de
   GitHub) ne révèlerait pas un oubli : ce contrôle ne dépend pas du PC ;
6. vérifie que le Python du dossier ne charge que des modules du dossier,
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

## Installateur

### Inno Setup

L'installateur est compilé avec Inno Setup 7.1.1 (jrsoftware.org, licence
permissive), installé en mode portable dans `.outils\InnoSetup-7.1.1\`, sans
droits administrateur, sans entrée dans « Applications installées » ni
raccourci (il suffit d'effacer le dossier pour le retirer) :

```bat
curl -L -o innosetup-7.1.1-x64.exe https://github.com/jrsoftware/issrc/releases/download/is-7_1_1/innosetup-7.1.1-x64.exe
certutil -hashfile innosetup-7.1.1-x64.exe SHA256
innosetup-7.1.1-x64.exe /PORTABLE=1 /CURRENTUSER /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR="%CD%\.outils\InnoSetup-7.1.1"
```

Empreinte SHA-256 attendue :
`8a5a6711c3766a6e5fb74f280ba0e3551e719ce94538d901fdbd1f8f9920b3f0`. Ailleurs,
la variable `COLOMB_ISCC` peut indiquer un autre `ISCC.exe`.

### Compiler

```powershell
.venv\Scripts\python installateur\construire.py --installateur
```

construit le dossier, écrit la page de licence dans chaque langue
(présentation de la licence de Colomb, puis texte officiel de la GNU AGPL),
et compile `colomb.iss` en `dist\Colomb-Setup-<version>.exe`. La version est
celle de `backend\VERSION`.

### Ce que fait l'installateur

- **Sans droits administrateur**, pour l'utilisateur seulement :
  `%LOCALAPPDATA%\Programs\Colomb\`, entrée « Colomb » (éditeur Fred
  Tourneur) dans « Applications installées ».
- **Langues** : français, néerlandais, anglais (traductions officielles
  d'Inno Setup) ; celle de Windows est proposée. Le premier lancement de
  Colomb (assistant, messages) reprend la langue choisie
  (`langue-installation.txt`).
- **Licence** : la page « Licence » affiche la GNU AGPL ; elle n'a pas à être
  acceptée pour installer ou utiliser Colomb (article 9 de la licence). Les
  licences des composants sont dans `LICENCES\`.
- **Raccourcis** : menu Démarrer, et bureau (coché par défaut) ; ils lancent
  `pythonw.exe` (pas de fenêtre noire), avec l'icône de Colomb.
- **Mise à jour**, même Colomb ouvert : l'installateur lit
  `colomb-en-cours.json` dans le dossier de données et demande à ce Colomb de
  se fermer par son adresse « Quitter ». Tout autre Colomb lancé depuis le
  dossier du programme (ouvert sur un autre dossier de données, ou qui
  démarre encore) reçoit la commande « Quitter Colomb » de la fenêtre cachée
  de son icône. L'installateur attend 30 secondes, et ne force l'arrêt que
  d'un Colomb lancé depuis le dossier du programme (un autre processus, qui
  ne bloque aucun de ses fichiers, est laissé tel quel) ; il supprime les
  anciens fichiers du programme, copie les nouveaux et relance Colomb s'il
  était ouvert. Une version plus ancienne que celle installée est refusée.
- **Désinstallation** : arrête Colomb de la même façon, retire le programme,
  les raccourcis et l'entrée d'« Applications installées ». **Les données sont
  toujours conservées** : ni l'installateur ni le désinstalleur n'ont de code
  qui les supprime. Si des fichiers du programme n'ont pas pu être supprimés
  (bloqués par un antivirus, par exemple), le message final le dit et donne
  le dossier, au lieu d'annoncer seulement que Colomb est désinstallé.
- **Journal de la désinstallation** : celui d'Inno Setup quand elle est lancée
  depuis « Applications installées » (`UninstallLogging`), et toujours le sien,
  complété à chaque désinstallation : `%TEMP%\Colomb - journal de
  désinstallation.txt` (Colomb trouvés et arrêtés, fichiers restés).
- **Dossier d'installation** : vide, absent, ou celui où Colomb est déjà
  installé ; sinon refusé, pour que les suppressions de l'installateur ne
  touchent jamais à d'autres fichiers. Une exception, pour réinstaller après
  une désinstallation incomplète : le dossier par défaut
  (`%LOCALAPPDATA%\Programs\Colomb`) est accepté s'il ne contient que des
  restes de Colomb (`python`, `backend`, `frontend`, `LICENCES`, `LICENSE`,
  `langue-installation.txt`, `unins000.*`) ; un seul autre élément, ou un
  dossier qui est un lien ou une jonction, et il est refusé.
- L'identifiant `AppId` de `colomb.iss` ne doit jamais changer : c'est lui qui
  fait d'une nouvelle installation une mise à jour.

### Essayer sans toucher à ses données

```powershell
.venv\Scripts\python installateur\essayer_installateur.py
```

installe dans `.outils\essais installateur\Programmes d'essai été\Colomb\`
(espaces, accents, apostrophe), avec les données dans un dossier d'essai
(`COLOMB_DATA_DIR`) et un autre port, puis enchaîne : installation en
néerlandais, Colomb qui ne répond pas (arrêt forcé ou laissé tel quel),
premier lancement, refus d'une version plus ancienne, mise à jour
Colomb ouvert, désinstallation Colomb ouvert (avec, chaque fois, un autre
Colomb du programme ouvert sur un autre dossier de données), mise à jour
avec un seul Colomb ouvert que `colomb-en-cours.json` ne désigne plus. Puis,
dans le dossier par défaut : désinstallation avec un seul Colomb ouvert sur
un autre dossier de données et un fichier bloqué (désinstallation
incomplète), réinstallation refusée s'il reste un fichier inconnu, acceptée
avec les seuls restes de Colomb, dossier par défaut en jonction refusé ; et
un dossier choisi ailleurs avec des restes, refusé. Il refuse de démarrer si
votre Colomb est ouvert ou déjà installé, ou si le dossier par défaut existe
(il ne tourne donc que sur une machine neuve, comme chez GitHub), ne lance
jamais les raccourcis, relève chaque fichier de `%LOCALAPPDATA%\Colomb\`
avant l'essai (sans rien y écrire) et échoue si un seul a changé après.

## Fabrication par GitHub Actions

Le fichier `.github/workflows/colomb.yml` refait tout cela sur les machines de
GitHub (`ubuntu-26.04`, `windows-2025`), à chaque pull request vers `main`
et à chaque envoi sur `main` :

1. **Suite Docker/PostgreSQL** (Linux) : image construite avec
   `backend/dockerfile`, PostgreSQL 16 jetable (mot de passe tiré au hasard,
   masqué), toute la suite dans l'image ;
2. **Suite du mode bureau** (Windows) : `.venv` comme dans le README,
   toute la suite ; Inno Setup y est installé pour le test qui compile un
   mini-installateur (`DossierAccepte` sur des dossiers et jonctions d'essai),
   qui échoue au lieu d'être sauté si Inno Setup manque
   (`COLOMB_ISCC_OBLIGATOIRE=1`) ;
3. **Installateur** (Windows) : `construire.py --identique-au-depot
   --installateur --essai`, puis `essayer_installateur.py` sur la machine
   neuve de GitHub (aucune donnée de Colomb n'y existe).

L'installateur obtenu est gardé **7 jours** dans l'onglet « Actions » de
GitHub (page de l'exécution, « Artifacts »), sous le nom
`Colomb-Setup-<version>-essai-<début du commit>` : le fichier `.exe` qu'il
contient porte le même nom, avec son `.sha256`. Ce n'est jamais une version
publiée. Pour une pull request, le commit est celui de la branche, pas le
commit de fusion que GitHub fabrique ; une tâche « brouillon à blanc »
prépare aussi les notes de version et montre la commande de publication,
sans rien envoyer.

### Publier une version

Quand `main` contient la version voulue (`backend\VERSION`, par exemple
4.1.0) et ses notes, écrites à la main dans `notes-de-version\4.1.0.md`
(en français simple, avec un résumé en néerlandais et en anglais), dans
l'invite de commandes, depuis le dépôt à jour sur `main` :

```bat
git tag -a v4.1.0 -m "Colomb 4.1.0"
git push origin v4.1.0
```

GitHub refuse alors de publier si l'étiquette n'est pas `v` + le contenu de
`backend\VERSION`, si son commit n'est pas dans `main` ou si une version
GitHub (publiée ou brouillon) existe déjà pour elle (`installateur/brouillon.sh`,
historique complet), ou si les notes de la version manquent (refusé aussi par
le brouillon à blanc des pull requests). Sinon il relance tous les tests, puis
crée une version GitHub **en brouillon** avec `Colomb-Setup-<version>.exe`, son
`.sha256` et une attestation de provenance ; ses notes sont celles du fichier
(sans son titre), suivies d'un bloc technique ajouté automatiquement
(installateur, empreinte, provenance, SmartScreen). Rien n'est publié : relire
le brouillon (onglet « Releases »), puis « Publish release ». Aucune étiquette n'est créée, déplacée ou supprimée par GitHub
Actions, et les versions existantes ne sont pas modifiées.

Vérifier un installateur téléchargé : `certutil -hashfile
Colomb-Setup-4.1.0.exe SHA256` (empreinte des notes), et sa provenance avec
GitHub CLI : `gh attestation verify Colomb-Setup-4.1.0.exe -R
FredeHyeres/Colomb`.

### Sécurité

- Droits en lecture seule partout ; seule la tâche « brouillon » peut créer
  une version (et signer l'attestation). Pas de `pull_request_target` : une
  pull request venue d'un autre compte n'a ni droit d'écriture ni secret.
  Aucun secret n'est utilisé.
- Actions externes : celles de GitHub seulement (`checkout`,
  `upload-artifact`, `download-artifact`, `attest`), figées par leur empreinte
  de commit (un test le vérifie). L'extraction ne garde pas le jeton.
- Python : paquet zip officiel de python.org (empreinte publiée par python.org
  dans `index-windows.json`, signature de la Python Software Foundation
  vérifiée), extrait sans installation. Inno Setup : lien de jrsoftware.org,
  empreinte ci-dessus, signature « Pyrsys B.V. » vérifiée, mode portable
  (`.github/actions/outils-windows/action.yml`).
- Fins de ligne : Git pour Windows convertirait les fichiers en CRLF à
  l'extraction ; les machines Windows extraient sans conversion
  (`core.autocrlf false`) et `--identique-au-depot` refuse de construire si un
  seul fichier livré, testé ou comparé par empreinte diffère du dépôt.
- Aucun fichier écrit par la construction ne contient un chemin de la
  machine qui construit (vérifié à chaque construction) : les `.pyc`
  enregistrent des chemins relatifs (`backend\main.py`). Les fichiers repris
  tels quels de paquets vérifiés (roues PyPI, archive de python.org) ne sont
  pas concernés, à condition que leur contenu soit identique à leur empreinte
  d'origine (RECORD du paquet, archive) : compilés ailleurs, ils peuvent
  contenir le chemin de la machine qui les a fabriqués (pydantic-core,
  compilé sur une machine de GitHub, contient `C:\Users\runneradmin\.cargo\…`).
- Annulation automatique d'une exécution dépassée : seulement pour les pull
  requests, jamais pour `main` ni pour une étiquette.
