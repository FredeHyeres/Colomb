# 🕊️ Manuel d'utilisation — Colomb

**Application de gestion d'élevage colombophile**\
Version 4.0 — Décembre 2026

**Développeur :** F. Tourneur — [contact@colombier-et-basse-cour.fr](mailto:contact@colombier-et-basse-cour.fr)

**Licence :** logiciel libre, GNU Affero General Public License version 3 ou ultérieure (AGPL-3.0-or-later).

<!-- Source unique du manuel : MANUEL_UTILISATION.html et
     frontend/MANUEL_UTILISATION.html en sont fabriqués par
     « python fabriquer_manuel.py ». Ne modifier que ce fichier. -->

---

## Table des matières

1. [Présentation générale](#presentation)
2. [Démarrage](#demarrage)
3. [Tableau de bord](#dashboard)
4. [Pigeons](#pigeons)
5. [Lignées](#lignees)
6. [Performances](#performances)
7. [Santé](#sante)
8. [Couples & Reproduction](#couples)
    - [Consanguinité et matrice d'accouplement](#consanguinite)
9. [Mon Élevage](#eleveur)
10. [Module Sport & IA](#sport)
    - [Dashboard Sport](#s-dashboard)
    - [Séances d'entraînement](#s-seances)
    - [Historique pigeon](#s-historique)
    - [Nutrition](#s-nutrition)
    - [Analytics](#s-analytics)
    - [Recommandations IA](#s-ia)
    - [Condition sportive](#s-condition)
    - [Monitoring colonie](#s-colonie)
11. [Conventions et règles métier](#conventions)
12. [Messages d'erreur fréquents](#erreurs)

[Mentions légales](#licence)

<!-- rubrique : Général -->

<a id="presentation"></a>
## 1. Présentation générale

Colomb est une application web de gestion d'élevage de pigeons voyageurs. Elle se compose de deux espaces distincts accessibles depuis la barre de navigation latérale :

- **Colomb — Gestion d'élevage** (`/`) : suivi des pigeons, lignées, pedigrees et consanguinité, performances, santé, couples et profil éleveur.
- **Colomb Sport** (`/sport/`) : entraînements, nutrition, analyses statistiques et recommandations par intelligence artificielle.

Les deux espaces communiquent avec le même serveur backend. Le lien **🏃 Sport & IA** en bas de la barre de navigation de l'espace élevage permet de basculer vers le module sport.

<a id="demarrage"></a>
## 2. Démarrage

L'application nécessite que le serveur backend soit démarré avant toute utilisation. Au premier chargement, le tableau de bord tente de contacter l'API jusqu'à **5 fois** (une tentative par seconde). Si l'API reste inaccessible, le message *"Impossible de contacter l'API"* s'affiche avec un bouton **Réessayer**.

> [!TIP]
> **Adresse par défaut**
> Frontend : `http://localhost` (port 80) — API : `http://localhost:8001`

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

**Identité :**

- Prénom et nom
- Association
- Numéro d'éleveur

**Colombier :**

- Adresse
- Téléphone
- Email

**Photo du colombier :** cliquer sur **📷 Changer la photo** pour charger une image.

**Aperçu en-tête PDF :** un aperçu de la carte de visite qui apparaîtra dans les exports PDF est affiché en temps réel à gauche.

Les modifications sont enregistrées via le bouton **💾 Enregistrer**.

<!-- rubrique : Sport & IA -->

<a id="sport"></a>
## 10. Module Sport & IA

Accessible via le lien **🏃 Sport & IA** en bas de la navigation de l'espace élevage, ou directement à l'adresse `/sport/`.

La navigation du module Sport est dans la barre latérale gauche (menu hamburger sur mobile). Le lien **← Retour Élevage** revient à l'espace principal.

<a id="s-dashboard"></a>
### 10.1 Dashboard Sport

Page d'accueil du module Sport. Affiche une synthèse des indicateurs clés :

- Nombre total de séances enregistrées
- Récupération globale moyenne (calculée sur toutes les séances)
- Nombre de concours
- Autres métriques agrégées

<a id="s-seances" data-sommaire="10.2 Séances"></a>
### 10.2 Séances d'entraînement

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
### 10.3 Historique pigeon

Vue chronologique des performances d'un pigeon spécifique.

Sélectionner un pigeon dans la liste déroulante puis cliquer sur **Charger l'historique**. L'affichage présente l'évolution de la récupération, des vitesses et des classements dans le temps.

<a id="s-nutrition"></a>
### 10.4 Nutrition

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
### 10.5 Analytics

Tableau de bord analytique avec 4 graphiques calculés à partir des séances enregistrées :

1. **Tendance de récupération** : évolution dans le temps de l'indice de récupération moyen
2. **Charge hebdomadaire** : nombre de séances et intensité par semaine
3. **Température vs Récupération** : nuage de points corrélant les conditions météo à la récupération
4. **Régularité** : régularité d'entraînement des 5 pigeons les plus actifs

**KPI en haut de page :** total des séances, récupération globale moyenne, nombre de concours.

<a id="s-ia"></a>
### 10.6 Recommandations IA

Analyse individuelle d'un pigeon par intelligence artificielle.

**Utilisation :**

1. Sélectionner un pigeon dans la liste déroulante
2. Cliquer sur **Charger l'analyse** pour afficher les recommandations existantes
3. Cliquer sur **⚡ Analyser maintenant** pour lancer une nouvelle analyse complète

L'analyse IA prend en compte :

- L'historique des séances et performances du pigeon
- La condition sportive (récupération, charge d'entraînement)
- Le profil génétique (lignée)
- La catégorie d'âge

Les recommandations s'affichent sous forme de fiches colorées indiquant le domaine (entraînement, nutrition, santé…), le niveau de priorité et un commentaire explicatif.

<a id="s-condition"></a>
### 10.7 Condition sportive

Analyse détaillée de la condition sportive d'un pigeon spécifique.

**Utilisation :** sélectionner un pigeon puis cliquer sur **Analyser**.

L'affichage comprend :

- Indices circulaires de condition (forme physique, récupération, régularité)
- Tendances sur les dernières séances
- Alertes si des indicateurs sont dégradés
- Intégration des événements santé récents

<a id="s-colonie"></a>
### 10.8 Monitoring colonie

Vue d'ensemble de toute la colonie (hors pigeons décédés).

Affiche une carte individuelle par pigeon avec son dernier snapshot sportif. Les pigeons sont catégorisés visuellement selon leur niveau de forme. Un graphique en anneau (doughnut) présente la répartition de la colonie par catégorie de condition.

---

<!-- rubrique : Référence -->

<a id="conventions" data-sommaire="11. Conventions métier"></a>
## 11. Conventions et règles métier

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

<a id="erreurs" data-sommaire="12. Messages d'erreur"></a>
## 12. Messages d'erreur fréquents

| Message | Cause | Solution |
|---|---|---|
| *"Impossible de contacter l'API"* | Le serveur backend n'est pas démarré | Démarrer le serveur et cliquer sur **Réessayer** |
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
