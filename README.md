<div align="center">
  <img src="frontend/images/Logo_Colomb.png" alt="Colomb" width="120">

# Colomb — Application Colombophile

</div>

> Application web complète pour éleveurs de **pigeons voyageurs** — suivi des oiseaux, pedigrees, consanguinité, concours, santé, sport et conseils expliqués. S'installe sous **Windows** en quelques clics, ou avec **Docker** pour les utilisateurs avancés.

🌐 **[Présentation et téléchargement](https://colombier-et-basse-cour.fr/logiciels/colomb/)** sur le site Colombier et Basse-cour · 🕊️ **[Essayer la démonstration en ligne](https://demo.colombier-et-basse-cour.fr)**, sans rien installer

![Python](https://img.shields.io/badge/Python-FastAPI-blue?logo=python)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?logo=postgresql)
![Windows](https://img.shields.io/badge/Windows-installateur-0078D6)
![Docker](https://img.shields.io/badge/Deploy-Docker-2496ED?logo=docker)
![Langues](https://img.shields.io/badge/🌍%20Langues-FR%20%7C%20NL%20%7C%20EN-success)
[![Licence : AGPL-3.0-or-later](https://img.shields.io/badge/Licence-AGPL--3.0--or--later-blue)](LICENSE)


## 💾 Installer Colomb sous Windows

Pour Windows 10 et 11 (64 bits), sans droits administrateur, sans Docker et
sans connexion Internet : tout reste sur l'ordinateur.

1. **Télécharger** `Colomb-Setup-<version>.exe` sur la
   [page de la dernière version](https://github.com/FredeHyeres/Colomb/releases/latest)
   (rubrique « Assets »).
2. **Ouvrir** le fichier. Windows peut afficher « Windows a protégé votre
   ordinateur » (SmartScreen) : l'installateur n'a pas encore de signature
   numérique. Cliquer sur **Informations complémentaires**, puis
   **Exécuter quand même**. Pour vérifier le fichier, la page de la version
   donne son empreinte SHA-256 et une attestation de provenance (fabriqué par
   GitHub Actions à partir du code de ce dépôt).
3. **Suivre l'installateur** : langue (français, néerlandais, anglais),
   licence (rien à accepter), raccourci sur le Bureau (coché), puis
   « Lancer Colomb ».

**Utiliser Colomb** : raccourci « Colomb » du menu Démarrer ou du Bureau. Le
navigateur s'ouvre sur `http://127.0.0.1:8770/`, une adresse accessible
depuis cet ordinateur seulement. Une icône près de l'horloge indique que
Colomb tourne (clic droit : « Ouvrir Colomb », « Dossier des journaux »,
« Quitter Colomb »). Pour l'arrêter : « Quitter Colomb » en bas du menu ;
fermer seulement l'onglet ne l'arrête pas. Tout est expliqué dans le
[manuel](MANUEL_UTILISATION.md) (en français), aussi ouvert par « Aide » dans
Colomb.

**Sauvegarder** : « Mon Élevage », carte « Sauvegarde », **Télécharger une
sauvegarde** produit un seul fichier `.zip` (base, photos, réglages).
Copiez-le sur une clé USB : les copies automatiques de Colomb restent sur le
même disque. Ce fichier contient les coordonnées de l'éleveur et n'est pas
chiffré. Il se restaure depuis la même carte, ou au premier lancement de
Colomb sur un nouvel ordinateur.

**Mettre à jour** : « À propos » > « Vérifier les mises à jour » ouvre la page
des versions (Colomb ne se connecte jamais tout seul à Internet). Télécharger
le nouvel installateur et l'ouvrir : il ferme Colomb, le met à jour et le
relance. Les données sont conservées.

**Désinstaller** : Paramètres de Windows > Applications > Applications
installées > Colomb > Désinstaller. Le programme est retiré ; **les données
sont toujours conservées**.

**Où sont les données, et comment les effacer** : tout est dans
`%LOCALAPPDATA%\Colomb` (base `colomb.db`, photos `uploads\`, copies
`sauvegardes\`, journaux `journaux\`) ; le programme est dans
`%LOCALAPPDATA%\Programs\Colomb`. Pour effacer définitivement les données,
après avoir gardé une sauvegarde si besoin : désinstaller Colomb, taper
`%LOCALAPPDATA%` dans la barre d'adresse de l'Explorateur de fichiers, puis
supprimer le dossier `Colomb`.

> ℹ️ Vous utilisez déjà Colomb avec Docker ? Rien n'oblige à changer : la
> version Docker continue de fonctionner. Les données ne passent pas toutes
> seules de Docker à la version Windows : voir les
> [notes de la version 4.1.0](notes-de-version/4.1.0.md).

---

## Versions

| Version | Branche | Étiquette | Statut |
|---------|---------|-----------|--------|
| V4.1 (actuelle) | `main` | [v4.1.0](../../releases/tag/v4.1.0) | ✅ Installateur Windows et Docker · [notes](notes-de-version/4.1.0.md) |
| V4.0 | — | [v4.0.0](../../releases/tag/v4.0.0) | 🔒 Archivée |
| V3.3 | — | [v3.3](../../tree/v3.3) (étiquette seule, sans page de version) | 🔒 Archivée |
| V3 | `v3` | [v3.0.0](../../releases/tag/v3.0.0) | 🔒 Archivée |
| V2 | `v2` | [v2.0.0](../../releases/tag/v2.0.0) | 🔒 Archivée |
| V1 | `v1` | [v1.0.0](../../releases/tag/v1.0.0) | 🔒 Archivée |

---

## 🔧 Fonctionnalités

### ✅ V1 — Élevage (stable)

| Module | Description |
|---|---|
| 🐦 **Pigeons** | Fiche individuelle avec photo, bague, lignée, couleur, sexe, statut |
| 🌳 **Pedigree** | Arbre généalogique sur 3 générations, export PDF |
| 📄 **Fiche pigeon** | Document PDF format A5 avec performances, santé et vaccins |
| 💑 **Couples & nichées** | Suivi des accouplements et création des jeunes depuis la nichée |
| 🎨 **Lignées** | Gestion avec code couleur propagé dans toute l'interface |
| 🏆 **Performances** | Enregistrement des concours (vitesse, classement, distance) |
| 💊 **Santé** | Suivi des vaccins, traitements et visites vétérinaires |
| 🤝 **Éleveur** | Profil et coordonnées intégrés dans les exports PDF |
| 📊 **Dashboard** | Vue synthétique des statistiques de l'élevage |

### ✅ V2 — Sport (stable)

| Module | Description |
|---|---|
| 🏃 **Séances d'entraînement** | Saisie des entraînements loft / lancer / concours avec scores |
| 📅 **Historique pigeon** | Timeline des séances avec récupération, condition, motivation |
| 🌍 **Monitoring colonie** | Vue d'ensemble de tous les pigeons actifs avec état de forme |
| 📈 **Analytics** | 4 graphiques : évolution récupération, charge hebdo, température vs récup, régularité |
| 💪 **Condition sportive** | Indices de condition, tendances 90j, impact santé, performances récentes |
| 🥗 **Plans alimentaires** | Calendrier des plans de nutrition selon la période sportive |
| 🤖 **XAI expérimental** | Recommandations explicables, snapshots sportifs, event store |

### ✅ V3 — XAI Engine finalisé (stable sur `main`)

| Module | Description |
|---|---|
| 📊 **Snapshots versionnés** | Fenêtre de calcul étendue 30j, `recovery_trend` calculé, seuils ajustés 70/50/30 |
| 🧠 **XAI Engine** | `compute_age_category()` automatique · yearling/adulte · ELEVEUR_RULES source de vérité |
| ⏱️ **Repos différencié** | 12j yearling / 10j adulte post-concours · messages adaptés par profil |
| 📝 **Boucle feedback** | Outcome modal · résultat concours · share anonymisé · pending feedback dashboard |
| 🛡️ **Robustesse UI** | `renderEmptyState()` · zones blanches éliminées · erreurs API gérées partout |

### ✅ V3.3 — Internationalisation FR / NL / EN (stable sur `main`)

| Module | Description |
|---|---|
| 🌍 **Interface multilingue** | Traduction complète FR / NL / EN via `frontend/js/i18n.js` et `frontend/locales/*.json` |
| 🥗 **Catalogue nutrition traduit** | Ingrédients (avec valeurs nutritionnelles), suppléments, mélanges et plans alimentaires localisés par langue |
| 🌱 **Seeds par langue** | `seed_fr.py` / `seed_nl.py` / `seed_en.py` — catalogue nutrition de base chargé automatiquement au premier lancement selon la langue choisie |
| 🐦 **Élevages de démo optionnels** | `seed_demo_fr.py` / `seed_demo_nl.py` / `seed_demo_en.py` — élevage complet de démonstration (pigeons, concours, entraînements) à charger manuellement |

### ✅ V4.0 — Consanguinité (stable sur `main`)

| Module | Description |
|---|---|
| 🧬 **Coefficient de Wright** | Calculé à la volée sur toute l'ascendance connue · 4 niveaux : faible (< 6,25 %), modérée, élevée, très élevée (≥ 25 %) · part du pedigree connue sur 3 générations, avec alerte quand le coefficient est probablement sous-estimé · garde-fou contre les boucles généalogiques |
| 🌳 **Arbre et PDF du pedigree** | Coefficient en tête · ancêtres communs numérotés et colorés à chaque apparition · liste des contributions sous l'arbre · mêmes informations dans le PDF |
| 💑 **Couples** | Consanguinité prévisionnelle des jeunes dès le choix du mâle et de la femelle · lien de parenté (frère et sœur, père et fille…) · confirmation au niveau très élevé, sans jamais bloquer · colonne dans la liste et bloc dans le détail du couple |
| 🧮 **Matrice d'accouplement** | Toutes les paires mâle × femelle dans un tableau coloré · filtre « reproducteurs seulement » · un clic forme le couple |
| 🏛️ **Ancêtres hors colombier** | Statut dédié : les ascendants extérieurs comptent dans le pedigree et la consanguinité sans apparaître dans le tableau de bord, les couples, le sport ou les concours · ajout direct depuis une case « Inconnu » de l'arbre |

> ℹ️ Une installation existante est mise à jour automatiquement au démarrage du backend (nouveau statut « ancêtre » en base). Détails : [docs/CONSANGUINITE.md](docs/CONSANGUINITE.md) · règles G4 à G14 dans [REGLES_METIER.md](REGLES_METIER.md).

### ✅ V4.1 — Colomb installé sous Windows

| Module | Description |
|---|---|
| 💾 **Installateur Windows** | Un fichier à télécharger et ouvrir · sans droits administrateur · français, néerlandais, anglais · mise à jour en relançant l'installateur, même Colomb ouvert · désinstallation qui garde toujours les données |
| 🖥️ **Sans Docker ni Internet** | Base SQLite dans `%LOCALAPPDATA%\Colomb` · Python embarqué · page accessible depuis cet ordinateur seulement · icône près de l'horloge et « Quitter Colomb » |
| 🗂️ **Sauvegarde et restauration** | Un seul fichier `.zip` (base, photos, réglages) à copier sur une clé USB · restauration vérifiée, avec copie de sécurité des données remplacées · restauration possible dès le premier lancement, sur un nouvel ordinateur |
| 🔁 **Copies automatiques** | Une copie de la base par jour (7 gardées) et avant chaque mise à jour de la base · copies d'avant restauration, jamais effacées automatiquement |
| 📜 **Licence AGPL** | À partir de la 4.1.0, Colomb est un logiciel libre sous GNU AGPL v3 ou ultérieure (voir [Licence](#-licence)) |

---

## 🛠️ Stack technique

| Couche | Technologie |
|---|---|
| Backend | Python · FastAPI · SQLAlchemy async (asyncpg) |
| Base de données | PostgreSQL 16 (Docker) · SQLite (Colomb installé sous Windows) |
| Frontend | HTML / CSS / JavaScript vanilla |
| Conteneurisation | Docker Compose |
| Installateur Windows | Inno Setup · Python embarqué de python.org · GitHub Actions |

---

## 🐳 Utilisateurs avancés : Docker

Colomb avec PostgreSQL, sur un ordinateur ou un serveur. La sauvegarde et la
restauration de « Mon Élevage », l'icône près de l'horloge et « Quitter
Colomb » n'existent qu'avec Colomb installé sous Windows : sous Docker, la
base PostgreSQL se sauvegarde avec les outils de Docker.

### Prérequis
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) installé et démarré

### Installation

```bash
# Cloner la version stable V4 (recommandé)
git clone https://github.com/FredeHyeres/Colomb.git
cd Colomb

# Ou une version archivée spécifique
git clone -b v2 https://github.com/FredeHyeres/Colomb.git

# Lancer l'application
docker compose up --build
```

| Service | URL |
|---|---|
| 🖥️ Frontend | http://localhost:8080 |
| ⚙️ API | http://localhost:8001 |
| 📚 Documentation API | http://localhost:8001/docs |

---

## 🧑‍💻 Utilisateurs avancés : lancer depuis le code sous Windows (sans Docker)

C'est le Colomb de l'installateur, lancé directement depuis le code : sans
Docker ni PostgreSQL, la base est un fichier SQLite et tout reste sur
l'ordinateur, sans connexion Internet. Pour un usage normal, préférer
[l'installateur](#-installer-colomb-sous-windows).

Installation, une seule fois, avec [Python 3.14](https://www.python.org/downloads/) (3.14.11 testé) :

```powershell
py -3.14 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
```

Lancement : double-cliquer sur `Colomb.bat` (ou `.\Colomb.bat` dans un terminal).
Le navigateur s'ouvre sur http://127.0.0.1:8770/ ; l'adresse n'est accessible
que depuis cet ordinateur.

Fermeture : « Quitter Colomb » en bas du menu, ou fermer la fenêtre « Colomb »
(ou Ctrl+C dans cette fenêtre). Fermer seulement l'onglet du navigateur ne
ferme pas Colomb. La fin de la session Windows arrête aussi Colomb proprement.

Sans fenêtre noire : `.venv\Scripts\pythonw.exe backend\colomb_bureau.py`
(c'est ainsi que le raccourci de Colomb installé le lance, avec son Python
embarqué). Les erreurs de démarrage
s'affichent alors dans une boîte de dialogue, dans la langue de Colomb (ou de
Windows), avec le chemin du journal.
Une icône près de l'horloge indique que Colomb tourne : clic pour l'ouvrir
dans le navigateur, clic droit pour « Ouvrir Colomb », « Dossier des
journaux » et « Quitter Colomb ».

Un seul Colomb par dossier de données : un deuxième lancement, même pendant le
démarrage du premier, ouvre simplement le navigateur sur le premier.

Mises à jour : « À propos » (en bas du menu) > « Vérifier les mises à jour »
ouvre la [page des versions](https://github.com/FredeHyeres/Colomb/releases)
dans le navigateur. Colomb ne se connecte jamais tout seul à Internet : ni
vérification automatique, ni envoi de données.

| | Emplacement |
|---|---|
| Base de données | `%LOCALAPPDATA%\Colomb\colomb.db` |
| Photos | `%LOCALAPPDATA%\Colomb\uploads\` |
| Choix de la langue | `%LOCALAPPDATA%\Colomb\config.json` |
| Copies automatiques de la base (une par jour, avant une mise à jour de la base ou `reset_db.py`) et copies de sécurité d'avant restauration | `%LOCALAPPDATA%\Colomb\sauvegardes\` |
| Fichiers de travail (sauvegarde en préparation, fichier en cours de vérification), vidés à chaque démarrage | `%LOCALAPPDATA%\Colomb\temporaire\` |
| Journal (voir plus bas) | `%LOCALAPPDATA%\Colomb\journaux\` |
| Colomb ouvert : numéro de processus, port et version (effacé à l'arrêt ; sert à l'installateur pour arrêter Colomb avant une mise à jour) | `%LOCALAPPDATA%\Colomb\colomb-en-cours.json` |

**Sauvegarde et restauration** (« Mon Élevage », carte « Sauvegarde ») :

- « Télécharger une sauvegarde » produit un seul fichier `.zip` : base, photos
  et réglages. À copier sur une clé USB ou un espace en ligne : il contient les
  coordonnées de l'éleveur et n'est pas chiffré.
- « Restaurer une sauvegarde… » vérifie le fichier (format, contenu, taille
  une fois décompressé, place sur le disque), le met à jour s'il vient d'une
  version précédente de Colomb, affiche ce qu'il contient, puis remplace
  toutes les données après confirmation. Les données d'avant sont d'abord
  copiées dans `sauvegardes\avant-restauration-AAAAMMJJ-HHMMSS\` (base,
  photos, réglages).
- « Copies d'avant restauration » (même carte) : date, nombre de pigeons,
  taille. « Revenir à ces données » remet base, photos et réglages de la copie
  avec les mêmes protections qu'une restauration ; la copie est recopiée, pas
  déplacée, et reste entière même en cas d'échec ou de coupure. « Supprimer »
  demande confirmation. Ces copies ne sont jamais effacées automatiquement.
- Sur un nouvel ordinateur, l'assistant de premier lancement propose aussi de
  restaurer une sauvegarde au lieu de remplir le profil.
- Copies automatiques : une par jour au démarrage, les 7 dernières sont
  gardées (`colomb-AAAAMMJJ-HHMMSS-quotidienne.db`). Elles ne contiennent que
  la base, se restaurent depuis la même carte (photos et réglages actuels
  conservés) et sont sur le même disque : elles ne remplacent pas la clé USB.
  Si la copie du jour échoue (disque plein…), Colomb démarre quand même et
  l'indique.
- Coupure pendant une restauration (courant, Colomb arrêté brutalement) : le
  fichier `restauration-en-cours.json` reste dans le dossier de données ; au
  démarrage suivant, Colomb remet d'abord ensemble la base, les photos et les
  réglages d'avant la restauration, puis le signale.

- Colomb déjà ouvert : relancer `Colomb.bat` affiche simplement Colomb dans le
  navigateur ; la nouvelle fenêtre le dit pendant 5 secondes, rappelle que
  « Quitter Colomb » l'arrête, puis se ferme.
- Port déjà utilisé par un autre programme : Colomb l'indique et ne démarre
  pas ; `Colomb.bat --port 8771` utilise un autre port.
- Pour copier la base à la main plutôt qu'avec « Télécharger une
  sauvegarde », fermer Colomb d'abord, ou copier aussi les fichiers
  `colomb.db-wal` et `colomb.db-shm` s'ils existent.
- `COLOMB_DATA_DIR` change le dossier de données (base, photos, réglages et
  copies le suivent). En mode bureau, `UPLOAD_DIR`, `CONFIG_DIR` et
  `FRONTEND_DIR` sont ignorées : ces noms trop génériques peuvent être définis
  sur le poste pour un autre logiciel.
- Messages au démarrage, sans rien modifier : dossier de données non
  modifiable (code 5) ; base illisible ou endommagée, base d'une version plus
  récente, mise à jour ou copie de sauvegarde impossible, restauration
  interrompue impossible à défaire (code 3). Colomb ne crée jamais une
  nouvelle base à la place d'un fichier illisible.
- Journal : `%LOCALAPPDATA%\Colomb\journaux\colomb.log` (démarrage, arrêt,
  base, copies, sauvegardes et restaurations, erreurs avec leur trace
  complète ; au plus cinq fichiers de 1 Mo). Aucun nom, e-mail, téléphone
  ni matricule, même quand une erreur de la base les contient : chaque
  erreur y garde sa trace, son type et ses codes (`SQLITE_CONSTRAINT_UNIQUE`,
  `23505`…), mais pas son message. Le dossier de l'utilisateur y est écrit
  `%USERPROFILE%`. Jamais mis dans une sauvegarde. Un plantage de Python est
  noté dans `plantage.log`.

---

## 🧰 Utilitaires (Docker)

```bash
# Vider la base de données (conserve la structure ; demande de taper EFFACER)
docker exec -it colombo_backend python reset_db.py

# Charger un élevage de démonstration complet (optionnel, selon la langue)
docker exec colombo_backend python seed_demo_fr.py
docker exec colombo_backend python seed_demo_nl.py
docker exec colombo_backend python seed_demo_en.py
```

> ℹ️ Le catalogue nutrition de base (`seed_fr.py` / `seed_nl.py` / `seed_en.py`) est chargé automatiquement au premier lancement selon la langue de l'élevage.
>
> ℹ️ L'élevage de démo s'ajoute à une installation existante : il garde votre fiche éleveur, réutilise les lignées, ingrédients, mélanges et plans de même nom, et se charge en une seule transaction (en cas d'erreur, rien n'est enregistré). S'il est déjà chargé, le relancer ne modifie rien.

---

## 📸 Captures d'écran

![Accueil](Images/acceuil.PNG)
![Mon élevage](Images/mon_elevage.PNG)
![Menu](Images/Menu.PNG)

### Consanguinité (V4)

**Arbre généalogique** — coefficient, ancêtres communs numérotés et cases « Inconnu » pour ajouter un ancêtre :

![Arbre généalogique avec consanguinité](Images/consanguinite_arbre.png)

**Nouveau couple** — consanguinité prévisionnelle des jeunes et lien de parenté :

![Formulaire de couple](Images/consanguinite_couple.png)

**Matrice d'accouplement** — toutes les paires mâle × femelle :

![Matrice d'accouplement](Images/matrice_accouplement.png)

---

## 🤝 Contribution

Les contributions sont les bienvenues ! N'hésite pas à ouvrir une [issue](../../issues) ou une [pull request](../../pulls).

En proposant une contribution, tu acceptes qu'elle soit publiée sous la même licence que Colomb (GNU AGPL v3 ou ultérieure, voir ci-dessous).

---

## 📜 Licence

Copyright (C) 2025-2026 Fred Tourneur

Colomb est un logiciel libre : vous pouvez le redistribuer et le modifier selon les termes de la **GNU Affero General Public License** publiée par la Free Software Foundation, version 3 ou (à votre choix) toute version ultérieure (`AGPL-3.0-or-later`). Texte complet : [LICENSE](LICENSE).

Cette licence s'applique à partir de la version 4.1.0. Les versions déjà publiées gardent la licence avec laquelle elles sont sorties.

Colomb est distribué dans l'espoir qu'il sera utile, mais **sans aucune garantie**, pas même la garantie implicite de qualité marchande ou d'adéquation à un usage particulier. Voir la licence pour plus de détails.

En résumé (seul le texte de la licence fait foi) :

- ✅ Utilisation, copie, modification et redistribution libres, y compris à titre commercial
- 📄 Toute version redistribuée, modifiée ou non, reste sous la même licence, avec son code source et ces mentions
- 🌐 Une version modifiée mise à disposition sur un serveur doit en proposer le code source à ses utilisateurs

Les bibliothèques et polices incluses gardent leur propre licence (MIT, SIL Open Font License 1.1) : voir [frontend/vendor/LISEZMOI.md](frontend/vendor/LISEZMOI.md).

Le logo de Colomb (`Logo_Colomb.png`, ses copies et l'icône `colomb.ico` qui en est tirée) est une image créée avec une intelligence artificielle.

---

## 🔍 Mots-clés / Keywords

**Français** : colombophilie · gestion élevage pigeons voyageurs · suivi concours ·
pedigree pigeon · santé colombophile · logiciel colombophile gratuit ·
application pigeon voyageur · suivi loft · baguage pigeon

**Nederlands** : reisduiven beheer · duivensport software · gratis duivenprogramma

**English** : racing pigeon management · homing pigeon loft software ·
free pigeon racing app · pigeon pedigree tracker

---

## 💬 Contact

**Tourneur Fred**
- GitHub : [@FredeHyeres](https://github.com/FredeHyeres)
- Email : [contact@colombier-et-basse-cour.fr](mailto:contact@colombier-et-basse-cour.fr)

---

*Colomb — pigeon loft management app · colombophilie · racing pigeons · homing pigeons · gestion élevage*
