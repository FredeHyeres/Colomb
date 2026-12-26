# Bibliothèques et polices tierces

Copies locales, pour que Colomb fonctionne sans connexion Internet. Les
fichiers sont ceux des paquets npm officiels, non modifiés (intégrité du
paquet vérifiée avec la somme publiée par le registre npm).

Chaque composant garde sa licence, dont le texte est dans son dossier.
Toutes sont compatibles avec la licence de Colomb (GNU AGPL v3 ou
ultérieure) : MIT pour les bibliothèques, SIL Open Font License 1.1 pour
les polices.

| Dossier | Contenu | Version | Source | Licence |
|---|---|---|---|---|
| `jspdf/` | `jspdf.umd.min.js` (PDF : fiche pigeon, pedigree) | 2.5.1 | npm `jspdf` | MIT (`jspdf/LICENSE`) |
| `chart.js/` | `chart.umd.js` (graphiques du module Sport) | 4.4.4 | npm `chart.js` | MIT (`chart.js/LICENSE.md`) |
| `polices/inter/` | Inter, police variable, latin et latin étendu | paquet 5.3.2 | npm `@fontsource-variable/inter` | SIL OFL 1.1 (`polices/inter/LICENSE`) |
| `polices/playfair-display/` | Playfair Display, police variable, latin et latin étendu | paquet 5.3.1 | npm `@fontsource-variable/playfair-display` | SIL OFL 1.1 (`polices/playfair-display/LICENSE`) |

`polices/polices.css` déclare les deux familles sous les noms utilisés par
`style.css` et `sport/sport.css` (« Inter », « Playfair Display »).

Remplace les adresses externes utilisées jusqu'ici :

- `https://cdnjs.cloudflare.com/ajax/libs/jspdf/2.5.1/jspdf.umd.min.js` :
  fichier identique octet pour octet ;
- `https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js` :
  jsDelivr sert le même fichier `chart.umd.js`, précédé d'un commentaire ;
- `https://fonts.googleapis.com/css2?family=Playfair+Display…&family=Inter…`.

Empreintes SHA-256 :

```
98ccf17aa10c20bb1301762618fcc9b6ab3a4e7f26b6071d64d0b41154df3875  jspdf/jspdf.umd.min.js
fed6a739f8d0f0687174de6cd14745fc0fc7809144ab113d22908a26bf0d7fea  chart.js/chart.umd.js
7607354f1c7c3affaa83d5efbc70b35528d5f4a9d2976f5537c21a5ffc9caa90  polices/inter/inter-latin-wght-normal.woff2
8bfb02595f5ea5b0869793008207c2b3cd9f8bebb4760c53f761c23c5d80b110  polices/inter/inter-latin-ext-wght-normal.woff2
e0c764a8e9e1cce92163c55bac4b2ad6cd4cf8c696ce2289ab5c41565e65b7e2  polices/playfair-display/playfair-display-latin-wght-normal.woff2
42898ad49a6b23f32b109243e1df596edf831015ed685f429e4dafbb181d599d  polices/playfair-display/playfair-display-latin-ext-wght-normal.woff2
```
