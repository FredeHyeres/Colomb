// ===== CONSANGUINITÉ (coefficient de Wright) =====
// Helpers d'affichage partagés (fiche pigeon, puis pedigree et couples).
// Les seuils sont définis côté backend (services/consanguinite.py), qui
// renvoie directement le niveau : ce fichier ne fait que l'afficher.

const CONSANG_COULEURS = {
  faible:      { bg: '#27AE60', fg: '#FFFFFF' },
  moderee:     { bg: '#F1C40F', fg: '#4D3B00' },
  elevee:      { bg: '#E67E22', fg: '#FFFFFF' },
  tres_elevee: { bg: '#C0392B', fg: '#FFFFFF' },
};

function consangCouleur(niveau) {
  return CONSANG_COULEURS[niveau] || CONSANG_COULEURS.faible;
}

// 0.0625 → « 6,25 % » (fr), « 6,25% » (nl), « 6.25% » (en)
function fmtPourcent(valeur, decimales = 2) {
  return new Intl.NumberFormat(getLocaleCode(), {
    style: 'percent',
    maximumFractionDigits: decimales,
  }).format(valeur || 0);
}

// Récupère l'analyse d'un pigeon ; en cas d'échec, renvoie { erreur }.
// Une boucle généalogique répond 409 (pas de notification dans apiFetch).
async function fetchConsanguinite(pigeonId) {
  try {
    return await apiFetch(`/pigeons/${pigeonId}/consanguinite`);
  } catch (err) {
    return { erreur: err.status === 409 ? 'boucle' : 'autre' };
  }
}

// Consanguinité prévisionnelle des jeunes d'un couple (envisagé ou existant),
// avec le lien direct entre les deux pigeons. En cas d'échec : { erreur }.
async function fetchSimulationCouple(maleId, femelleId) {
  try {
    const params = new URLSearchParams({ male_id: maleId, femelle_id: femelleId });
    return await apiFetch(`/couples/simulation?${params}`);
  } catch (err) {
    return { erreur: err.status === 409 ? 'boucle' : 'autre' };
  }
}

// Pastille colorée du coefficient. `compact` : taille des pastilles des
// tableaux (liste des couples), avec le niveau en infobulle.
function consangBadge(analyse, { compact = false } = {}) {
  const c = consangCouleur(analyse.niveau);
  const titre = compact ? t(`consanguinite.niveau.${analyse.niveau}`) : t('consanguinite.aide');
  const taille = compact ? 'padding:2px 10px; font-size:12px;' : 'padding:4px 12px; font-size:13px;';
  return `<span title="${titre}"
    style="background:${c.bg}; color:${c.fg}; ${taille} border-radius:12px;
      font-weight:700; display:inline-block; cursor:help; white-space:nowrap;">
    ${fmtPourcent(analyse.coefficient)}</span>`;
}

function consangCompletude(analyse) {
  const { connus, total } = analyse.completude;
  return t('consanguinite.completude', {
    pourcentage: fmtPourcent(total ? connus / total : 0, 0),
    connus,
    total,
  });
}

// [[2, 2], [3, 3]] → « 2×2, 3×3 » (génération côté père × côté mère).
// Au-delà de `max` chemins, la liste se termine par « … ».
function consangChemins(chemins, max = Infinity) {
  const texte = chemins.slice(0, max).map(([p, m]) => `${p}×${m}`).join(', ');
  return chemins.length > max ? `${texte}, …` : texte;
}

// Couleurs des marqueurs d'ancêtres communs (arbre pedigree, puis PDF).
// Elles se distinguent du bleu et du rouge des sexes et des couleurs de niveau.
const CONSANG_MARQUEURS = [
  '#8E44AD', '#16A085', '#D81B60', '#3949AB',
  '#A0522D', '#546E7A', '#827717', '#00838F',
];

// Numéro et couleur de chaque ancêtre commun, dans l'ordre renvoyé par le
// backend (contribution décroissante) : Map id → { numero, couleur }.
function consangMarqueurs(analyse) {
  const marqueurs = new Map();
  (analyse?.ancetres_communs || []).forEach((a, i) => {
    marqueurs.set(a.id, {
      numero: i + 1,
      couleur: CONSANG_MARQUEURS[i % CONSANG_MARQUEURS.length],
    });
  });
  return marqueurs;
}

// Pastille ronde numérotée d'un ancêtre commun.
function consangPastille(marqueur, taille = 20) {
  return `<span style="display:inline-flex; align-items:center; justify-content:center;
    width:${taille}px; height:${taille}px; border-radius:50%; flex-shrink:0;
    background:${marqueur.couleur}; color:#FFFFFF; font-weight:700;
    font-size:${Math.round(taille * 0.55)}px; line-height:1;">${marqueur.numero}</span>`;
}

// Bloc complet pour la fiche pigeon et les couples : badge, niveau,
// complétude, avertissement éventuel, lien direct (couples) et principaux
// ancêtres communs.
//   titre    : intitulé du bloc (« Consanguinité des jeunes » pour un couple)
//   liens    : ancêtres cliquables (faux dans un formulaire en cours de saisie)
//   bandeau  : liseré et fond teintés de la couleur du niveau
function consangBlocFiche(analyse, {
  maxAncetres = 3,
  titre = t('consanguinite.titre'),
  liens = true,
  bandeau = false,
} = {}) {
  const teinte = bandeau && analyse && !analyse.erreur ? consangCouleur(analyse.niveau).bg : null;
  const cadre = (contenu) => `
    <div style="margin-top:12px; background:${teinte ? teinte + '14' : 'white'};
      border-radius:8px; padding:12px; border:1px solid var(--border);
      ${teinte ? `border-left:4px solid ${teinte};` : ''}">
      <div style="font-size:11px; color:var(--text-light); margin-bottom:8px;
        text-transform:uppercase;">${titre}</div>
      ${contenu}
    </div>`;

  if (!analyse || analyse.erreur) {
    const message = analyse?.erreur === 'boucle'
      ? t('consanguinite.erreur_boucle')
      : t('consanguinite.erreur');
    return cadre(`<div style="font-size:13px; color:#C0392B;">⚠️ ${message}</div>`);
  }

  const ancetres = analyse.ancetres_communs || [];
  const visibles = ancetres.slice(0, maxAncetres);
  const restants = ancetres.length - visibles.length;

  const listeAncetres = ancetres.length === 0
    ? `<span style="color:var(--text-light);">${t('consanguinite.aucun_ancetre_commun')}</span>`
    : visibles.map(a => `
        ${liens
          ? `<span style="cursor:pointer; color:var(--accent); font-weight:600;"
              onclick="closeModal(); setTimeout(()=>openDetailPigeon('${a.id}'),150);">
              ${escHtml(a.matricule || '?')}</span>`
          : `<strong>${escHtml(a.matricule || '?')}</strong>`}
        <span style="color:var(--text-light);">
          ${fmtPourcent(a.contribution)} · ${consangChemins(a.chemins)}</span>`
      ).join('<span style="color:var(--border); margin:0 6px;">|</span>')
      + (restants > 0
          ? ` <span style="color:var(--text-light);">${t('consanguinite.autres', { count: restants })}</span>`
          : '');

  return cadre(`
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;">
      ${consangBadge(analyse)}
      <strong>${t(`consanguinite.niveau.${analyse.niveau}`)}</strong>
      <span style="font-size:12px; color:var(--text-light);">${consangCompletude(analyse)}</span>
    </div>
    ${analyse.completude.fiable ? '' : `
      <div style="font-size:12px; color:#B9770E; margin-top:6px;">
        ⚠️ ${t('consanguinite.sous_estime')}</div>`}
    ${analyse.lien ? `
      <div style="font-size:13px; margin-top:8px;">
        <span style="color:var(--text-light);">${t('consanguinite.lien_label')}</span>
        <strong>${t(`consanguinite.lien.${analyse.lien}`)}</strong></div>` : ''}
    <div style="font-size:13px; margin-top:8px;">
      <span style="color:var(--text-light);">${t('consanguinite.ancetres_communs_label')}</span>
      ${listeAncetres}
    </div>
    ${analyse.chemins_tronques ? `
      <div style="font-size:11px; color:var(--text-light); margin-top:4px;">
        ${t('consanguinite.chemins_tronques')}</div>` : ''}`);
}
