# Consanguinité dans Colomb : constat, faisabilité, plan

> Plan validé le 2026-12-20 après 8 questions de cadrage. Une branche et une PR par livrable.

| Livrable | Branche | État |
|---|---|---|
| 1 — Socle et coefficient d'un pigeon | `feat/consanguinite-socle` | fait (PR #4) |
| 2 — Arbre pedigree | `feat/consanguinite-arbre` | fait (PR #5) |
| 3 — PDF du pedigree | `feat/consanguinite-pdf` | fait (PR #6) |
| 4 — Couples | `feat/consanguinite-couples` | fait (PR #7) |
| 5 — Matrice d'accouplement | `feat/consanguinite-matrice` | fait (PR #8) |
| 6 — Ancêtres hors colombier | `feat/consanguinite-ancetres` | fait |

## 1. Ce que l'app savait faire avant ce chantier

### Filiation
- `pigeons.pere_id` et `pigeons.mere_id` sont des clés étrangères vers `pigeons.id` (`backend/models/pigeon.py`). C'est le seul support de la généalogie, et il suffit pour le calcul.
- `_validate_parents` (`backend/routers/pigeons.py:23`) vérifie seulement que le parent existe et qu'il est du bon sexe. **Rien n'empêche un cycle** : un pigeon peut devenir son propre ancêtre. Un calcul sur toute l'ascendance bouclerait alors indéfiniment.
- Un ancêtre doit être un pigeon à part entière (matricule unique, année et sexe obligatoires). Il apparaît dans toute la colonie : tableau de bord, choix des couples… Seuls les statuts « Décédé » et « Perdu » l'excluent du module Sport.
- L'import et l'export CSV ignorent le père et la mère.

### Pedigree
- `GET /pigeons/{id}/pedigree` est récursif, avec une requête SQL par ancêtre. Il s'arrête à 4 niveaux : le pigeon, ses parents, ses grands-parents et ses arrière-grands-parents.
- `frontend/js/pedigree.js` (fenêtre) et `frontend/js/pedigree-pdf.js` (PDF A4 paysage) affichent ces 4 niveaux, avec environ 35 textes écrits en dur en français.

### Couples
- La table `couples` contient `male_id`, `femelle_id` et `annee`. Le formulaire `openAddCouple` propose deux listes déroulantes, sans information sur la parenté. Un jeune créé depuis une nichée reçoit automatiquement le père et la mère du couple.

### Données de démonstration (`seed_demo_fr/nl/en.py`, de structure identique)
- 32 pigeons sur 3 générations, dont 8 fondateurs. Au mieux, 2 générations d'ascendants sont connues.
- 4 accouplements frère × sœur donnent **10 jeunes à F = 25 %**. Un accouplement Éclair × Comète donnerait des jeunes à **F = 37,5 %**. Croiser deux lignées donne 0 %. C'est une bonne vitrine pour les tests manuels.

### Technique
- Le schéma est créé par `create_all`, qui n'ajoute ni colonne ni valeur d'enum à l'existant. Les migrations se font avec des scripts `migrate_*.py` ad hoc : Alembic n'est pas branché.
- Le projet n'a aucun test automatisé.

## 2. Faisabilité : oui

- **F(X)** = parenté entre le père et la mère de X. On la calcule avec la méthode récursive de la parenté, mémoïsée : f(a,a) = (1+F(a))/2 ; f(a,b) = ½[f(a, père de b) + f(a, mère de b)], où b est le plus « récent » des deux selon la profondeur généalogique. Un parent inconnu compte pour 0.
- **Contributions par ancêtre commun** : méthode des chemins de Wright, Σ (½)^(n1+n2+1)(1+F_A). Le **total affiché vient du calcul récursif exact**. La liste des chemins n'a qu'une valeur explicative et reçoit un plafond de sécurité, car le nombre de chemins peut exploser sur une ascendance profonde et très consanguine.
- **Accouplement envisagé** : F prévisionnel = f(mâle, femelle).
- **Coût** : une seule requête charge `id, pere_id, mere_id` pour tous les pigeons, puis le calcul se fait en mémoire, en quelques millisecondes.
- **Conditions** : il faut des ascendances renseignées (sinon F est un minimum, d'où l'indice de complétude), une seule fiche par ancêtre et aucun cycle (garde-fou du livrable 1).

## 3. Décisions de cadrage

| # | Sujet | Décision |
|---|---|---|
| Q1 | Profondeur | **Toute l'ascendance connue**, sans limite. Les ancêtres communs situés au-delà de l'arbre affiché sont listés sous l'arbre. |
| Q2 | Seuils | **4 niveaux fixés dans le code** (bornes basses incluses) : vert < 6,25 % · jaune 6,25–12,5 % · orange 12,5–25 % · rouge ≥ 25 %. Les seuils sont définis dans le backend, qui renvoie le niveau ; le frontend ne fait qu'associer niveau et couleur. |
| Q3 | Alerte à la création d'un couple | Bandeau coloré dès que le mâle et la femelle sont choisis. **Au niveau rouge, une fenêtre demande confirmation** (parenté et ancêtres communs). L'app ne bloque jamais, ni dans l'interface ni côté backend. |
| Q4 | Affichage | Fiche pigeon et arbre, PDF, écran des couples **et matrice d'accouplement**. |
| Q5 | Stockage | **Calcul à la volée**, sans migration pour le calcul. |
| Q6 | Ancêtres extérieurs | **Statut « Ancêtre (hors colombier) » et création depuis une case « Inconnu » de l'arbre.** C'est la dernière étape et elle demande une migration de l'enum. |
| Q7 | Traduction | Nouveaux textes en fr/nl/en, **et traduction complète de `pedigree.js` et `pedigree-pdf.js`**. La police du PDF reste hors périmètre. |
| Q8 | Complétude | **Indice affiché sur les 3 générations de l'arbre** : « Pedigree connu à 43 % (6/14) ». Sous 50 %, l'app ajoute la mention « coefficient probablement sous-estimé ». |

### Choix par défaut (non posés en question, modifiables)
- **Ancêtres communs mis en évidence** : seuls ceux qui relient le père et la mère, donc qui contribuent à F(X). Un ancêtre répété d'un seul côté n'est pas marqué.
- **Format** : pourcentage selon la langue, avec 2 décimales au plus (« 6,25 % », « 37,5 % », « 0 % »).
- **Tests** : `backend/tests/test_consanguinite.py` avec pytest, ajouté à `requirements.txt` (application locale, image Docker unique).
  `backend/tests/test_couples_simulation.py` (livrables 4 et 5) teste l'API des couples et de la matrice, et `backend/tests/test_ancetres.py` (livrable 6) l'ajout d'un parent depuis l'arbre ; ils ont besoin de FastAPI et de la configuration de la base, donc ils ne tournent que dans le conteneur et sont ignorés ailleurs : `docker exec -w /app colombo_backend python -m pytest`.
- **Livraison** : une branche et une PR par livrable (`feat/consanguinite-…`), messages de commit conventionnels en français. Le backend est redémarré (`docker restart colombo_backend`) après chaque modification. Ce plan sera versionné dans `docs/` au premier livrable.
- **Documentation** : `REGLES_METIER.md` est mis à jour à chaque livrable (nouvelles règles G4 et suivantes, puis C5 et suivantes).

## 4. Plan par tranches livrables

### Livrable 1 — Socle et coefficient d'un pigeon
- Garde-fou anti-cycle dans `_validate_parents` : refus (400) si le parent choisi est le pigeon lui-même ou l'un de ses descendants.
- Service pur `backend/services/consanguinite.py` : chargement du graphe en une requête, parenté, F, ancêtres communs et contributions, complétude sur 3 générations, niveau d'alerte.
- Tests unitaires sur des cas connus : frère × sœur 25 %, demi-frères 12,5 %, cousins germains 6,25 %, père × fille 25 %, ancêtre lui-même consanguin, parents inconnus 0 %, F = 37,5 % sur le cas Éclair × Comète, refus d'un cycle.
- `GET /pigeons/{id}/consanguinite` renvoie `{coefficient, niveau, completude: {connus, total, pourcentage}, ancetres_communs: [{id, matricule, contribution, chemins}]}`.
- Badge coloré sur la fiche pigeon (coefficient, niveau, complétude). Textes en fr/nl/en.
- **Acceptation** : sur la démo, Éclair affiche 25 % en rouge et « Pedigree connu à 43 % (6/14) » ; Aquilon affiche 0 % en vert ; un cycle est refusé.

### Livrable 2 — Arbre pedigree
- En-tête de la fenêtre : coefficient, niveau et complétude.
- Chaque ancêtre commun visible dans l'arbre porte un marqueur (même couleur et même numéro à chaque occurrence).
- Sous l'arbre, une liste « Ancêtres communs » donne pour chacun le matricule, le nombre de chemins et la contribution, y compris au-delà des 3 générations affichées.
- Traduction complète de `pedigree.js`.
- **Acceptation** : sur Éclair, Sultan et Perle sont marqués et leurs contributions totalisent 25 % ; l'arbre s'affiche en nl et en en.

### Livrable 3 — PDF du pedigree
- Coefficient et complétude dans l'en-tête, marqueurs numérotés sur les ancêtres communs, légende des ancêtres communs. La légende occupe la colonne libre à droite de l'arbre plutôt que le bas de page, où l'arbre prend déjà toute la hauteur.
- Traduction complète de `pedigree-pdf.js`.
- **Acceptation** : le PDF d'Éclair montre 25 % et les marqueurs ; le PDF est généré en fr/nl/en.

### Livrable 4 — Couples
- `GET /couples/simulation?male_id=&femelle_id=` renvoie le coefficient prévisionnel, le niveau et les ancêtres communs, plus le lien direct entre les deux pigeons (père et fille, frère et sœur…).
- Formulaire de création : calcul dès que les deux pigeons sont choisis, bandeau coloré, confirmation au niveau rouge. La confirmation permet de revenir au formulaire sans perdre la saisie.
- Colonne « Consanguinité des jeunes » dans la liste des couples, et bloc dédié dans le détail d'un couple. Le coefficient de la liste est calculé par `GET /couples/` (champ `consanguinite`), en une seule lecture de la généalogie.
- **Acceptation** : choisir Éclair × Comète affiche 37,5 % en rouge et demande confirmation ; Hermès × Zéphyr affiche 0 % sans confirmation ; les couples C3 et C4 de la démo affichent 25 % dans la liste.

### Livrable 5 — Matrice d'accouplement
- Un nouveau bouton dans l'écran Couples ouvre un tableau mâles × femelles. Il exclut les pigeons perdus, décédés et, après le livrable 6, les ancêtres. Un filtre « reproducteurs seulement » est proposé.
- Chaque case affiche le coefficient prévisionnel coloré. Un clic sur une case ouvre le formulaire de couple prérempli.
- Endpoint groupé `GET /couples/matrice` (une seule mémoïsation pour toutes les paires). Il renvoie les mâles, les femelles et, pour chaque paire, le coefficient, le niveau, la fiabilité du pedigree des jeunes (complétude ≥ 50 %) et l'id du couple actif s'il existe ; `?reproducteurs=true` applique le filtre.
- Ajouts au plan : « ? » sur les cases dont le pedigree des jeunes est connu à moins de 50 % (règle Q8) ; cadre foncé sur les couples actifs déjà formés, dont la case ouvre le détail du couple. Après une création depuis la matrice, l'écran reste sur la matrice.
- **Acceptation** : sur la démo, toutes les paires s'affichent en moins d'une seconde, avec des couleurs cohérentes avec le livrable 4.

### Livrable 6 — Ancêtres hors colombier
- Script de migration : `ALTER TYPE statut ADD VALUE 'ancetre'`, plus l'enum Python et les traductions du statut.
- Pigeons au statut « ancêtre » exclus des compteurs du tableau de bord, des listes de choix des couples, de la matrice, du sport, de la nutrition et des concours ; filtrables dans la liste des pigeons.
- Un clic sur une case « Inconnu » de l'arbre ouvre un formulaire court (matricule, année ; le sexe est imposé par la position dans l'arbre). L'ancêtre est créé avec le statut « ancêtre » et relié à l'enfant.
- **Acceptation** : un ancêtre créé depuis l'arbre n'apparaît ni dans le tableau de bord ni dans les choix de couple ; le coefficient et la complétude se mettent à jour.
- Réalisation :
  - migration `migrate_statut_ancetre.py`, doublée de `alembic/versions/0012_add_statut_ancetre.py` ;
  - endpoint `POST /pigeons/{id}/parent` (rôle, matricule, année). Il relie le pigeon de ce matricule s'il existe, casse ignorée ; sinon il le crée au statut ancêtre, dans la même transaction que le lien. Il renvoie 409 si la case a été renseignée entre-temps, 400 si le sexe ne convient pas ou si le lien crée une boucle, et 422 s'il faut créer le pigeon et que l'année manque.
- Ajouts au plan :
  - **Relier un pigeon déjà enregistré** : le formulaire le signale dès la saisie du matricule. Sans cela, un même ancêtre ne pourrait pas servir à deux pigeons, ni donc devenir un ancêtre commun.
  - **Affichage des générations** : l'arbre affiche une génération dès que la précédente compte un pigeon connu. Sinon, aucune case inconnue n'apparaissait au-dessus d'un fondateur ou d'un pigeon sans grands-parents.
  - **Performances et santé** : leurs listes de choix excluent aussi les ancêtres.
  - **Migration au démarrage** : le backend la rejoue à chaque démarrage, sans effet si elle est déjà faite. Une base existante est donc à jour sans commande manuelle.
- Correctif en passant : l'en-tête et la liste des ancêtres communs de l'arbre (livrable 2) avaient un fond blanc fixe, illisible en thème sombre. Ils prennent maintenant le fond des cartes.

### Hors périmètre
Seuils réglables par l'éleveur (étape ultérieure possible), consanguinité génomique, parenté moyenne de la population, import et export CSV des parents, police du PDF.

## 5. Remarques en passant (non corrigées, hors sujet)
- ~~`pedigree.js:103-124` : la couleur est indexée sur `'mâle'` alors que la valeur réelle est `'male'`.~~ Corrigé au livrable 2.
- `backend/check_structure.py` attend des types `sexe_enum`, `statut_enum`… alors que PostgreSQL les nomme `sexe`, `statut`… : son contrôle des enums les signale tous comme introuvables (la valeur `ancetre` y a seulement été ajoutée).
- Revenir à une version antérieure au livrable 6 alors que des pigeons ont le statut « ancêtre » ferait échouer leur lecture (valeur d'enum inconnue de l'ancien code).
- `GET /pigeons/{id}/pedigree` envoie jusqu'à 15 requêtes SQL séquentielles. On peut le réécrire avec le chargement en une seule requête du livrable 1 (gain de performance, pas indispensable).
- Sous 900 px de large environ, barre latérale visible, toutes les pages débordent horizontalement (tableau de bord, liste des couples…) : `.main`, élément flex sans `min-width: 0`, s'élargit à la barre du haut (recherche et boutons, 435 px) et aux tableaux larges. La matrice d'accouplement y échappe grâce à `contain: inline-size` sur son cadre.
