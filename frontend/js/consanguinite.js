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

function consangBadge(analyse) {
  const c = consangCouleur(analyse.niveau);
  return `<span title="${t('consanguinite.aide')}"
    style="background:${c.bg}; color:${c.fg}; padding:4px 12px; border-radius:12px;
      font-weight:700; font-size:13px; display:inline-block; cursor:help;">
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

// [[2, 2], [3, 3]] → « 2×2, 3×3 » (génération côté père × côté mère)
function consangChemins(chemins) {
  return chemins.map(([p, m]) => `${p}×${m}`).join(', ');
}

// Bloc complet pour la fiche pigeon : badge, niveau, complétude,
// avertissement éventuel et principaux ancêtres communs (cliquables).
function consangBlocFiche(analyse, { maxAncetres = 3 } = {}) {
  const cadre = (contenu) => `
    <div style="margin-top:12px; background:white; border-radius:8px; padding:12px;
      border:1px solid var(--border);">
      <div style="font-size:11px; color:var(--text-light); margin-bottom:8px;
        text-transform:uppercase;">${t('consanguinite.titre')}</div>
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
        <span style="cursor:pointer; color:var(--accent); font-weight:600;"
          onclick="closeModal(); setTimeout(()=>openDetailPigeon('${a.id}'),150);">
          ${escHtml(a.matricule || '?')}</span>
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
    <div style="font-size:13px; margin-top:8px;">
      <span style="color:var(--text-light);">${t('consanguinite.ancetres_communs_label')}</span>
      ${listeAncetres}
    </div>
    ${analyse.chemins_tronques ? `
      <div style="font-size:11px; color:var(--text-light); margin-top:4px;">
        ${t('consanguinite.chemins_tronques')}</div>` : ''}`);
}
