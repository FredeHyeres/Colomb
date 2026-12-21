// ===== AFFICHAGE PEDIGREE =====
// Arbre sur 4 niveaux (pigeon, parents, grands-parents, arrière-grands-parents),
// avec le coefficient de consanguinité en tête et les ancêtres communs
// numérotés dans l'arbre puis listés dessous (voir consanguinite.js).
// Une case inconnue au-dessus d'un pigeon connu permet d'ajouter l'ancêtre
// (règle G14, formulaire en fin de fichier).

async function openPedigree(pigeonId) {
  openModal(t('pedigree.titre'), `<div class="loading">${t('common.loading')}</div>`);

  try {
    const [data, analyse] = await Promise.all([
      apiFetch(`/pigeons/${pigeonId}/pedigree`),
      fetchConsanguinite(pigeonId),
    ]);
    document.getElementById('modal-body').innerHTML = buildPedigreeHTML(data, analyse);

    // Agrandir la modal pour le pedigree
    document.getElementById('modal').style.maxWidth = '95vw';
    document.getElementById('modal').style.width = '1100px';
  } catch(err) {
    document.getElementById('modal-body').innerHTML = `
      <div class="empty-state">
        <div class="empty-state-icon">❌</div>
        <div class="empty-state-text">${t('pedigree.erreur_chargement')}</div>
      </div>`;
  }
}

function buildPedigreeHTML(pigeon, analyse) {
  const marqueurs = analyse && !analyse.erreur ? consangMarqueurs(analyse) : new Map();
  // `enfant` : le pigeon dont la case est le père ou la mère. S'il est connu,
  // la case inconnue sert à ajouter l'ancêtre.
  const carte = (p, type, sexe, enfant) => pedigreeCard(p, type, sexe, marqueurs,
    enfant ? { racine: pigeon.id, enfant: enfant.id } : null);
  // Une génération s'affiche dès que la précédente compte un pigeon connu.
  const avecGrandsParents = hasGeneration(pigeon, 2);
  const avecArriereGrandsParents = hasGeneration(pigeon, 3);

  return `
    ${pedigreeEntete(analyse)}

    <div style="overflow-x:auto; padding:6px 4px 16px;">
      <div style="display:flex; align-items:stretch; gap:0; min-width:900px;">

        <!-- COLONNE 1 : Pigeon principal -->
        <div style="display:flex; align-items:center; flex-shrink:0;">
          ${carte(pigeon, 'principal')}
        </div>

        <!-- CONNECTEUR -->
        <div style="display:flex; align-items:center;">
          ${connecteur()}
        </div>

        <!-- COLONNE 2 : Parents -->
        <div style="display:flex; flex-direction:column; justify-content:center; gap:8px; flex-shrink:0;">
          <div style="display:flex; align-items:center;">
            ${carte(pigeon.pere, 'pere', 'male', pigeon)}
            ${avecGrandsParents && pigeon.pere ? connecteur() : ''}
          </div>
          <div style="display:flex; align-items:center;">
            ${carte(pigeon.mere, 'mere', 'femelle', pigeon)}
            ${avecGrandsParents && pigeon.mere ? connecteur() : ''}
          </div>
        </div>

        <!-- COLONNE 3 : Grands-parents -->
        ${avecGrandsParents ? `
        <div style="display:flex; flex-direction:column; justify-content:center; gap:4px; flex-shrink:0;">
          ${carte(pigeon.pere?.pere, 'gp', 'male', pigeon.pere)}
          ${carte(pigeon.pere?.mere, 'gp', 'femelle', pigeon.pere)}
          ${carte(pigeon.mere?.pere, 'gp', 'male', pigeon.mere)}
          ${carte(pigeon.mere?.mere, 'gp', 'femelle', pigeon.mere)}
        </div>` : ''}

        <!-- COLONNE 4 : Arrière-grands-parents -->
        ${avecArriereGrandsParents ? `
        <div style="display:flex; flex-direction:column; justify-content:center; gap:2px; flex-shrink:0;">
          ${carte(pigeon.pere?.pere?.pere, 'agp', 'male', pigeon.pere?.pere)}
          ${carte(pigeon.pere?.pere?.mere, 'agp', 'femelle', pigeon.pere?.pere)}
          ${carte(pigeon.pere?.mere?.pere, 'agp', 'male', pigeon.pere?.mere)}
          ${carte(pigeon.pere?.mere?.mere, 'agp', 'femelle', pigeon.pere?.mere)}
          ${carte(pigeon.mere?.pere?.pere, 'agp', 'male', pigeon.mere?.pere)}
          ${carte(pigeon.mere?.pere?.mere, 'agp', 'femelle', pigeon.mere?.pere)}
          ${carte(pigeon.mere?.mere?.pere, 'agp', 'male', pigeon.mere?.mere)}
          ${carte(pigeon.mere?.mere?.mere, 'agp', 'femelle', pigeon.mere?.mere)}
        </div>` : ''}

      </div>
    </div>

    ${pedigreeAncetresCommuns(analyse, marqueurs, idsAffiches(pigeon))}

    <div class="form-actions">
      <button class="btn btn-secondary" onclick="
        document.getElementById('modal').style.width='560px';
        closeModal();">
        ${t('common.close')}
      </button>
      <button class="btn btn-primary" style="background:#27AE60; border-color:#27AE60;"
        onclick="exportPedigreePDF('${pigeon.id}')">
        ${t('pedigree.export_pdf')}
      </button>
    </div>`;
}

// ===== EN-TÊTE : COEFFICIENT DE CONSANGUINITÉ =====
function pedigreeEntete(analyse) {
  const cadre = (contenu) => `
    <div style="display:flex; align-items:center; gap:10px; flex-wrap:wrap;
      margin-bottom:12px; padding:10px 12px; background:var(--bg-card);
      border:1px solid var(--border); border-radius:8px;">
      <span style="font-size:11px; color:var(--text-light); text-transform:uppercase;">
        ${t('consanguinite.titre')}</span>
      ${contenu}
    </div>`;

  if (!analyse || analyse.erreur) {
    const message = analyse?.erreur === 'boucle'
      ? t('consanguinite.erreur_boucle')
      : t('consanguinite.erreur');
    return cadre(`<span style="font-size:13px; color:#C0392B;">⚠️ ${message}</span>`);
  }

  return cadre(`
    ${consangBadge(analyse)}
    <strong>${t(`consanguinite.niveau.${analyse.niveau}`)}</strong>
    <span style="font-size:12px; color:var(--text-light);">${consangCompletude(analyse)}</span>
    ${analyse.completude.fiable ? '' : `
      <span style="font-size:12px; color:#B9770E;">⚠️ ${t('consanguinite.sous_estime')}</span>`}`);
}

// ===== LISTE DES ANCÊTRES COMMUNS (sous l'arbre) =====
function pedigreeAncetresCommuns(analyse, marqueurs, affiches) {
  if (!analyse || analyse.erreur) return '';

  const ancetres = analyse.ancetres_communs || [];
  const entete = `
    <div style="font-weight:700; margin-bottom:2px;">${t('pedigree.ancetres_communs.titre')}</div>
    <div style="font-size:12px; color:var(--text-light); margin-bottom:8px;">
      ${t('pedigree.ancetres_communs.aide')}</div>`;
  const cadre = (contenu) => `
    <div style="margin:4px 0 12px; padding:12px; background:var(--bg-card);
      border:1px solid var(--border); border-radius:8px;">${contenu}</div>`;

  if (ancetres.length === 0) {
    return cadre(`${entete}
      <div style="font-size:13px; color:var(--text-light);">
        ${t('consanguinite.aucun_ancetre_commun')}</div>`);
  }

  const cellule = 'padding:6px 8px; border-bottom:1px solid var(--border);';
  const lignes = ancetres.map(a => `
    <tr>
      <td style="${cellule} width:32px;">${consangPastille(marqueurs.get(a.id))}</td>
      <td style="${cellule}">
        <span style="cursor:pointer; color:var(--accent); font-weight:600;"
          onclick="document.getElementById('modal').style.width='560px'; openDetailPigeon('${a.id}');">
          ${escHtml(a.matricule || '?')}</span>
        ${affiches.has(a.id) ? '' : `
          <span style="font-size:11px; color:var(--text-light);">
            (${t('pedigree.ancetres_communs.hors_arbre')})</span>`}
      </td>
      <td style="${cellule}">
        ${t('pedigree.ancetres_communs.nb_chemins', { count: a.chemins.length })}
        <span style="color:var(--text-light);">· ${consangChemins(a.chemins, 8)}</span>
      </td>
      <td style="${cellule} text-align:right; font-weight:600; white-space:nowrap;">
        ${fmtPourcent(a.contribution)}</td>
    </tr>`).join('');

  const th = 'padding:6px 8px; text-align:left; font-size:11px; color:var(--text-light); '
    + 'text-transform:uppercase; border-bottom:2px solid var(--border);';

  return cadre(`${entete}
    <table style="width:100%; border-collapse:collapse; font-size:13px;">
      <thead>
        <tr>
          <th style="${th}"></th>
          <th style="${th}">${t('pedigree.ancetres_communs.col_ancetre')}</th>
          <th style="${th}">${t('pedigree.ancetres_communs.col_chemins')}</th>
          <th style="${th} text-align:right;">${t('pedigree.ancetres_communs.col_contribution')}</th>
        </tr>
      </thead>
      <tbody>${lignes}</tbody>
      <tfoot>
        <tr>
          <td colspan="3" style="padding:6px 8px; font-weight:700;">
            ${t('pedigree.ancetres_communs.total')}</td>
          <td style="padding:6px 8px; text-align:right; font-weight:700; white-space:nowrap;">
            ${fmtPourcent(analyse.coefficient)}</td>
        </tr>
      </tfoot>
    </table>
    <div style="font-size:11px; color:var(--text-light); margin-top:6px;">
      ${t('pedigree.ancetres_communs.notation')}</div>
    ${analyse.chemins_tronques ? `
      <div style="font-size:11px; color:var(--text-light); margin-top:2px;">
        ${t('consanguinite.chemins_tronques')}</div>` : ''}`);
}

// Identifiants des pigeons affichés dans l'arbre (4 niveaux).
function idsAffiches(pigeon, ids = new Set()) {
  if (!pigeon) return ids;
  ids.add(pigeon.id);
  idsAffiches(pigeon.pere, ids);
  idsAffiches(pigeon.mere, ids);
  return ids;
}

// ===== CARTE ANCETRE =====
// sexeAttendu (« male » / « femelle ») sert au libellé d'une case inconnue.
// ajout ({ racine, enfant }) rend une case inconnue cliquable pour ajouter
// le père ou la mère de `enfant`, puis revenir à l'arbre de `racine`.
function pedigreeCard(p, type, sexeAttendu, marqueurs = new Map(), ajout = null) {
  // Tailles selon la génération
  const sizes = {
    principal: { w: '180px', fontSize: '13px', padding: '14px', pastille: 20 },
    pere:      { w: '160px', fontSize: '12px', padding: '10px', pastille: 20 },
    mere:      { w: '160px', fontSize: '12px', padding: '10px', pastille: 20 },
    gp:        { w: '140px', fontSize: '11px', padding: '8px',  pastille: 18 },
    agp:       { w: '120px', fontSize: '10px', padding: '6px',  pastille: 16 },
  };

  const { w, fontSize, padding, pastille } = sizes[type] || sizes.gp;

  // Couleurs selon sexe
  const colors = {
    principal: { bg: '#EBF5FB', border: '#2980B9', title: '#1A5276' },
    male:      { bg: '#EBF5FB', border: '#2980B9', title: '#1A5276' },
    femelle:   { bg: '#FDEDEC', border: '#C0392B', title: '#922B21' },
  };

  if (!p) {
    // Case vide
    const libelle = sexeAttendu === 'femelle'
      ? t('pigeons.detail.unknown_female')
      : t('pigeons.detail.unknown_male');
    const cadre = `
        width:${w}; min-height:60px;
        border: 2px dashed var(--border);
        border-radius:8px;
        margin:2px;
        display:flex; flex-direction:column; align-items:center; justify-content:center; gap:2px;
        color:var(--text-light); font-size:11px;`;
    if (!ajout) return `<div style="${cadre}">${libelle}</div>`;

    const role = sexeAttendu === 'femelle' ? 'mere' : 'pere';
    return `
      <button type="button" class="pedigree-inconnu" style="${cadre}"
        title="${t(`pedigree.ancetre.ajouter_${role}`)}"
        onclick="ouvrirAjoutAncetre('${ajout.racine}', '${ajout.enfant}', '${role}')">
        <span>${libelle}</span>
        <span class="pedigree-inconnu-ajout">＋ ${t('pedigree.ancetre.ajouter')}</span>
      </button>`;
  }

  const sexe = p.sexe === 'femelle' ? 'femelle' : 'male';
  const color = type === 'principal' ? colors.principal : colors[sexe];
  const sexeIcon = sexe === 'femelle' ? '♀️' : '♂️';

  // Ancêtre commun : anneau et pastille de sa couleur, à chaque occurrence.
  const marqueur = marqueurs.get(p.id);
  const ombre = marqueur
    ? `0 0 0 3px ${marqueur.couleur}, 0 2px 6px rgba(0,0,0,0.08)`
    : '0 2px 6px rgba(0,0,0,0.08)';
  const ombreSurvol = marqueur
    ? `0 0 0 3px ${marqueur.couleur}, 0 4px 12px rgba(0,0,0,0.15)`
    : '0 4px 12px rgba(0,0,0,0.15)';

  return `
    <div style="
      width:${w};
      background:${color.bg};
      border:2px solid ${color.border};
      border-radius:8px;
      padding:${padding};
      margin:${marqueur ? '4px' : '2px'};
      font-size:${fontSize};
      cursor:pointer;
      transition: transform 0.15s, box-shadow 0.15s;
      box-shadow: ${ombre};"
      onmouseover="this.style.transform='scale(1.03)'; this.style.boxShadow='${ombreSurvol}';"
      onmouseout="this.style.transform='scale(1)'; this.style.boxShadow='${ombre}';"
      onclick="openDetailPigeon('${p.id}');
        document.getElementById('modal').style.width='560px';">

      ${type === 'principal' && p.photo ? `
        <img src="http://localhost:8001${p.photo}"
          style="width:50px; height:50px; border-radius:50%;
          object-fit:cover; display:block; margin:0 auto 8px;
          border:2px solid ${color.border};">` : ''}

      <div style="font-weight:700; color:${color.title};
        word-break:break-all; margin-bottom:4px;">
        ${sexeIcon} ${escHtml(p.matricule)}
      </div>

      ${p.annee_naissance || marqueur ? `
        <div style="color:var(--text-light); margin-bottom:2px;
          display:flex; align-items:center; justify-content:space-between; gap:4px;">
          <span>${p.annee_naissance ? `📅 ${p.annee_naissance}` : ''}</span>
          ${marqueur ? consangPastille(marqueur, pastille) : ''}
        </div>` : ''}

      ${p.couleur_plumage ? `
        <div style="color:var(--text-light);">
          🎨 ${escHtml(p.couleur_plumage)}
        </div>` : ''}

    </div>`;
}

// ===== CONNECTEUR =====
function connecteur() {
  return `
    <div style="width:24px; height:2px;
      background:var(--border); flex-shrink:0;">
    </div>`;
}

// ===== VÉRIFIER SI GÉNÉRATION EXISTE =====
// Vrai si la génération `gen` compte au moins un pigeon connu
// (2 : parents, 3 : grands-parents, 4 : arrière-grands-parents).
function hasGeneration(pigeon, gen) {
  let niveau = [pigeon];
  for (let g = 1; g < gen; g++) niveau = niveau.flatMap(p => [p?.pere, p?.mere]);
  return niveau.some(Boolean);
}

// ===== AJOUT D'UN ANCÊTRE DEPUIS UNE CASE INCONNUE (règle G14) =====
// Le pigeon de ce matricule est relié s'il est déjà dans l'app ; sinon il est
// créé au statut « ancêtre » (hors colombier). Le sexe est imposé par la case.
let _ajoutAncetre = null;

async function ouvrirAjoutAncetre(racineId, enfantId, role) {
  document.getElementById('modal').style.width = '560px';
  openModal(t('pedigree.titre'), `<div class="loading">${t('common.loading')}</div>`);

  let enfant, pigeons;
  try {
    [enfant, pigeons] = await Promise.all([
      apiFetch(`/pigeons/${enfantId}`),
      apiFetch('/pigeons/'),
    ]);
  } catch (err) {
    openPedigree(racineId);
    return;
  }
  const sexe = role === 'pere' ? 'male' : 'femelle';
  _ajoutAncetre = { racineId, enfant, role, sexe, pigeons, anneeSaisie: '' };
  const entree = `onkeydown="if (event.key === 'Enter') validerAjoutAncetre()"`;

  document.getElementById('modal-title').textContent =
    t(`pedigree.ancetre.titre_${role}`, { matricule: enfant.matricule });
  document.getElementById('modal-body').innerHTML = `
    <p style="font-size:13px; color:var(--text-light); margin:0 0 14px;">
      ${t('pedigree.ancetre.intro')}</p>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label" for="fa-matricule">${t('pigeons.form.matricule_label')}</label>
        <input type="text" class="form-control" id="fa-matricule" list="fa-existants"
          maxlength="50" autocomplete="off" oninput="majAjoutAncetre()" ${entree}>
        <datalist id="fa-existants">
          ${pigeons.filter(p => p.sexe === sexe && p.id !== enfant.id)
            .map(p => `<option value="${escHtml(p.matricule)}"></option>`).join('')}
        </datalist>
      </div>
      <div class="form-group">
        <label class="form-label" for="fa-annee">${t('pigeons.form.annee_label')}</label>
        <input type="number" class="form-control" id="fa-annee" min="1900" max="2100"
          placeholder="${enfant.annee_naissance
            ? t('pedigree.ancetre.annee_exemple', { annee: enfant.annee_naissance - 1 }) : ''}"
          oninput="_ajoutAncetre.anneeSaisie = this.value" ${entree}>
      </div>
    </div>
    <div style="font-size:13px; margin:-4px 0 8px;">
      ${t('pedigree.ancetre.sexe', { sexe: t(sexe === 'male' ? 'gender.male' : 'gender.female') })}</div>
    <div id="fa-info" style="font-size:13px; line-height:1.4; min-height:20px; margin-bottom:14px;"></div>
    <div class="form-actions">
      <button class="btn btn-secondary" onclick="openPedigree('${racineId}')">${t('common.cancel')}</button>
      <button class="btn btn-primary" id="fa-valider" onclick="validerAjoutAncetre()">
        ${t('pedigree.ancetre.ajouter')}</button>
    </div>`;
  document.getElementById('fa-matricule').focus();
}

// Pigeon déjà enregistré sous ce matricule, sans tenir compte de la casse
// (même règle que le serveur).
function ancetreExistant(matricule) {
  const trouves = _ajoutAncetre.pigeons
    .filter(p => p.matricule.toLowerCase() === matricule.toLowerCase());
  return trouves.find(p => p.matricule === matricule) || trouves[0] || null;
}

// Signale à la saisie un pigeon existant : il sera relié tel quel (son année
// s'affiche), ou refusé s'il n'a pas le sexe de la case.
function majAjoutAncetre() {
  const a = _ajoutAncetre;
  const matricule = document.getElementById('fa-matricule').value.trim();
  const existant = matricule ? ancetreExistant(matricule) : null;
  const annee = document.getElementById('fa-annee');
  const info = document.getElementById('fa-info');
  const bouton = document.getElementById('fa-valider');

  let message = '', bloque = false;
  if (existant?.id === a.enfant.id) {
    message = t('pedigree.ancetre.lui_meme');
    bloque = true;
  } else if (existant && existant.sexe !== a.sexe) {
    message = t(`pedigree.ancetre.mauvais_sexe_${a.role}`, { matricule: existant.matricule });
    bloque = true;
  } else if (existant) {
    message = t('pedigree.ancetre.existe', {
      matricule: existant.matricule,
      statut: existant.statut ? t(`status.${existant.statut}`) : '—',
    });
  }

  annee.disabled = !!existant;
  annee.value = existant ? existant.annee_naissance : a.anneeSaisie;
  info.style.color = bloque ? '#C0392B' : 'var(--text-light)';
  info.textContent = message;
  bouton.disabled = bloque;
  bouton.textContent = existant && !bloque ? t('pedigree.ancetre.relier') : t('pedigree.ancetre.ajouter');
}

async function validerAjoutAncetre() {
  const a = _ajoutAncetre;
  const bouton = document.getElementById('fa-valider');
  if (!a || !bouton || bouton.disabled) return;
  const info = document.getElementById('fa-info');
  const erreur = (message) => { info.style.color = '#C0392B'; info.textContent = message; };

  const matricule = document.getElementById('fa-matricule').value.trim();
  if (!matricule) return erreur(t('pedigree.ancetre.matricule_requis'));
  const corps = { role: a.role, matricule };
  if (!ancetreExistant(matricule)) {
    const annee = Number(document.getElementById('fa-annee').value);
    if (!Number.isInteger(annee) || annee < 1900 || annee > 2100) {
      return erreur(t('pedigree.ancetre.annee_requise'));
    }
    corps.annee_naissance = annee;
  }

  bouton.disabled = true;
  try {
    const r = await apiFetch(`/pigeons/${a.enfant.id}/parent`, {
      method: 'POST',
      body: JSON.stringify(corps),
    });
    showNotification(t(r.cree ? 'pedigree.ancetre.cree' : 'pedigree.ancetre.relie',
      { matricule: r.parent.matricule }));
    _ajoutAncetre = null;
    openPedigree(a.racineId);
  } catch (err) {
    if (err.status === 409) {
      // La case a été renseignée entre-temps : l'arbre affiché n'était plus à jour.
      showNotification(t('pedigree.ancetre.deja_connu'), 'info');
      _ajoutAncetre = null;
      openPedigree(a.racineId);
      return;
    }
    bouton.disabled = false;
    erreur(err.message);
  }
}
