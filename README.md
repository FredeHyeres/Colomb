<div align="center">
  <img src="frontend/images/Logo_Colomb.png" alt="Colomb" width="120">

# Colomb — Application Colombophile

</div>

> Application web complète pour éleveurs de **pigeons voyageurs** — suivi des oiseaux, pedigrees, consanguinité, concours, santé, sport et intelligence artificielle. Déploiement via **Docker Desktop**.

![Python](https://img.shields.io/badge/Python-FastAPI-blue?logo=python)
![PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL-336791?logo=postgresql)
![Docker](https://img.shields.io/badge/Deploy-Docker-2496ED?logo=docker)
![Langues](https://img.shields.io/badge/🌍%20Langues-FR%20%7C%20NL%20%7C%20EN-success)
[![Licence](https://img.shields.io/badge/Licence-CC%20BY--NC--ND%204.0-lightgrey)](LICENSE)


## Versions

| Version | Branche | Tag | Statut |
|---------|---------|-----|--------|
| V4.0 (actuelle) | `main` | [v4.0.0](../../releases/tag/v4.0.0) | ✅ Production |
| V3.3 | — | [v3.3](../../releases/tag/v3.3) | 🔒 Archivée |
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

---

## 🛠️ Stack technique

| Couche | Technologie |
|---|---|
| Backend | Python · FastAPI · SQLAlchemy async (asyncpg) |
| Base de données | PostgreSQL 16 |
| Frontend | HTML / CSS / JavaScript vanilla |
| Conteneurisation | Docker Compose |

---

## 🚀 Lancement rapide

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

### Mode bureau (Windows, sans Docker)

Colomb peut aussi fonctionner sans Docker ni PostgreSQL : la base est un
fichier SQLite et tout reste sur l'ordinateur, sans connexion Internet.

Installation, une seule fois, avec [Python 3.12](https://www.python.org/downloads/) :

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements.txt
```

Lancement : double-cliquer sur `Colomb.bat` (ou `.\Colomb.bat` dans un terminal).
Le navigateur s'ouvre sur http://127.0.0.1:8770/ ; l'adresse n'est accessible
que depuis cet ordinateur.

Fermeture : « Quitter Colomb » en bas du menu, ou fermer la fenêtre « Colomb »
(ou Ctrl+C dans cette fenêtre). Fermer seulement l'onglet du navigateur ne
ferme pas Colomb.

| | Emplacement |
|---|---|
| Base de données | `%LOCALAPPDATA%\Colomb\colomb.db` |
| Photos | `%LOCALAPPDATA%\Colomb\uploads\` |
| Choix de la langue | `%LOCALAPPDATA%\Colomb\config.json` |
| Copies de sauvegarde automatiques (avant mise à jour de la base ou `reset_db.py`) | `%LOCALAPPDATA%\Colomb\sauvegardes\` |

- Colomb déjà ouvert : relancer `Colomb.bat` affiche simplement Colomb dans le
  navigateur ; la nouvelle fenêtre le dit pendant 5 secondes, rappelle que
  « Quitter Colomb » l'arrête, puis se ferme.
- Port déjà utilisé par un autre programme : Colomb l'indique et ne démarre
  pas ; `Colomb.bat --port 8771` utilise un autre port.
- Pour sauvegarder la base à la main, fermer Colomb d'abord, ou copier aussi
  les fichiers `colomb.db-wal` et `colomb.db-shm` s'ils existent.
- `COLOMB_DATA_DIR` change le dossier de données (base, photos, réglages et
  copies le suivent). En mode bureau, `UPLOAD_DIR`, `CONFIG_DIR` et
  `FRONTEND_DIR` sont ignorées : ces noms trop génériques peuvent être définis
  sur le poste pour un autre logiciel.
- Messages au démarrage, sans rien modifier : dossier de données non
  modifiable (code 5) ; base illisible ou endommagée, base d'une version plus
  récente, mise à jour ou copie de sauvegarde impossible (code 3). Colomb ne
  crée jamais une nouvelle base à la place d'un fichier illisible.

---

## 🧰 Utilitaires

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

---

## 📜 Licence

© 2025 Tourneur Fred — [Creative Commons BY-NC-ND 4.0](LICENSE)

Ce projet est sous licence **CC BY-NC-ND 4.0** ([texte complet](https://creativecommons.org/licenses/by-nc-nd/4.0/deed.fr)) :

- ✅ Partage et redistribution autorisés (avec attribution)
- ✅ Utilisation et distribution gratuites
- ❌ Modification / création d'œuvres dérivées interdite
- ❌ Usage commercial interdit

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
- Email : [fredtour86@gmail.com](mailto:fredtour86@gmail.com)

---

*Colomb — pigeon loft management app · colombophilie · racing pigeons · homing pigeons · gestion élevage*
