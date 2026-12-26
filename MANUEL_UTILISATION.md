# 🕊️ Manuel d'utilisation — Colomb

**Application de gestion d'élevage colombophile**\
Version 4.1 — Décembre 2026

**Développeur :** F. Tourneur — [contact@colombier-et-basse-cour.fr](mailto:contact@colombier-et-basse-cour.fr)

**Licence :** logiciel libre, GNU Affero General Public License version 3 ou ultérieure (AGPL-3.0-or-later).

<!-- Source unique du manuel : MANUEL_UTILISATION.html et
     frontend/MANUEL_UTILISATION.html en sont fabriqués par
     « python fabriquer_manuel.py ». Ne modifier que ce fichier. -->

---

## Table des matières

1. [Présentation générale](#presentation)
2. [Démarrage](#demarrage)
    - [Installer Colomb sous Windows](#installer)
    - [Ouvrir et quitter Colomb](#ouvrir)
    - [Premier lancement](#premier-lancement)
    - [Mettre à jour, désinstaller](#mettre-a-jour)
    - [Avec Docker (utilisateurs avancés)](#docker)
3. [Tableau de bord](#dashboard)
4. [Pigeons](#pigeons)
5. [Lignées](#lignees)
6. [Performances](#performances)
7. [Santé](#sante)
8. [Couples & Reproduction](#couples)
    - [Consanguinité et matrice d'accouplement](#consanguinite)
9. [Mon Élevage](#eleveur)
10. [Sauvegarde et restauration](#sauvegarde)
11. [Module Sport & IA](#sport)
    - [Dashboard Sport](#s-dashboard)
    - [Séances d'entraînement](#s-seances)
    - [Historique pigeon](#s-historique)
    - [Nutrition](#s-nutrition)
    - [Analytics](#s-analytics)
    - [Recommandations IA](#s-ia)
    - [Condition sportive](#s-condition)
    - [Monitoring colonie](#s-colonie)
12. [Conventions et règles métier](#conventions)
13. [Messages d'erreur fréquents](#erreurs)

[Mentions légales](#licence)

<!-- rubrique : Général -->

<a id="presentation"></a>
## 1. Présentation générale

Colomb est une application web de gestion d'élevage de pigeons voyageurs. Elle se compose de deux espaces distincts accessibles depuis la barre de navigation latérale :

- **Colomb — Gestion d'élevage** (`/`) : suivi des pigeons, lignées, pedigrees et consanguinité, performances, santé, couples et profil éleveur.
- **Colomb Sport** (`/sport/`) : entraînements, nutrition, analyses statistiques et conseils expliqués, calculés à partir de règles colombophiles écrites d'avance.

Les deux espaces communiquent avec le même serveur backend. Le lien **🏃 Sport & IA** en bas de la barre de navigation de l'espace élevage permet de basculer vers le module sport.

Colomb s'utilise dans le navigateur de deux façons : **installé sous Windows** (le cas le plus simple : tout reste sur l'ordinateur, sans connexion Internet), ou **avec Docker**, sur un ordinateur ou un serveur (utilisateurs avancés). Les écrans sont les mêmes ; seuls le démarrage et la sauvegarde diffèrent (voir [§ 2](#demarrage) et [§ 10](#sauvegarde)).

<a id="demarrage"></a>
## 2. Démarrage

<a id="installer"></a>
### 2.1 Installer Colomb sous Windows

Colomb fonctionne sous Windows 10 et 11 (64 bits). L'installation ne demande pas de droits d'administrateur : Colomb est installé pour l'utilisateur Windows qui l'installe.

1. Télécharger le fichier `Colomb-Setup-<version>.exe` sur la page des versions de Colomb : <https://github.com/FredeHyeres/Colomb/releases> (la plus récente est en haut, rubrique « Assets »).
2. Ouvrir le fichier téléchargé. Windows peut afficher l'avertissement **« Windows a protégé votre ordinateur »** (SmartScreen), parce que l'installateur n'a pas encore de signature numérique : cliquer sur **Informations complémentaires**, puis sur **Exécuter quand même**.
3. Choisir la langue de l'installation (français, néerlandais ou anglais) : Colomb s'ouvrira ensuite dans cette langue.
4. La page « Licence » présente la GNU AGPL : rien à accepter, il suffit de continuer.
5. L'option **Créer une icône sur le Bureau** est cochée : la décocher si on n'en veut pas (le raccourci du menu Démarrer est toujours créé).
6. À la fin, laisser cochée **Lancer Colomb** pour l'ouvrir tout de suite.

<a id="ouvrir"></a>
### 2.2 Ouvrir et quitter Colomb

**Ouvrir Colomb :** raccourci **Colomb** du menu Démarrer ou du Bureau. Colomb démarre, puis le navigateur s'ouvre sur `http://127.0.0.1:8770/`. Cette adresse ne fonctionne que sur cet ordinateur ; aucune connexion Internet n'est nécessaire. Si Colomb est déjà ouvert, le raccourci affiche simplement Colomb dans le navigateur.

**Icône près de l'horloge :** tant que Colomb tourne, son icône est affichée près de l'horloge de Windows (parfois dans les icônes cachées, sous la flèche **^**). Son infobulle indique « Colomb est ouvert ».

- clic : ouvre Colomb dans le navigateur ;
- clic droit : **Ouvrir Colomb**, **Dossier des journaux** (fichiers utiles en cas de problème), **Quitter Colomb**.

**Quitter Colomb :** **🚪 Quitter Colomb**, en bas du menu (espace élevage et module Sport), puis **Quitter** pour confirmer ; ou **Quitter Colomb** dans le menu de l'icône. La page indique ensuite « Colomb est fermé » : l'onglet peut être fermé.

> [!TIP]
> Fermer seulement l'onglet du navigateur ne ferme pas Colomb : il continue de tourner, et l'icône près de l'horloge reste affichée. Éteindre l'ordinateur ou fermer la session Windows arrête Colomb proprement.

<a id="premier-lancement"></a>
### 2.3 Premier lancement

Au premier lancement, un assistant prépare Colomb :

1. **Choisissez votre langue** : Français, Nederlands ou English (la langue de l'installation est proposée).
2. **Profil de l'éleveur** : *Nom de l'éleveur* (obligatoire), prénom, nom du colombier, ville, pays, fédération colombophile, email de contact. Ces informations se complètent ensuite dans [Mon Élevage](#eleveur).
3. **Récapitulatif** : vérifier, puis **Lancer Colomb**.

Le catalogue nutrition de base (ingrédients, suppléments, mélanges et plans) est chargé dans la langue choisie.

> [!TIP]
> **Vous avez déjà utilisé Colomb ?**
> Sur un nouvel ordinateur, le lien **Restaurer une sauvegarde**, sous le choix de la langue, reprend toutes les données d'une sauvegarde (pigeons, photos, réglages) au lieu de remplir le profil. Voir [§ 10](#sauvegarde).

<a id="mettre-a-jour"></a>
### 2.4 Mettre à jour, désinstaller

**Savoir s'il existe une nouvelle version :** **ℹ️ À propos** (en bas du menu) affiche la version de Colomb ; **Vérifier les mises à jour** ouvre la page des versions de Colomb dans le navigateur, pour la comparer. Colomb ne se connecte jamais tout seul à Internet.

**Mettre à jour :** télécharger le nouvel installateur et l'ouvrir, comme pour une installation. Inutile de quitter Colomb : l'installateur le ferme, remplace le programme, puis le relance. Les données sont conservées. Un installateur plus ancien que la version installée est refusé. Par précaution, [télécharger une sauvegarde](#sauvegarde) avant une mise à jour.

**Désinstaller :** Paramètres de Windows > **Applications** > **Applications installées** > **Colomb** > **Désinstaller**. Colomb est arrêté s'il est ouvert, puis le programme, les raccourcis et l'entrée de Colomb sont retirés.

> [!WARNING]
> **Vos données restent sur l'ordinateur**
> La désinstallation ne supprime jamais les données : pigeons, photos, réglages, copies automatiques et journaux restent dans le dossier `%LOCALAPPDATA%\Colomb` (le message de fin le rappelle). Une réinstallation les retrouve. Pour les effacer définitivement, après avoir gardé une sauvegarde si besoin : désinstaller Colomb, taper `%LOCALAPPDATA%` dans la barre d'adresse de l'Explorateur de fichiers, puis supprimer le dossier **Colomb**.

**Où sont les données :** dans `%LOCALAPPDATA%\Colomb` (par exemple `C:\Users\<nom>\AppData\Local\Colomb`) :

| Élément | Emplacement |
|---|---|
| Base de données | `colomb.db` |
| Photos | `uploads\` |
| Langue choisie | `config.json` |
| Copies automatiques et copies d'avant restauration | `sauvegardes\` |
| Journaux | `journaux\` |

Le programme lui-même est installé dans `%LOCALAPPDATA%\Programs\Colomb`.

<a id="docker"></a>
### 2.5 Avec Docker (utilisateurs avancés)

Avec Docker, Colomb tourne dans des conteneurs (application, serveur web, base PostgreSQL) lancés par `docker compose up` depuis le dossier du code (voir le README). Il s'ouvre alors dans le navigateur à l'adresse `http://localhost:8080` ; l'API est sur `http://localhost:8001`.

Au premier chargement, le tableau de bord tente de contacter l'API jusqu'à **5 fois** (une tentative par seconde). Si l'API reste inaccessible, le message *"Impossible de contacter l'API"* s'affiche avec un bouton **Réessayer**.

> [!TIP]
> **Ce qui diffère sous Docker**
> Pas d'icône près de l'horloge ni de **Quitter Colomb** : Colomb s'arrête avec Docker (`docker compose stop`). La carte **Sauvegarde** de Mon Élevage n'existe pas : la sauvegarde se fait sur la base PostgreSQL, avec les outils de Docker.

<a id="dashboard"></a>
## 3. Tableau de bord

Page d'accueil de l'espace élevage. Elle affiche une synthèse en temps réel de la colonie.

### Compteurs en haut de page

| Indicateur | Description |
|---|---|
| Total pigeons | Nombre total de pigeons enregistrés, tous statuts confondus, sauf les ancêtres hors colombier |
| Actifs | Pigeons avec le statut <span class="badge badge-actif">Actif</span> |
| Reproducteurs | Pigeons avec le statut <span class="badge badge-reproducteur">Reproducteur</span> |
| En concours | Pigeons avec le statut <span class="badge badge-concours">Concours</span> |

### Répartition par lignée

Tableau indiquant le nombre et le pourcentage de pigeons pour chaque lignée définie, ainsi que les pigeons sans lignée (« Sans lignée »).

### Répartition par statut

Barres de progression visuelles pour les statuts : Actifs, Reproducteurs, En concours, Perdus.

### Derniers pigeons enregistrés

Les 5 derniers pigeons ajoutés. Cliquer sur une ligne navigue vers la page Pigeons.

<!-- rubrique : Élevage -->

<a id="pigeons"></a>
## 4. Pigeons

### Liste des pigeons

La liste affiche tous les pigeons dans l'ordre de création. Chaque ligne indique :

- Photo (vignette ou icône 🕊️ si absente)
- Matricule
- Année de naissance
- Sexe (♂️ Mâle / ♀️ Femelle)
- Lignée (badge coloré si attribuée)
- Case colombier
- Statut (badge coloré)
- Boutons d'action : 👁️ fiche détaillée, ✏️ modifier, 🗑️ supprimer, 🌳 pedigree

### Filtres et tri

**Filtres disponibles** (cumulables) :

- Lignée
- Statut
- Sexe
- Année de naissance

Le bouton **✕ Réinitialiser** efface tous les filtres actifs.

**Tri** : cliquer sur l'en-tête des colonnes *Matricule*, *Année*, *Sexe*, *Lignée*, *Statut* pour trier. Le premier clic trie en ordre croissant (↑), le deuxième en ordre décroissant (↓), le troisième revient à l'ordre de création.

Un compteur sous les filtres indique le nombre de pigeons affichés sur le total.

### Importer et exporter (CSV)

- **⬇️ Exporter CSV** : enregistre la liste des pigeons dans un fichier CSV (séparateur `;`), lisible par un tableur : matricule, année de naissance, sexe, couleur du plumage, statut, lignée, case colombier, notes.
- **⬆️ Importer CSV** : ajoute des pigeons depuis un fichier CSV (séparateur `;`) aux colonnes `matricule ; annee_naissance ; sexe ; couleur_plumage ; statut ; colombier_case ; notes` (sexe : `male` / `femelle` ; statut : `actif`, `reproducteur`, `concours`, `retraite`, `perdu`, `decede` ou `ancetre`). Les lignes dont le matricule existe déjà, ou dont l'année ou le sexe n'est pas valable, sont ignorées et listées. L'import ne reprend ni la lignée, ni le père et la mère, ni les photos.

### Statuts disponibles

| Statut | Usage |
|---|---|
| <span class="badge badge-actif">Actif</span> | Pigeon en activité normale |
| <span class="badge badge-reproducteur">Reproducteur</span> | Pigeon affecté à la reproduction (attribué automatiquement lors de la création d'un couple) |
| <span class="badge badge-concours">Concours</span> | Pigeon engagé en compétition |
| <span class="badge badge-retraite">Retraité</span> | Pigeon retiré de la compétition |
| <span class="badge badge-perdu">Perdu</span> | Pigeon perdu, conservé dans l'historique |
| <span class="badge badge-decede">Décédé</span> | Pigeon décédé, conservé dans l'historique |
| <span class="badge badge-ancetre">Ancêtre</span> | Ascendant qui n'a jamais été dans le colombier (grand-père d'un pigeon acheté, par exemple). Il compte dans le pedigree et la consanguinité, mais n'apparaît ni au tableau de bord, ni dans les couples, les concours, les performances, la santé ou le module Sport. Voir [§ 8.1](#consanguinite). |

### Ajouter un pigeon

Cliquer sur le bouton **+ Ajouter un pigeon** en haut à droite. Le formulaire demande :

| Champ | Obligatoire | Description |
|---|---|---|
| Matricule | Oui | Identifiant unique (ex : `166548-24-F`) |
| Année de naissance | Oui | Année entière (2000–2099) |
| Sexe | Oui | ♂️ Mâle ou ♀️ Femelle |
| Statut | Non | Par défaut : Actif |
| Couleur du plumage | Non | Texte libre (ex : `Bleu barré`) |
| Case colombier | Non | Texte libre (ex : `Case 12`) |
| Lignée | Non | Choisir parmi les lignées existantes |
| Père ♂️ | Non | Choisir parmi les mâles existants |
| Mère ♀️ | Non | Choisir parmi les femelles existantes |
| Notes | Non | Zone de texte libre |

### Modifier un pigeon

Cliquer sur ✏️ dans la liste. Le formulaire est identique à la création, pré-rempli avec les valeurs actuelles.

### Fiche détaillée d'un pigeon (👁️)

Cliquer sur 👁️ pour ouvrir la fiche complète qui affiche :

- Photo + bouton de mise à jour de photo
- Informations principales (matricule, année, sexe, statut, case, couleur, lignée)
- Notes
- Généalogie (père et mère cliquables pour naviguer vers leur fiche)
- Performances (tableau historique des concours, triées par date décroissante)
- Suivi santé (tableau des événements santé)

Le bloc **Consanguinité** donne le coefficient du pigeon avec son niveau en couleur, la part de son pedigree connue et ses principaux ancêtres communs (cliquables). Voir [§ 8.1](#consanguinite).

Boutons en bas de fiche :

- **Fermer** : ferme la fenêtre
- **🖨️ Imprimer** : génère un PDF de la fiche (voir [Exports PDF](#conventions))
- **🌳 Pedigree** : ouvre l'arbre généalogique
- **📋 Historique** : liste dans l'ordre chronologique les performances et les événements santé du pigeon
- **✏️ Modifier** : ouvre le formulaire de modification

### Photo d'un pigeon

Dans la fiche détaillée, cliquer sur **📷 Photo** pour sélectionner une image (formats JPG, JPEG, PNG, WEBP). La photo est mise à jour immédiatement.

### Pedigree (🌳)

Accessible depuis la liste (bouton **🌳 Pedigree**) ou la fiche détaillée. Arbre généalogique : le pigeon, ses parents, ses grands-parents et ses arrière-grands-parents. Une génération s'affiche dès qu'un ancêtre de la génération précédente est connu. Chaque case indique matricule, sexe, année et couleur de plumage ; un clic ouvre la fiche de l'ancêtre.

- **En tête de l'arbre** : coefficient de consanguinité du pigeon, son niveau et la part du pedigree connue. Un avertissement apparaît quand l'ascendance est trop incomplète pour se fier au chiffre.
- **Ancêtres communs** : un ancêtre présent à la fois du côté du père et du côté de la mère porte un numéro et une couleur, les mêmes à chaque endroit de l'arbre où il apparaît. Le tableau sous l'arbre donne pour chacun ses chemins (`2×3` : 2<sup>e</sup> génération côté père, 3<sup>e</sup> côté mère) et sa part dans le coefficient.
- **Ajouter un ancêtre** : une case *Inconnu* placée au-dessus d'un pigeon connu porte un bouton **+ Ajouter**. Saisissez le matricule : si ce pigeon est déjà dans l'app, il est relié tel quel ; sinon, il est créé au statut <span class="badge badge-ancetre">Ancêtre</span> et l'année de naissance est demandée. Le sexe est imposé par la case.
- **📄 Exporter PDF** : le PDF reprend l'arbre, le coefficient et les ancêtres communs.

### Supprimer un pigeon (🗑️)

Cliquer sur 🗑️ puis confirmer la suppression dans la fenêtre de confirmation.

**Cas particulier — Pigeon avec affectations nutritionnelles :** si le pigeon possède des affectations de plans nutritionnels actives, la suppression est bloquée. Une fenêtre d'avertissement propose deux options :

- **Annuler** : abandon de l'opération, aucune modification
- **Marquer comme Perdu** : change le statut du pigeon en *Perdu* et le retire du suivi actif tout en conservant son historique

<a id="lignees"></a>
## 5. Lignées

Les lignées permettent de regrouper des pigeons sous une origine commune (ex : Janssen, Van Loon…) et d'associer une couleur d'identification visuelle, utilisée dans toutes les listes (badges, fonds de ligne).

### Liste des lignées

Tableau avec : couleur (pastille), nom, origine, description, boutons Modifier et Supprimer.

### Créer une lignée

Cliquer sur **+ Ajouter une lignée**. Champs :

| Champ | Obligatoire | Description |
|---|---|---|
| Nom | Oui | Nom de la lignée (ex : `Janssen`) |
| Origine | Non | Pays ou région d'origine (ex : `Belgique`) |
| Description | Non | Texte libre |
| Couleur d'identification | Non | Couleur choisie via le sélecteur de couleur. Par défaut : bleu (#2980B9). Utilisée pour les badges et les fonds de ligne dans toutes les listes |

### Supprimer une lignée

> [!TIP]
> La suppression d'une lignée ne supprime pas les pigeons qui lui sont rattachés, mais retire simplement le lien.

<a id="performances"></a>
## 6. Performances

Suivi des résultats de concours de chaque pigeon.

### Liste des performances

Tableau trié par date décroissante :

- Pigeon (matricule + badge lignée)
- Nom du concours
- Date
- Distance (km)
- Classement (badge coloré : or pour 1er, argent pour 2e, bronze pour 3e, gris au-delà)
- Vitesse (m/min)
- Nombre de pigeons engagés

### Ajouter une performance

Cliquer sur **+ Ajouter une performance**. Champs :

| Champ | Obligatoire | Description |
|---|---|---|
| Pigeon | Oui | Choisir dans la liste |
| Nom du concours | Oui | Texte libre (ex : `Grand Prix Marseille`) |
| Date | Oui | Date du concours |
| Distance (km) | Non | Distance du vol |
| Classement | Non | Position dans le classement (entier positif) |
| Vitesse (m/min) | Non | Vitesse en mètres par minute (décimale) |
| Pigeons engagés | Non | Nombre total de pigeons dans le concours |
| Notes | Non | Observations |

### Supprimer une performance

Bouton 🗑️ sur chaque ligne, confirmation requise.

### Importer et exporter (CSV)

**⬇️ Exporter CSV** enregistre les performances dans un fichier CSV (séparateur `;`). **⬆️ Importer CSV** en ajoute depuis un fichier aux colonnes `date ; pigeon_matricule ; nom_concours ; distance_km ; classement ; nb_pigeons_engages ; vitesse_m_min ; notes` ; le pigeon doit déjà exister.

<a id="sante"></a>
## 7. Santé

Suivi des événements sanitaires (vaccinations, traitements, visites vétérinaires, observations).

### Liste des événements

Tableau trié par date décroissante :

- Pigeon
- Date
- Type (badge coloré)
- Description
- Produit utilisé

### Types d'événements

| Type | Couleur du badge |
|---|---|
| 💉 Vaccination | Vert |
| 💊 Traitement | Orange |
| 🩺 Visite vétérinaire | Bleu |
| 👁️ Observation | Gris |

### Ajouter un événement santé

Cliquer sur **+ Ajouter un événement**. Champs :

| Champ | Obligatoire |
|---|---|
| Pigeon | Oui |
| Type | Oui |
| Date | Oui |
| Description | Non |
| Produit utilisé | Non |

### Supprimer un événement

Bouton 🗑️ sur chaque ligne, confirmation requise.

**⬇️ Exporter CSV** enregistre les événements santé dans un fichier CSV (séparateur `;`).

<a id="couples"></a>
## 8. Couples & Reproduction

Gestion des couples reproducteurs et de leurs nichées.

### Liste des couples

Deux sections distinctes :

- **Couples actifs** : toujours affichés
- **Historique** : couples dissous ou supprimés, masqués par défaut, affichables via le bouton **▼ Afficher**

Chaque ligne indique : numéro de case, matricule du mâle (+ lignée), matricule de la femelle (+ lignée), année, nombre de nichées, et une colonne **Consanguinité des jeunes**.

### Créer un couple

Cliquer sur **+ Nouveau couple**. Champs :

| Champ | Obligatoire | Description |
|---|---|---|
| Mâle | Oui | Choisir parmi les mâles enregistrés |
| Femelle | Oui | Choisir parmi les femelles enregistrées |
| Case colombier | Non | Numéro de la case |
| Année | Oui | Année de formation du couple |
| Notes | Non | Observations |

Dès que le mâle et la femelle sont choisis, un bandeau **Consanguinité des jeunes** affiche le coefficient que leurs jeunes auraient, son niveau, la part du pedigree connue, leur lien de parenté direct s'il y en a un (frère et sœur, père et fille, demi-frère et demi-sœur…) et les ancêtres qu'ils ont en commun.

> [!WARNING]
> **Couple très consanguin**
> Au niveau <span class="badge badge-tres-elevee">Très élevée</span> (25 % et plus), une confirmation est demandée avant de créer le couple : <b>← Revenir au formulaire</b> ou <b>Créer quand même</b>. L'app ne bloque jamais un accouplement : la décision reste à l'éleveur.

> [!TIP]
> À la création, les deux pigeons passent automatiquement au statut <b>Reproducteur</b>.

### Fiche détaillée d'un couple (👁️)

Cliquer sur 👁️. Affiche :

- Encadrés mâle et femelle (avec statut et lignée)
- Numéro de case, année, statut actif/inactif
- Notes du couple
- Consanguinité des jeunes
- Tableau des nichées avec les boutons : ✏️ Modifier, 🐣 Créer un jeune, 🗑️ Supprimer

Si le couple est actif, un bouton **+ Ajouter une nichée** est disponible.

### Ajouter une nichée

Depuis la fiche détaillée d'un couple actif. Champs :

- Date de ponte
- Date d'éclosion
- Nombre d'œufs (1 à 3, défaut : 2)
- Notes

### Créer un jeune pigeon depuis une nichée (🐣)

Cliquer sur 🐣 dans le tableau des nichées. Un formulaire pré-remplit le père, la mère et l'année à partir de la date d'éclosion. Champs à renseigner :

- Matricule (obligatoire)
- Année de naissance (pré-remplie)
- Sexe (obligatoire)
- Statut (Actif, Concours ou Reproducteur)
- Case colombier
- Lignée
- Couleur du plumage
- Notes

### Dissoudre un couple (🔓)

Cliquer sur 🔓 (liste ou fiche). Après confirmation, les deux pigeons repassent au statut **Actif**. Le couple est conservé dans l'historique.

### Supprimer un couple (🗑️)

> [!CAUTION]
> **Attention :**
> la suppression est définitive et entraîne la suppression de toutes les nichées associées.

<a id="consanguinite" data-sommaire="8.1 Consanguinité et matrice"></a>
### 8.1 Consanguinité et matrice d'accouplement (🧬)

Le **coefficient de consanguinité** (méthode de Wright) mesure la probabilité que les deux copies d'un gène d'un pigeon viennent d'un même ancêtre. Il est calculé sur toute l'ascendance connue, pas seulement sur les générations affichées dans l'arbre.

| Niveau | Coefficient | Repère |
|---|---|---|
| <span class="badge badge-faible">Faible</span> | moins de 6,25 % | aucun ancêtre commun proche |
| <span class="badge badge-moderee">Modérée</span> | de 6,25 % à moins de 12,5 % | cousins germains : 6,25 % |
| <span class="badge badge-elevee">Élevée</span> | de 12,5 % à moins de 25 % | demi-frère × demi-sœur : 12,5 % |
| <span class="badge badge-tres-elevee">Très élevée</span> | 25 % et plus | frère × sœur, père × fille : 25 % |

- **Pedigree connu** : part des 14 ancêtres des 3 premières générations (parents, grands-parents, arrière-grands-parents) renseignés dans l'app. Un ancêtre inconnu compte comme non apparenté : sous 50 %, le coefficient est signalé comme *probablement sous-estimé* (dans la matrice, par un **?**).
- **Consanguinité des jeunes** : pour un couple, c'est le coefficient qu'auraient ses jeunes, calculé avant même leur naissance.
- Pour compléter un pedigree sans encombrer l'élevage, ajoutez les ascendants extérieurs depuis l'arbre (statut <span class="badge badge-ancetre">Ancêtre</span>, voir [§ 4](#pigeons)).

**Matrice d'accouplement** : bouton **🧬 Matrice d'accouplement** en haut de la page Couples. Elle présente toutes les paires possibles, mâles en lignes et femelles en colonnes, chaque case colorée selon la consanguinité des jeunes.

- Case encadrée : couple déjà formé (un clic ouvre son détail).
- Autre case : un clic ouvre le formulaire de couple avec le mâle et la femelle déjà choisis.
- Case à cocher **Reproducteurs seulement** pour réduire le tableau.
- Les pigeons perdus, décédés et les ancêtres hors colombier n'y figurent pas.

<a id="eleveur"></a>
## 9. Mon Élevage

Profil de l'éleveur. Ces informations sont utilisées dans l'en-tête des PDF exportés (fiche pigeon, pedigree).

### Informations disponibles

| Rubrique | Champs |
|---|---|
| 👤 Identité | Prénom, Nom |
| 🏠 Colombier | Nom du colombier, Adresse, Code postal, Ville |
| 📞 Contact | Téléphone, Email, Site web |
| 🏆 Colombophilie | Association, N° Licence, Année de début, Spécialité |
| 📝 Notes | Texte libre |

**Photo du colombier :** cliquer sur **📷 Changer la photo** pour charger une image.

**Aperçu en-tête PDF :** un aperçu de la carte de visite qui apparaîtra dans les exports PDF est affiché en temps réel à gauche.

Les modifications sont enregistrées via le bouton **💾 Sauvegarder**.

Colomb installé sous Windows : la même page contient la carte **💾 Sauvegarde** (voir [§ 10](#sauvegarde)).

<a id="sauvegarde"></a>
## 10. Sauvegarde et restauration

Colomb installé sous Windows garde toutes les données sur l'ordinateur. Une panne, un vol ou une erreur peut les faire perdre : seule une sauvegarde rangée **hors de l'ordinateur** les protège.

> [!WARNING]
> **Faites une sauvegarde et copiez-la sur une clé USB**
> Régulièrement (par exemple après chaque saisie importante, et avant une mise à jour de Colomb), téléchargez une sauvegarde puis copiez le fichier sur une clé USB, à ranger ailleurs que l'ordinateur. Les copies automatiques de Colomb restent sur le même disque : elles ne protègent pas d'une panne ou d'un vol.

Tout se passe dans **Mon Élevage**, carte **💾 Sauvegarde** (Colomb installé seulement ; pas sous Docker).

### Télécharger une sauvegarde

1. Cliquer sur **Télécharger une sauvegarde**.
2. Colomb prépare un seul fichier `.zip` qui contient tout : base de données (pigeons, couples, concours, santé, nutrition, profil), photos et réglages. Le message *« Sauvegarde prête »* indique son nom (`Colomb-sauvegarde-AAAA-MM-JJ-HHMM.zip`), sa taille, le nombre de pigeons et de photos.
3. Le navigateur enregistre le fichier dans le dossier **Téléchargements** : le copier ensuite sur une clé USB.

> [!CAUTION]
> **Ce fichier contient vos coordonnées**
> La sauvegarde contient les coordonnées de l'éleveur (nom, adresse, téléphone, e-mail) et n'est pas chiffrée : la ranger en lieu sûr et ne pas la partager.

### Restaurer une sauvegarde

1. Cliquer sur **Restaurer une sauvegarde…** et choisir le fichier `.zip`.
2. Colomb vérifie le fichier (sauvegarde de Colomb, contenu intact, place sur le disque). Une sauvegarde d'une version précédente de Colomb est mise à jour pour cette version ; une sauvegarde d'une version plus récente est refusée (installer d'abord la dernière version de Colomb).
3. La fenêtre **Restaurer cette sauvegarde ?** indique la date de la sauvegarde, sa version de Colomb, son nombre de pigeons et de photos, et rappelle qu'elle **remplacera toutes les données actuelles** : pigeons, photos et réglages.
4. **Restaurer** pour confirmer, ou **Annuler** (rien n'est modifié).

Avant de remplacer quoi que ce soit, Colomb fait une copie de sécurité des données actuelles, dans `sauvegardes\avant-restauration-AAAAMMJJ-HHMMSS`. À la fin, le message *« Restauration terminée »* indique ce dossier, puis la page se recharge. En cas d'échec, les données d'avant sont remises en place.

**Sur un nouvel ordinateur :** installer Colomb, puis, au premier lancement, cliquer sur **Restaurer une sauvegarde** sous le choix de la langue (voir [§ 2.3](#premier-lancement)).

### Copies automatiques

Chaque jour, au démarrage, Colomb copie la base de données ; les 7 dernières copies sont gardées. Colomb en fait aussi une avant de mettre à jour la base pour une nouvelle version. Le tableau **Copies automatiques** donne pour chacune sa date, son type (*Copie du jour*, *Avant mise à jour de Colomb*, *Avant remise à zéro*) et son nombre de pigeons.

- **Restaurer** remet la base de données de cette copie, après la même vérification et la même confirmation qu'une sauvegarde. Les photos et les réglages actuels sont conservés (les copies automatiques ne contiennent pas les photos).
- Si la copie du jour échoue (disque plein, par exemple), Colomb fonctionne quand même et l'indique.

### Copies d'avant restauration

Le tableau **Copies d'avant restauration** liste les données gardées avant chaque restauration : date, nombre de pigeons, taille.

- **Revenir à ces données** remet la base, les photos et les réglages de cette copie (avec la même confirmation ; la copie reste disponible).
- **Supprimer** efface la copie, après confirmation : elle ne pourra pas être récupérée.

Ces copies ne sont jamais effacées automatiquement. Le dossier des copies est indiqué sous les tableaux.

> [!TIP]
> **Coupure pendant une restauration**
> Si Colomb est arrêté brutalement pendant une restauration (coupure de courant, par exemple), il remet au démarrage suivant les données d'avant la restauration, puis le signale.

<!-- rubrique : Sport & IA -->

<a id="sport"></a>
## 11. Module Sport & IA

Accessible via le lien **🏃 Sport & IA** en bas de la navigation de l'espace élevage, ou directement à l'adresse `/sport/`.

La navigation du module Sport est dans la barre latérale gauche (menu hamburger sur mobile). Le lien **← Retour Élevage** revient à l'espace principal.

<a id="s-dashboard"></a>
### 11.1 Dashboard Sport

Page d'accueil du module Sport. En haut, quatre indicateurs : **pigeons actifs**, **séances ce mois**, **récupération moyenne** et **alertes IA actives**. En dessous :

- **🤖 Alertes IA actives** : recommandations en cours pour la colonie (lien **Voir tout**) ; s'il n'y en a aucune, **Aucun conseil actif**
- **🏥 Santé intégrée** : événements médicaux récents (lien vers le module santé)
- **📝 Pigeons en attente de feedback** : résultats de concours à saisir
- **🏃 Dernières séances** : date, type, distance, météo, nombre de pigeons
- **🌾 Plan nutritionnel** : plan actif aujourd'hui (lien **Gérer les plans**)

<a id="s-seances" data-sommaire="11.2 Séances"></a>
### 11.2 Séances d'entraînement

Gestion des séances d'entraînement (loft, lancers, concours).

#### Liste des séances

Tableau de toutes les séances avec filtres :

- **Type** : Loft, Lancer, Concours
- **Date de** / **Date à** : plage de dates
- **Réinitialiser** : supprime tous les filtres actifs

Les filtres s'appliquent en temps réel.

#### Types de séances

| Type | Description |
|---|---|
| Loft | Vol en rond au colombier |
| Lancer | Vol depuis un point de lâcher |
| Concours | Participation à un concours officiel |

#### Créer une séance

Cliquer sur **+ Nouvelle séance**. Le formulaire permet de renseigner le type, la date, les conditions météo (température, vent) et les résultats individuels de chaque pigeon participant (récupération, notes).

#### Détail d'une séance

Cliquer sur une séance pour consulter les résultats détaillés par pigeon.

<a id="s-historique"></a>
### 11.3 Historique pigeon

Vue chronologique des performances d'un pigeon spécifique.

Sélectionner un pigeon dans la liste déroulante puis cliquer sur **Charger l'historique**. L'affichage présente l'évolution de la récupération, des vitesses et des classements dans le temps.

<a id="s-nutrition"></a>
### 11.4 Nutrition

Module de gestion alimentaire. Organisé en **6 onglets** :

#### Onglet Mélanges (🔀)

Bibliothèque de formules de mélanges personnalisés.

**Liste des mélanges** : grille de cartes affichant pour chaque mélange son nom, l'usage (Récupération, Entraînement, Pré-panier, Enlogement), la description et la composition (ingrédients avec pourcentages).

**Boutons d'action par mélange :**

- ✏️ Modifier
- 📋 Dupliquer (crée un nouveau mélange identique avec le préfixe *"Copie de"*)
- 🗑️ Supprimer

**Créer un mélange :** cliquer sur **+ Créer un mélange**.

**Formulaire de mélange :**

- Nom (obligatoire)
- Usage (optionnel)
- Description (optionnel)
- Composition : liste d'ingrédients avec pourcentage pour chacun

**Gestion des pourcentages d'ingrédients :**

Chaque ingrédient dispose d'un curseur (slider) et d'un champ numérique. La somme de tous les pourcentages doit rester égale à 100%.

Lorsqu'un pourcentage est modifié, les autres ingrédients **non verrouillés** sont recalculés proportionnellement pour maintenir le total à 100%.

> [!TIP]
> **Système de verrouillage 🔒/🔓**
> Cliquer sur l'icône de cadenas d'un ingrédient pour le verrouiller (🔒) : son pourcentage est fixé et ne change pas lors des redistributions. Un ingrédient verrouillé peut être déverrouillé en cliquant à nouveau sur son cadenas.\
> **Règle n-2 :** on ne peut pas verrouiller plus de *n-2* ingrédients (au moins 2 doivent toujours rester déverrouillés pour permettre la redistribution).\
> **Limite des curseurs :** le maximum d'un curseur non verrouillé est automatiquement limité selon la formule `100 − somme des verrouillés − (nombre d'autres non verrouillés × 1%)`. Cela garantit qu'il sera toujours possible d'atteindre 100% en combinant tous les items.

#### Onglet Ingrédients (🌾)

Catalogue des matières premières entrant dans la composition des mélanges.

**Liste des ingrédients** : tableau avec :

- Nom
- Catégorie
- Valeurs nutritionnelles : protéines (%), lipides (%), glucides (%), énergie (kcal/kg)
- Notes éleveurs
- Boutons ✏️ et 🗑️

**Créer / modifier un ingrédient :** le formulaire comprend tous les champs ci-dessus. Les champs nutritionnels sont facultatifs.

#### Onglet Suppléments (💊)

Catalogue des suppléments (vitamines, minéraux, acides aminés…).

**Liste des suppléments** : tableau avec nom, type et description.

**Créer / modifier un supplément** : nom, type, description.

#### Onglet Plan alimentaire (📋)

Les plans alimentaires définissent une ration journalière sur une semaine en assignant un ou plusieurs mélanges avec leurs pourcentages à chaque jour.

**Liste des plans** : cartes affichant le nom du plan, sa description et un aperçu du planning hebdomadaire (jours avec mélanges).

**Boutons d'action par plan :**

- ✏️ Modifier
- 📋 Dupliquer
- 🗑️ Supprimer

**Créer / modifier un plan :**

- Nom (obligatoire)
- Description (optionnel)
- Pour chaque jour de la semaine (Lun–Dim) : ajouter un ou plusieurs mélanges avec un pourcentage

**Gestion des pourcentages de mélanges par jour :** la même logique de verrouillage et de redistribution proportionnelle que pour les ingrédients des mélanges s'applique ici :

- Curseur + champ numérique par mélange
- Redistribution automatique sur les mélanges non verrouillés
- Système de cadenas 🔒/🔓 avec règle n-2
- Limite dynamique des curseurs

#### Onglet Affectation (🎯)

Associe un plan alimentaire à des pigeons ou à des groupes de pigeons.

**Deux modes d'affectation :**

| Mode | Description |
|---|---|
| 🕊️ Individuel | Affecte le plan à un ou plusieurs pigeons précis |
| 👥 Groupe | Affecte le plan à tous les pigeons d'un groupe (statut) |

**Groupes disponibles pour l'affectation :** Actif, Reproducteur, Concours, Retraité *(les pigeons Perdu et Décédé ne peuvent pas recevoir d'affectation).*

**Liste des affectations** : affiche toutes les affectations avec le plan, le mode, la cible (groupe ou pigeon), la période (date de début / fin).

Pour les pigeons avec le statut <span class="badge badge-perdu">Perdu</span> ou <span class="badge badge-decede">Décédé</span>, un badge coloré (🟠 Perdu / ⚫ Décédé) est affiché dans la liste à côté du matricule, indiquant qu'ils conservent leur affectation historique mais ne sont plus actifs.

#### Onglet Calendrier (📅)

Vue hebdomadaire du planning alimentaire de la colonie.

**Navigation :** sélecteur de semaine en format ISO (YYYY-Www). Les boutons **◀** et **▶** permettent de naviguer semaine par semaine.

**Structure du calendrier :** tableau avec les 7 jours en colonnes et les pigeons/groupes en lignes :

| Ligne | Description |
|---|---|
| 👥 Groupe | Une ligne par groupe ayant une affectation de plan en mode groupe (ex : 👥 Concours). Affiche les mélanges du plan sur chaque jour. |
| 🕊️ Pigeon | Une ligne par pigeon ayant une affectation individuelle. Les pigeons Perdu et Décédé sont exclus. |

Chaque cellule du calendrier affiche, pour le jour concerné, les mélanges du plan sous forme de liste multiligne : nom du mélange + pourcentage.

<a id="s-analytics"></a>
### 11.5 Analytics

Tableau de bord analytique avec 4 graphiques calculés à partir des séances enregistrées :

1. **Tendance de récupération** : évolution dans le temps de l'indice de récupération moyen
2. **Charge hebdomadaire** : nombre de séances et intensité par semaine
3. **Température vs Récupération** : nuage de points corrélant les conditions météo à la récupération
4. **Régularité** : régularité d'entraînement des 5 pigeons les plus actifs

**KPI en haut de page :** total des séances, récupération globale moyenne, concours disputés, séances par semaine (moyenne).

<a id="s-ia"></a>
### 11.6 Recommandations IA

Analyse individuelle d'un pigeon, avec des conseils expliqués.

> [!TIP]
> **D'où viennent les conseils**
> L'écran s'appelle « Recommandations IA », mais Colomb n'utilise pas d'intelligence artificielle : les conseils viennent de règles colombophiles écrites d'avance (seuils et pondérations), appliquées aux séances du pigeon. Chaque conseil indique ce qui l'a déclenché.

**Utilisation :**

1. Sélectionner un pigeon dans la liste déroulante
2. Cliquer sur **Charger l'analyse** pour afficher les recommandations existantes
3. Cliquer sur **⚡ Analyser maintenant** pour lancer une nouvelle analyse complète

Si le pigeon n'a aucun conseil en cours, la page affiche **Aucun conseil actif pour ce pigeon** et invite à lancer une analyse.

**Pas assez de données, pas de conseil :** Colomb ne calcule rien si le pigeon n'a aucune séance d'entraînement sur les 30 derniers jours, ou si aucune de ces séances n'a de note de récupération. Un encadré **Pas assez de données** invite à saisir ses séances, ou à noter sa récupération (page **Séances**), puis à relancer l'analyse. Aucun score, aucune alerte et aucun conseil ne sont enregistrés.

**Moins de 3 séances : résultat indicatif.** Avec 1 ou 2 séances sur 30 jours, le score est calculé de la même façon, mais le conseil porte l'étiquette **Indicatif** et rappelle qu'il faut au moins 3 séances pour un conseil fiable. Il n'est alors jamais « Concours » (il devient « Entraînement ») ni « Réforme » (il devient « Repos »). Les conseils déjà enregistrés avec moins de 3 séances portent aussi l'étiquette, sur cette page, au tableau de bord et dans l'historique.

L'analyse prend en compte :

- le nombre de séances sur les 30 derniers jours ;
- les notes de récupération, et leur évolution sur les 7 derniers jours par rapport aux semaines précédentes ;
- le classement interne et le retour au colombier (heure de retour saisie ou non) ;
- les distances des séances.

Les notes de condition, de motivation et d'hydratation sont enregistrées et affichées ailleurs, mais ne changent pas le conseil.

> [!WARNING]
> **Notez la récupération et l'heure de retour à chaque séance**
> Sans aucune note de récupération sur 30 jours, Colomb ne donne pas de conseil (voir plus haut) ; une séance sans note est simplement ignorée dans la moyenne dès qu'une autre en a une. Une séance sans heure de retour, elle, compte comme un pigeon non rentré, ce qui fait baisser le score.

**L'âge** (yearling s'il est né dans l'année en cours, adulte sinon) ne change ni le score ni le type de conseil. Il adapte seulement certains textes : système conseillé (naturel pour un yearling, veuvage simplifié pour un adulte), durée du repos après une récupération insuffisante (12 jours pour un yearling, 10 pour un adulte) et conseils quand la forme est très basse.

Chaque recommandation affiche son type (**Concours**, **Entraînement**, **Repos** ou **Réforme**), un titre, une explication (séances, récupération, score global sur 100) et l'action conseillée. **✅ Résoudre** la range parmi les recommandations résolues ; **📝 Outcome** note ce qui s'est passé ensuite. La page montre aussi le dernier **📊 Snapshot sportif** (bouton **🔄 Créer snapshot**) et les **📋 Événements sport** du pigeon.

<a id="s-condition"></a>
### 11.7 Condition sportive

Vue détaillée de la condition d'un pigeon.

**Utilisation :** sélectionner un pigeon puis cliquer sur **Analyser**. Les indices viennent du dernier instantané du pigeon (« snapshot ») ; **🔄 Nouveau snapshot** le recalcule à partir de ses séances.

L'affichage comprend :

- **📊 Indices de condition sportive**, en jauges : récupération et condition (moyennes des 7 derniers jours), régularité, risque de fatigue et charge d'entraînement (séances des 30 derniers jours) ;
- une alerte **Risque de surcharge** quand le risque de fatigue est élevé, c'est-à-dire quand la récupération moyenne des 7 derniers jours est inférieure à 4/10. Sans note de récupération sur ces 7 jours, le risque de fatigue est inconnu : ni jauge ni alerte ;
- **📈 Tendances** (à partir de 2 séances) : récupération moyenne des 90 derniers jours comparée aux 90 précédents, nombre de séances sur 30 et sur 90 jours ;
- **🏥 Impact santé sur la condition** : les événements du module Santé des 90 derniers jours (8 au plus). Pour un traitement, une mention indicative selon son ancienneté : impact récent probable (7 jours), récupération en cours (30 jours), à surveiller (60 jours). Ces événements sont affichés pour information : ils ne changent ni les indices ni les conseils ;
- **🏃 Performances récentes** : les dernières séances du pigeon.

Sans aucune séance sur les 30 derniers jours, ni indice ni alerte : un message invite à saisir des séances.

<a id="s-colonie"></a>
### 11.8 Monitoring colonie

Vue d'ensemble de la colonie (hors pigeons décédés), à partir du dernier instantané (« snapshot ») de chaque pigeon.

- En haut : **Total pigeons**, **En forme**, **En repos** et **Surveillance médicale**.
- Une carte par pigeon, avec son badge et ses barres de récupération et de condition ; un clic ouvre sa page **Condition sportive**.
- Le graphique en anneau **📊 Répartition colonie**, avec le nombre de pigeons non évalués, et la liste des **Alertes colonie**.

| Classement | Règle |
|------------|-------|
| 😴 Repos | statut « Retraité » |
| 🔴 Alerte | risque de fatigue élevé, ou condition ou récupération (7 jours) inférieure à 3/10 |
| 🟡 Moyen | risque de fatigue moyen, ou condition inférieure à 5/10 |
| 💚 En forme | les autres pigeons évalués (une note absente compte comme 5/10) |
| ❓ Non évalué | pas encore d'instantané, instantané pris sans aucune séance sur 30 jours, ou sans aucune note de récupération ni de condition sur 7 jours |

Les pigeons **non évalués** ne sont comptés ni en **Surveillance médicale** ni dans les alertes. Pour évaluer un pigeon, saisissez ses séances avec leurs notes, puis créez son instantané depuis sa page **Condition sportive**.

---

<!-- rubrique : Référence -->

<a id="conventions" data-sommaire="12. Conventions métier"></a>
## 12. Conventions et règles métier

### Matricules

Le matricule est l'identifiant principal d'un pigeon, **obligatoire et unique**. Format libre, exemple courant : `FR-2024-123456`.

### Statuts Perdu et Décédé

Les statuts *Perdu* et *Décédé* ont des effets dans plusieurs modules :

- Exclus des sélections d'affectation nutritionnelle
- Exclus du calendrier nutrition
- Exclus du monitoring colonie (décédé uniquement)
- Visibles dans la liste des affectations avec badge informatif
- Non supprimables si des affectations nutritionnelles existent (voir [Pigeons](#pigeons), « Supprimer un pigeon »)

### Pourcentages (mélanges et plans)

- La somme des pourcentages doit toujours totaliser exactement **100 %**
- La redistribution est automatique et proportionnelle
- Au moins 2 items doivent rester déverrouillés
- Les curseurs sont plafonnés dynamiquement pour éviter tout dépassement

### Consanguinité

- Le coefficient informe, il ne bloque rien : seule une confirmation est demandée au niveau Très élevée à la création d'un couple.
- Pas de boucle généalogique : un pigeon ne peut être ni son propre parent, ni le parent d'un de ses ancêtres.
- Le calcul est refait à chaque affichage : modifier un père ou une mère met à jour tous les coefficients concernés.

### Statut Ancêtre (hors colombier)

- Compte dans les fiches, les arbres, les PDF de pedigree et tous les calculs de consanguinité.
- Exclu du tableau de bord, des formulaires de couple, de la matrice d'accouplement, des concours, des performances, de la santé et du module Sport (nutrition comprise).
- Visible dans la liste des pigeons (filtre Statut → Ancêtre). Il se crée depuis une case *Inconnu* de l'arbre ou en choisissant ce statut dans le formulaire du pigeon.
- Une installation existante est mise à jour automatiquement : le statut est ajouté à la base au démarrage du serveur.

### Couples et statuts

- Création d'un couple → les deux pigeons passent automatiquement en **Reproducteur**
- Dissolution → les deux pigeons repassent en **Actif**

### Exports PDF

Les exports PDF (fiche pigeon, pedigree) utilisent l'en-tête configurée dans **Mon Élevage**. Si aucun profil éleveur n'est renseigné, l'en-tête est vide.

<a id="erreurs" data-sommaire="13. Messages d'erreur"></a>
## 13. Messages d'erreur fréquents

| Message | Cause | Solution |
|---|---|---|
| *"Impossible de contacter l'API"* | Colomb a été quitté ou, sous Docker, le serveur backend n'est pas démarré | Relancer Colomb (raccourci) ou démarrer le serveur, puis cliquer sur **Réessayer** |
| *"Le matricule est obligatoire"* | Champ Matricule vide | Renseigner un matricule |
| *"Ce pigeon possède des affectations nutritionnelles actives"* | Tentative de suppression d'un pigeon avec des affectations | Marquer le pigeon comme **Perdu** à la place |
| *"Le père doit être un mâle"* | Sélection d'une femelle dans le champ Père | Choisir un pigeon de sexe mâle |
| *"La mère doit être une femelle"* | Sélection d'un mâle dans le champ Mère | Choisir un pigeon de sexe femelle |
| *"Boucle généalogique : … est un descendant de ce pigeon"* | Le père ou la mère choisi descend déjà de ce pigeon : il deviendrait son propre ancêtre | Vérifier le père et la mère choisis |
| *"Un pigeon ne peut pas être son propre parent"* | Le pigeon est choisi comme son propre père ou sa propre mère | Choisir un autre pigeon |
| *"Calcul impossible : la généalogie contient une boucle"* | Généalogie incohérente (par exemple après un import) | Corriger le père ou la mère du pigeon indiqué |
| *"… est une femelle : elle ne peut pas être le père"* (ou l'inverse) | Ajout d'un ancêtre depuis l'arbre : le matricule saisi existe déjà avec l'autre sexe | Vérifier le matricule saisi |
| *"Saisissez une année de naissance entre 1900 et 2100"* | Création d'un nouvel ancêtre sans année de naissance | Renseigner l'année |
| *"Choisissez un pigeon"* | Formulaire soumis sans pigeon sélectionné | Sélectionner un pigeon dans la liste |
| *"Erreur API"* | Erreur serveur générique | Consulter les logs du backend |

---

<a id="licence" data-sommaire="Mentions légales"></a>
## Mentions légales & Licence

**Développeur :** F. Tourneur\
**Contact :** [contact@colombier-et-basse-cour.fr](mailto:contact@colombier-et-basse-cour.fr)

**Licence — logiciel libre, GNU AGPL version 3 ou ultérieure**

Colomb est un logiciel libre : vous pouvez le redistribuer et le modifier selon les termes de la GNU Affero General Public License publiée par la Free Software Foundation, version 3 ou (à votre choix) toute version ultérieure.\
Colomb est fourni sans aucune garantie. Texte complet : fichier `LICENSE` fourni avec Colomb, ou [gnu.org/licenses/agpl-3.0.html](https://www.gnu.org/licenses/agpl-3.0.html).

**Code source :** [github.com/FredeHyeres/Colomb](https://github.com/FredeHyeres/Colomb)

*Copyright (C) 2025-2026 Fred Tourneur*
