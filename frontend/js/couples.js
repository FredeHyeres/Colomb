// ===== COUPLES & REPRODUCTION =====

async function loadCouples() {
  const content = document.getElementById('content');
  const [couples, lignees] = await Promise.all([
    apiFetch('/couples/'),
    apiFetch('/lignees/'),
  ]);

  const actifs   = couples.filter(c => c.actif);
  const inactifs = couples.filter(c => !c.actif);

  if (couples.length === 0) {
    content.innerHTML = `
      ${boutonMatriceCouples()}
      <div class="empty-state">
        <div class="empty-state-icon">💑</div>
        <div class="empty-state-text">${t('couples.empty.title')}</div>
        <div class="empty-state-sub">${t('couples.empty.sub')}</div>
      </div>`;
    return;
  }

  content.innerHTML = `
    ${boutonMatriceCouples()}
    ${actifs.length > 0 ? `
      <div class="card" style="margin-bottom:20px;">
        <div class="card-title">${t('couples.active_section', { count: actifs.length })}</div>
        ${renderCouplesTable(actifs, false, lignees)}
      </div>` : ''}

    ${inactifs.length > 0 ? `
      <div class="card">
        <div style="display:flex; justify-content:space-between; align-items:center;
          margin-bottom:12px;">
          <div class="card-title" style="margin-bottom:0;">
            ${t('couples.history_section', { count: inactifs.length })}
          </div>
          <button class="btn btn-secondary" style="font-size:12px; padding:6px 12px;"
            onclick="toggleHistorique()">
            <span id="histo-label">${t('couples.toggle.show')}</span>
          </button>
        </div>
        <div id="historique-content" style="display:none;">
          ${renderCouplesTable(inactifs, true, lignees)}
        </div>
      </div>` : ''}`;
}

function toggleHistorique() {
  const el  = document.getElementById('historique-content');
  const lbl = document.getElementById('histo-label');
  const hidden = el.style.display === 'none';
  el.style.display  = hidden ? '' : 'none';
  lbl.textContent   = hidden ? t('couples.toggle.hide') : t('couples.toggle.show');
}

function renderCouplesTable(couples, grise = false, lignees = []) {
  const opacite = grise ? 'opacity:0.7;' : '';
  return `
    <div class="table-container">
      <table>
        <thead>
          <tr>
            <th>${t('couples.table.case')}</th>
            <th>${t('couples.table.male')}</th>
            <th>${t('couples.table.femelle')}</th>
            <th>${t('couples.table.consanguinite')}</th>
            <th>${t('couples.table.annee')}</th>
            <th>${t('couples.table.nichees')}</th>
            <th>${t('couples.table.actions')}</th>
          </tr>
        </thead>
        <tbody>
          ${couples.map(c => {
            const ligneeMale    = lignees.find(l => l.id === c.male?.lignee_id);
            const ligneeFemelle = lignees.find(l => l.id === c.femelle?.lignee_id);
            const styleMale    = ligneeStyle(ligneeMale);
            const styleFemelle = ligneeStyle(ligneeFemelle);
            return `
            <tr style="${opacite} ${styleMale.rowBg} ${styleMale.borderLeft}">
              <td>
                ${c.case_numero
                  ? `<span style="display:inline-block; padding:2px 10px;
                       border-radius:12px; background:#2980B9; color:#fff;
                       font-size:12px; font-weight:600;">${c.case_numero}</span>`
                  : '—'}
              </td>
              <td>
                <div><strong>${c.male ? c.male.matricule : '—'}</strong></div>
                ${ligneeMale
                  ? `<span style="${styleMale.badge}">${ligneeMale.nom}</span>`
                  : (c.male?.couleur_plumage
                      ? `<span style="font-size:12px; color:var(--text-light);">${c.male.couleur_plumage}</span>`
                      : '')}
              </td>
              <td>
                <div><strong>${c.femelle ? c.femelle.matricule : '—'}</strong></div>
                ${ligneeFemelle
                  ? `<span style="${styleFemelle.badge}">${ligneeFemelle.nom}</span>`
                  : (c.femelle?.couleur_plumage
                      ? `<span style="font-size:12px; color:var(--text-light);">${c.femelle.couleur_plumage}</span>`
                      : '')}
              </td>
              <td>${consangCelluleCouple(c.consanguinite)}</td>
              <td>${c.annee}</td>
              <td>
                <span style="display:inline-block; padding:2px 10px; border-radius:12px;
                  background:${c.nb_nichees > 0 ? '#27AE60' : '#95A5A6'};
                  color:#fff; font-size:12px; font-weight:600;">
                  🥚 ${c.nb_nichees}
                </span>
              </td>
              <td>
                <div style="display:flex; gap:6px; flex-wrap:wrap;">
                  <button class="btn btn-secondary"
                    onclick="openDetailCouple('${c.id}')"
                    style="padding:6px 10px; font-size:12px;">👁️</button>
                  ${c.actif ? `
                    <button class="btn btn-secondary"
                      onclick="dissolveCouple('${c.id}', '${(c.male?.matricule || '')}×${(c.femelle?.matricule || '')}')"
                      style="padding:6px 10px; font-size:12px;" title="${t('couples.msg.dissolve_btn')}">🔓</button>
                  ` : ''}
                  <button class="btn btn-danger"
                    onclick="deleteCouple('${c.id}', '${(c.male?.matricule || '')}×${(c.femelle?.matricule || '')}')"
                    style="padding:6px 10px; font-size:12px;">🗑️</button>
                </div>
              </td>
            </tr>`;
          }).join('')}
        </tbody>
      </table>
    </div>`;
}

// Cellule « Consanguinité des jeunes » : pastille colorée, ⚠️ si la
// généalogie contient une boucle, « — » s'il manque un pigeon.
function consangCelluleCouple(info) {
  if (!info) return '—';
  if (info.erreur) {
    return `<span title="${t('consanguinite.erreur_boucle')}" style="cursor:help;">⚠️</span>`;
  }
  return consangBadge(info, { compact: true });
}

// ── Détail couple ─────────────────────────────────────────────────────────────

async function openDetailCouple(id) {
  const [c, lignees] = await Promise.all([
    apiFetch(`/couples/${id}`),
    apiFetch('/lignees/'),
  ]);
  const ligneeMale    = lignees.find(l => l.id === c.male?.lignee_id);
  const ligneeFemelle = lignees.find(l => l.id === c.femelle?.lignee_id);
  const styleMale    = ligneeStyle(ligneeMale);
  const styleFemelle = ligneeStyle(ligneeFemelle);
  const analyse = c.male && c.femelle
    ? await fetchSimulationCouple(c.male_id, c.femelle_id)
    : null;

  const nicheeRows = c.nichees.length === 0
    ? `<tr><td colspan="6" style="text-align:center; color:var(--text-light);
         padding:16px;">${t('couples.detail.no_nichee')}</td></tr>`
    : c.nichees.map(n => {
        const anneeEclosion = n.date_eclosion
          ? new Date(n.date_eclosion).getFullYear()
          : new Date().getFullYear();
        return `
        <tr>
          <td style="padding:8px;">${fmtDate(n.date_ponte)}</td>
          <td style="padding:8px;">${fmtDate(n.date_eclosion)}</td>
          <td style="padding:8px; text-align:center;">${n.nombre_oeufs ?? '—'}</td>
          <td style="padding:8px; font-size:13px; max-width:160px; white-space:normal;">
            ${n.notes || '—'}
          </td>
          <td style="padding:8px; white-space:nowrap;">
            <button class="btn btn-secondary"
              onclick="openEditNichee('${n.id}', '${id}')"
              style="padding:4px 8px; font-size:11px;" title="${t('common.edit').replace(/^[^\s]+\s/, '')}">✏️</button>
            <button class="btn btn-secondary"
              onclick="openCreateJeuneFromNichee('${id}', ${anneeEclosion})"
              style="padding:4px 8px; font-size:11px; margin-left:4px;" title="${t('couples.jeune.modal_title').replace(/^[^\s]+\s/, '')}">🐣</button>
            <button class="btn btn-danger"
              onclick="deleteNichee('${n.id}', '${id}')"
              style="padding:4px 8px; font-size:11px; margin-left:4px;" title="${t('common.delete').replace(/^[^\s]+\s/, '')}">🗑️</button>
          </td>
        </tr>`;
      }).join('');

  const html = `
    <!-- Infos couple -->
    <div style="display:grid; grid-template-columns:1fr 1fr; gap:16px;
      margin-bottom:16px;">
      <div style="background:${ligneeMale ? ligneeMale.couleur_label + '1A' : 'var(--bg)'};
        border-radius:10px; padding:16px;
        border-left:4px solid ${ligneeMale?.couleur_label || '#2980B9'};">
        <div style="font-size:11px; color:var(--text-light); margin-bottom:6px;
          text-transform:uppercase; font-weight:600;">${t('couples.detail.male_label')}</div>
        <div style="font-size:18px; font-weight:700; font-family:'Playfair Display',serif;">
          ${c.male ? c.male.matricule : t('couples.detail.unknown_male')}
        </div>
        ${c.male?.couleur_plumage
          ? `<div style="font-size:13px; color:var(--text-light); margin-top:4px;">
               ${c.male.couleur_plumage}</div>` : ''}
        <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
          ${c.male ? badgeStatut(c.male.statut) : ''}
          ${ligneeMale ? `<span style="${styleMale.badge}">${ligneeMale.nom}</span>` : ''}
        </div>
      </div>
      <div style="background:${ligneeFemelle ? ligneeFemelle.couleur_label + '1A' : 'var(--bg)'};
        border-radius:10px; padding:16px;
        border-left:4px solid ${ligneeFemelle?.couleur_label || '#E91E8C'};">
        <div style="font-size:11px; color:var(--text-light); margin-bottom:6px;
          text-transform:uppercase; font-weight:600;">${t('couples.detail.femelle_label')}</div>
        <div style="font-size:18px; font-weight:700; font-family:'Playfair Display',serif;">
          ${c.femelle ? c.femelle.matricule : t('couples.detail.unknown_female')}
        </div>
        ${c.femelle?.couleur_plumage
          ? `<div style="font-size:13px; color:var(--text-light); margin-top:4px;">
               ${c.femelle.couleur_plumage}</div>` : ''}
        <div style="margin-top:8px; display:flex; gap:6px; flex-wrap:wrap; align-items:center;">
          ${c.femelle ? badgeStatut(c.femelle.statut) : ''}
          ${ligneeFemelle ? `<span style="${styleFemelle.badge}">${ligneeFemelle.nom}</span>` : ''}
        </div>
      </div>
    </div>

    <!-- Consanguinité des jeunes -->
    ${analyse ? `<div style="margin:-4px 0 16px;">
      ${consangBlocFiche(analyse, { titre: t('consanguinite.titre_jeunes') })}</div>` : ''}

    <!-- Métadonnées -->
    <div style="display:flex; gap:24px; align-items:center;
      background:var(--bg); border-radius:10px; padding:12px 16px;
      margin-bottom:16px; font-size:14px;">
      <span>${t('couples.detail.case_label')} : <strong>${c.case_numero || '—'}</strong></span>
      <span>${t('couples.detail.annee_label')} : <strong>${c.annee}</strong></span>
      <span>${t('couples.detail.statut_label')} : ${c.actif
        ? `<span style="background:#27AE60; color:#fff; padding:2px 10px; border-radius:12px; font-size:12px; font-weight:600;">${t('couples.detail.status_actif')}</span>`
        : `<span style="background:#95A5A6; color:#fff; padding:2px 10px; border-radius:12px; font-size:12px; font-weight:600;">${t('couples.detail.status_inactif')}</span>`}</span>
    </div>

    ${c.notes ? `
      <div style="background:var(--bg); border-radius:10px; padding:12px 16px;
        margin-bottom:16px; border-left:3px solid var(--accent); font-size:14px;">
        ${c.notes}
      </div>` : ''}

    <!-- Nichées -->
    <div style="display:flex; justify-content:space-between; align-items:center;
      margin-bottom:10px;">
      <div style="font-family:'Playfair Display',serif; font-weight:600; font-size:15px;">
        ${t('couples.detail.nichees_title', { count: c.nichees.length })}
      </div>
      ${c.actif ? `
        <button class="btn btn-primary" style="font-size:12px; padding:6px 14px;"
          onclick="openAddNichee('${id}')">${t('couples.detail.add_nichee_btn')}</button>
      ` : ''}
    </div>

    <div style="overflow-x:auto; margin-bottom:20px;">
      <table style="width:100%; font-size:13px; border-collapse:collapse;">
        <thead>
          <tr style="border-bottom:2px solid var(--border);">
            <th style="padding:6px 8px; text-align:left; font-size:11px;
              color:var(--text-light); text-transform:uppercase;">${t('couples.detail.nichee_table.ponte')}</th>
            <th style="padding:6px 8px; text-align:left; font-size:11px;
              color:var(--text-light); text-transform:uppercase;">${t('couples.detail.nichee_table.eclosion')}</th>
            <th style="padding:6px 8px; text-align:center; font-size:11px;
              color:var(--text-light); text-transform:uppercase;">${t('couples.detail.nichee_table.oeufs')}</th>
            <th style="padding:6px 8px; text-align:left; font-size:11px;
              color:var(--text-light); text-transform:uppercase;">${t('couples.detail.nichee_table.notes')}</th>
            <th style="padding:6px 8px;"></th>
          </tr>
        </thead>
        <tbody>${nicheeRows}</tbody>
      </table>
    </div>

    <div class="form-actions">
      <button class="btn btn-secondary" onclick="closeModal()">${t('couples.detail.btn.close')}</button>
      ${c.actif ? `
        <button class="btn btn-secondary"
          onclick="dissolveCouple('${id}', '${(c.male?.matricule || '')}×${(c.femelle?.matricule || '')}')">
          ${t('couples.detail.btn.dissolve')}
        </button>` : ''}
      <button class="btn btn-danger"
        onclick="deleteCouple('${id}', '${(c.male?.matricule || '')}×${(c.femelle?.matricule || '')}')">
        ${t('couples.detail.btn.delete')}
      </button>
    </div>`;

  openModal(`💑 ${c.male?.matricule || '?'} × ${c.femelle?.matricule || '?'}`, html);
  document.getElementById('modal').style.width = '800px';
}

// ── Modifier une nichée ───────────────────────────────────────────────────────

async function openEditNichee(nicheeId, coupleId) {
  const n = await apiFetch(`/nichees/${nicheeId}`);

  openModal(t('couples.nichee_edit.modal_title'), `
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.nichee_edit.ponte_label')}</label>
        <input type="date" class="form-control" id="en-ponte"
          value="${n.date_ponte || ''}">
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.nichee_edit.eclosion_label')}</label>
        <input type="date" class="form-control" id="en-eclosion"
          value="${n.date_eclosion || ''}">
      </div>
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.nichee_edit.oeufs_label')}</label>
      <input type="number" class="form-control" id="en-oeufs"
        value="${n.nombre_oeufs ?? 2}" min="1" max="3">
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.nichee_edit.notes_label')}</label>
      <textarea class="form-control" id="en-notes" rows="2"
        placeholder="${t('couples.nichee_edit.notes_placeholder')}">${n.notes || ''}</textarea>
    </div>
    <div class="form-actions">
      <button class="btn btn-secondary"
        onclick="openDetailCouple('${coupleId}')">${t('common.cancel')}</button>
      <button class="btn btn-primary"
        onclick="saveEditNichee('${nicheeId}', '${coupleId}')">${t('couples.nichee_edit.submit')}</button>
    </div>`);
  document.getElementById('modal').style.width = '500px';
}

async function saveEditNichee(nicheeId, coupleId) {
  const data = {
    date_ponte:    document.getElementById('en-ponte').value    || null,
    date_eclosion: document.getElementById('en-eclosion').value || null,
    nombre_oeufs:  parseInt(document.getElementById('en-oeufs').value) || 2,
    notes:         document.getElementById('en-notes').value.trim() || null,
  };

  try {
    await apiFetch(`/nichees/${nicheeId}`, {
      method: 'PUT',
      body: JSON.stringify(data),
    });
    showNotification(t('couples.nichee_edit.msg_saved'));
    openDetailCouple(coupleId);
  } catch (err) {
    console.error(err);
  }
}

// ── Créer un jeune depuis une nichée ─────────────────────────────────────────

async function openCreateJeuneFromNichee(coupleId, annee) {
  const [couple, lignees] = await Promise.all([
    apiFetch(`/couples/${coupleId}`),
    apiFetch('/lignees/'),
  ]);

  const maleMatricule    = couple.male?.matricule    || '—';
  const femelleMatricule = couple.femelle?.matricule || '—';
  const maleId           = couple.male_id;
  const femelleId        = couple.femelle_id;

  openModal(t('couples.jeune.modal_title'), `
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.matricule_label')}</label>
        <input type="text" class="form-control" id="cj-matricule"
          placeholder="${t('couples.jeune.matricule_placeholder', { annee })}" autofocus>
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.annee_label')}</label>
        <input type="number" class="form-control" id="cj-annee"
          value="${annee}" min="2000" max="2099">
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.sexe_label')}</label>
        <select class="form-control" id="cj-sexe">
          <option value="">${t('couples.jeune.choose_sexe')}</option>
          <option value="male">${t('gender.male')}</option>
          <option value="femelle">${t('gender.female')}</option>
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.statut_label')}</label>
        <select class="form-control" id="cj-statut">
          <option value="actif" selected>${t('status.actif')}</option>
          <option value="concours">${t('status.concours')}</option>
          <option value="reproducteur">${t('status.reproducteur')}</option>
        </select>
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.pere_label')}</label>
        <input type="text" class="form-control" value="${maleMatricule}" readonly
          style="background:var(--bg); color:var(--text-light); cursor:not-allowed;">
        <input type="hidden" id="cj-pere-id" value="${maleId}">
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.mere_label')}</label>
        <input type="text" class="form-control" value="${femelleMatricule}" readonly
          style="background:var(--bg); color:var(--text-light); cursor:not-allowed;">
        <input type="hidden" id="cj-mere-id" value="${femelleId}">
      </div>
    </div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.lignee_label')}</label>
        <select class="form-control" id="cj-lignee">
          <option value="">${t('couples.jeune.no_lignee')}</option>
          ${lignees.map(l => `<option value="${l.id}">${l.nom}</option>`).join('')}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.jeune.case_label')}</label>
        <input type="text" class="form-control" id="cj-case" placeholder="${t('couples.jeune.case_placeholder')}">
      </div>
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.jeune.couleur_label')}</label>
      <input type="text" class="form-control" id="cj-couleur"
        placeholder="${t('couples.jeune.couleur_placeholder')}">
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.jeune.notes_label')}</label>
      <textarea class="form-control" id="cj-notes" rows="2"
        placeholder="${t('couples.jeune.notes_placeholder')}"></textarea>
    </div>
    <div class="form-actions">
      <button class="btn btn-secondary"
        onclick="openDetailCouple('${coupleId}')">${t('common.cancel')}</button>
      <button class="btn btn-primary"
        onclick="saveJeuneFromNichee('${coupleId}')">${t('couples.jeune.submit')}</button>
    </div>`);
  document.getElementById('modal').style.width = '660px';

  // Focus auto sur le matricule
  setTimeout(() => document.getElementById('cj-matricule')?.focus(), 100);
}

async function saveJeuneFromNichee(coupleId) {
  const matricule = document.getElementById('cj-matricule').value.trim();
  const sexe      = document.getElementById('cj-sexe').value;
  const annee     = parseInt(document.getElementById('cj-annee').value);

  if (!matricule) { showNotification(t('couples.jeune.msg.matricule_required'), 'danger'); return; }
  if (!sexe)      { showNotification(t('couples.jeune.msg.sexe_required'), 'danger'); return; }
  if (!annee)     { showNotification(t('couples.jeune.msg.annee_required'), 'danger'); return; }

  const data = {
    matricule,
    annee_naissance: annee,
    sexe,
    statut:        document.getElementById('cj-statut').value || 'actif',
    pere_id:       document.getElementById('cj-pere-id').value   || null,
    mere_id:       document.getElementById('cj-mere-id').value   || null,
    lignee_id:     document.getElementById('cj-lignee').value    || null,
    colombier_case: document.getElementById('cj-case').value.trim()    || null,
    couleur_plumage: document.getElementById('cj-couleur').value.trim() || null,
    notes:         document.getElementById('cj-notes').value.trim()    || null,
  };

  try {
    await apiFetch('/pigeons/', { method: 'POST', body: JSON.stringify(data) });
    showNotification(t('couples.jeune.msg.created'));
    openDetailCouple(coupleId);
  } catch (err) {
    console.error(err);
  }
}

// ── Matrice d'accouplement ────────────────────────────────────────────────────
// Consanguinité des jeunes pour chaque paire mâle × femelle (GET /couples/matrice).
// Un clic sur une case ouvre le formulaire prérempli, ou le détail du couple
// si la paire forme déjà un couple actif.

function boutonMatriceCouples() {
  return `
    <div style="display:flex; justify-content:flex-end; margin-bottom:16px;">
      <button class="btn btn-secondary" onclick="openMatriceAccouplement()">
        ${t('couples.matrice.bouton')}</button>
    </div>`;
}

// Recharge la vue affichée de l'écran Couples : la matrice si elle est
// ouverte (couple formé ou modifié depuis une case), sinon la liste.
function rechargerVueCouples() {
  if (document.getElementById('matrice-zone')) chargerMatrice();
  else loadCouples();
}

function openMatriceAccouplement() {
  document.getElementById('content').innerHTML = `
    <div class="card">
      <div style="display:flex; justify-content:space-between; align-items:center;
        gap:12px; flex-wrap:wrap; margin-bottom:8px;">
        <div class="card-title" style="margin-bottom:0;">${t('couples.matrice.titre')}</div>
        <button class="btn btn-secondary" style="font-size:12px; padding:6px 12px;"
          onclick="loadCouples()">${t('couples.matrice.retour')}</button>
      </div>
      <div style="font-size:13px; color:var(--text-light); margin-bottom:12px;">
        ${t('couples.matrice.intro')}</div>
      <div style="display:flex; justify-content:space-between; align-items:center;
        gap:12px; flex-wrap:wrap; margin-bottom:12px;">
        <label style="display:flex; align-items:center; gap:6px; font-size:13px; cursor:pointer;">
          <input type="checkbox" id="matrice-reproducteurs" onchange="chargerMatrice()">
          ${t('couples.matrice.reproducteurs')}
        </label>
        ${legendeMatrice()}
      </div>
      <div id="matrice-zone"></div>
    </div>`;
  chargerMatrice();
}

function legendeMatrice() {
  const carre = (style) => `<span style="width:12px; height:12px; border-radius:3px;
    flex-shrink:0; ${style}"></span>`;
  const niveaux = Object.keys(CONSANG_COULEURS).map(niveau => `
    <span style="display:inline-flex; align-items:center; gap:4px;">
      ${carre(`background:${consangCouleur(niveau).bg};`)}
      ${t(`consanguinite.niveau.${niveau}`)}</span>`).join('');
  return `
    <div style="display:flex; gap:12px; flex-wrap:wrap; align-items:center;
      font-size:12px; color:var(--text-light);">
      ${niveaux}
      <span><strong>?</strong> ${t('couples.matrice.legende_sous_estime')}</span>
      <span style="display:inline-flex; align-items:center; gap:4px;">
        ${carre('background:#BDC3C7; box-shadow:inset 0 0 0 2px rgba(0,0,0,0.55);')}
        ${t('couples.matrice.legende_couple')}</span>
    </div>`;
}

// Numéro du dernier chargement : une réponse plus ancienne est ignorée.
let _matriceChargement = 0;

async function chargerMatrice() {
  const zone = document.getElementById('matrice-zone');
  if (!zone) return;
  const reproducteurs = document.getElementById('matrice-reproducteurs')?.checked || false;
  const chargement = ++_matriceChargement;
  // Garde la position de défilement après un rechargement (couple créé).
  const ancien = zone.querySelector('.matrice-container');
  const defilement = ancien ? [ancien.scrollLeft, ancien.scrollTop] : null;
  if (!ancien) {
    zone.innerHTML = `<div style="font-size:13px; color:var(--text-light);">
      ${t('consanguinite.calcul_en_cours')}</div>`;
  }

  let matrice = null;
  try {
    matrice = await apiFetch(`/couples/matrice?reproducteurs=${reproducteurs}`);
  } catch (err) {
    console.error(err);
  }
  const zoneActuelle = document.getElementById('matrice-zone');
  if (!zoneActuelle || chargement !== _matriceChargement) return;
  zoneActuelle.innerHTML = matrice
    ? renderMatrice(matrice, reproducteurs)
    : `<div style="font-size:13px; color:#C0392B;">⚠️ ${t('couples.matrice.erreur')}</div>`;
  const nouveau = zoneActuelle.querySelector('.matrice-container');
  if (nouveau && defilement) [nouveau.scrollLeft, nouveau.scrollTop] = defilement;
}

function renderMatrice({ males, femelles, cellules }, reproducteurs) {
  if (males.length === 0 || femelles.length === 0) {
    return `<div class="empty-state" style="padding:24px;">
      <div class="empty-state-sub">${t(reproducteurs
        ? 'couples.matrice.vide_reproducteurs'
        : 'couples.matrice.vide')}</div></div>`;
  }
  const infobulle = (p) => escHtml([
    p.matricule,
    p.statut ? t(`status.${p.statut}`) : null,
    p.couleur_plumage,
  ].filter(Boolean).join(' · '));

  return `
    <div style="font-size:12px; color:var(--text-light); margin-bottom:6px;">
      ${t('couples.matrice.compte', { males: males.length, femelles: femelles.length })}</div>
    <div class="matrice-container">
      <table class="matrice-accouplement">
        <thead>
          <tr>
            <th class="matrice-coin" title="${t('couples.matrice.coin_aide')}">♂ \\ ♀</th>
            ${femelles.map(f => `
              <th title="${infobulle(f)}"><span class="matrice-femelle">${escHtml(f.matricule)}</span></th>`
            ).join('')}
          </tr>
        </thead>
        <tbody>
          ${males.map((m, i) => `
            <tr>
              <th class="matrice-ligne" title="${infobulle(m)}">${escHtml(m.matricule)}</th>
              ${femelles.map((f, j) => `<td>${caseMatrice(m, f, cellules[i][j])}</td>`).join('')}
            </tr>`).join('')}
        </tbody>
      </table>
    </div>`;
}

function caseMatrice(male, femelle, cellule) {
  const paire = `${male.matricule} × ${femelle.matricule}`;
  const donnees = `data-male="${male.id}" data-femelle="${femelle.id}"`
    + (cellule.couple_id ? ` data-couple="${cellule.couple_id}"` : '');
  const action = t(cellule.couple_id ? 'couples.matrice.case_couple' : 'couples.matrice.case_former');
  const classeCouple = cellule.couple_id ? ' matrice-couple' : '';

  if (cellule.erreur) {
    const titre = [paire, t('consanguinite.erreur_boucle'), action].join('\n');
    return `<button class="matrice-case matrice-boucle${classeCouple}" ${donnees}
      title="${escHtml(titre)}" onclick="clicCaseMatrice(this)">⚠️</button>`;
  }
  const couleur = consangCouleur(cellule.niveau);
  const titre = [
    t('couples.matrice.case_titre', {
      paire,
      coefficient: fmtPourcent(cellule.coefficient),
      niveau: t(`consanguinite.niveau.${cellule.niveau}`),
    }),
    cellule.fiable ? null : t('consanguinite.sous_estime'),
    action,
  ].filter(Boolean).join('\n');
  return `<button class="matrice-case${classeCouple}" ${donnees}
    style="background:${couleur.bg}; color:${couleur.fg};"
    title="${escHtml(titre)}" onclick="clicCaseMatrice(this)">${fmtPourcent(cellule.coefficient)}${
      cellule.fiable ? '' : '<sup>?</sup>'}</button>`;
}

function clicCaseMatrice(bouton) {
  const { male, femelle, couple } = bouton.dataset;
  if (couple) openDetailCouple(couple);
  else openAddCouple({ male_id: male, femelle_id: femelle });
}


// ── Formulaire ajout couple ───────────────────────────────────────────────────

// Simulation en cours ou affichée dans le formulaire : { male_id, femelle_id, promesse }.
let _simulationCouple = null;
// Matricules des pigeons proposés dans le formulaire (id → matricule).
let _matriculesFormulaire = new Map();
// Couple en attente de confirmation (consanguinité très élevée).
let _coupleEnAttente = null;

// `valeurs` préremplit le formulaire (retour depuis la confirmation, puis
// clic dans la matrice d'accouplement) : male_id, femelle_id, annee,
// case_numero, notes.
async function openAddCouple(valeurs = {}) {
  const pigeons = (await apiFetch('/pigeons/')).filter(p => !estAncetre(p));
  const males    = pigeons.filter(p => p.sexe === 'male');
  const femelles = pigeons.filter(p => p.sexe === 'femelle');
  const annee    = valeurs.annee || new Date().getFullYear();
  _matriculesFormulaire = new Map(pigeons.map(p => [p.id, p.matricule]));
  _simulationCouple = null;

  const option = (p, choisi) => `<option value="${p.id}" ${p.id === choisi ? 'selected' : ''}>
    ${escHtml(p.matricule)}${p.couleur_plumage ? ' — ' + escHtml(p.couleur_plumage) : ''}</option>`;

  openModal(t('couples.add.modal_title'), `
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.add.male_label')}</label>
        <select class="form-control" id="fc-male" onchange="simulerCoupleFormulaire()">
          <option value="">${t('couples.add.choose_male')}</option>
          ${males.map(p => option(p, valeurs.male_id)).join('')}
        </select>
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.add.femelle_label')}</label>
        <select class="form-control" id="fc-femelle" onchange="simulerCoupleFormulaire()">
          <option value="">${t('couples.add.choose_femelle')}</option>
          ${femelles.map(p => option(p, valeurs.femelle_id)).join('')}
        </select>
      </div>
    </div>
    <div id="fc-consang" style="margin:-4px 0 16px;"></div>
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.add.case_label')}</label>
        <input type="text" class="form-control" id="fc-case" placeholder="${t('couples.add.case_placeholder')}"
          value="${escHtml(valeurs.case_numero || '')}">
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.add.annee_label')}</label>
        <input type="number" class="form-control" id="fc-annee"
          value="${annee}" min="2000" max="2099">
      </div>
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.add.notes_label')}</label>
      <textarea class="form-control" id="fc-notes" rows="2"
        placeholder="${t('couples.add.notes_placeholder')}">${escHtml(valeurs.notes || '')}</textarea>
    </div>
    <div class="form-actions">
      <button class="btn btn-secondary" onclick="closeModal()">${t('common.cancel')}</button>
      <button class="btn btn-primary" onclick="saveCouple()">${t('couples.add.submit')}</button>
    </div>`);
  document.getElementById('modal').style.width = '600px';
  simulerCoupleFormulaire();
}

// Lance (ou réutilise) la simulation du couple choisi.
function simulationCouple(male_id, femelle_id) {
  const s = _simulationCouple;
  if (s && s.male_id === male_id && s.femelle_id === femelle_id) return s.promesse;
  const promesse = fetchSimulationCouple(male_id, femelle_id);
  _simulationCouple = { male_id, femelle_id, promesse };
  return promesse;
}

// Bandeau de consanguinité des jeunes, dès que le mâle et la femelle sont choisis.
async function simulerCoupleFormulaire() {
  const zone = document.getElementById('fc-consang');
  if (!zone) return;
  const male_id    = document.getElementById('fc-male').value;
  const femelle_id = document.getElementById('fc-femelle').value;
  if (!male_id || !femelle_id) { zone.innerHTML = ''; return; }

  zone.innerHTML = `<div style="font-size:12px; color:var(--text-light);">
    ${t('consanguinite.calcul_en_cours')}</div>`;
  const analyse = await simulationCouple(male_id, femelle_id);
  // Ignore une réponse arrivée après un autre choix (ou la fermeture du formulaire).
  const zoneActuelle = document.getElementById('fc-consang');
  if (!zoneActuelle
      || document.getElementById('fc-male').value !== male_id
      || document.getElementById('fc-femelle').value !== femelle_id) return;
  zoneActuelle.innerHTML = consangBlocFiche(analyse, {
    titre: t('consanguinite.titre_jeunes'), liens: false, bandeau: true,
  });
}

async function saveCouple() {
  const male_id    = document.getElementById('fc-male').value;
  const femelle_id = document.getElementById('fc-femelle').value;
  const annee      = parseInt(document.getElementById('fc-annee').value);

  if (!male_id)    { showNotification(t('couples.add.msg.choose_male'), 'danger'); return; }
  if (!femelle_id) { showNotification(t('couples.add.msg.choose_femelle'), 'danger'); return; }
  if (!annee)      { showNotification(t('couples.add.msg.annee_required'), 'danger'); return; }

  const data = {
    male_id, femelle_id, annee,
    case_numero: document.getElementById('fc-case').value.trim() || null,
    notes:       document.getElementById('fc-notes').value.trim() || null,
  };

  // Au niveau rouge, l'éleveur confirme en connaissance de cause (jamais bloquant).
  const analyse = await simulationCouple(male_id, femelle_id);
  if (analyse?.niveau === 'tres_elevee') {
    confirmerCoupleConsanguin(data, analyse);
    return;
  }
  await creerCouple(data);
}

function confirmerCoupleConsanguin(data, analyse) {
  _coupleEnAttente = data;
  const matricule = (id) => escHtml(_matriculesFormulaire.get(id) || '?');
  openModal(t('couples.confirm_consang.titre'), `
    <div style="font-size:15px; line-height:1.5;">
      ${t('couples.confirm_consang.message', {
        male: matricule(data.male_id),
        femelle: matricule(data.femelle_id),
        coefficient: fmtPourcent(analyse.coefficient),
        niveau: t(`consanguinite.niveau.${analyse.niveau}`),
      })}
    </div>
    ${consangBlocFiche(analyse, {
      titre: t('consanguinite.titre_jeunes'), liens: false, bandeau: true, maxAncetres: 5,
    })}
    <div style="margin:16px 0 4px; font-weight:600;">${t('couples.confirm_consang.question')}</div>
    <div class="form-actions">
      <button class="btn btn-secondary" onclick="openAddCouple(_coupleEnAttente)">
        ${t('couples.confirm_consang.retour')}</button>
      <button class="btn btn-danger" onclick="this.disabled = true; creerCouple(_coupleEnAttente)">
        ${t('couples.confirm_consang.creer')}</button>
    </div>`);
}

async function creerCouple(data) {
  try {
    await apiFetch('/couples/', { method: 'POST', body: JSON.stringify(data) });

    // Mettre les deux pigeons en statut reproducteur
    await Promise.all([
      apiFetch(`/pigeons/${data.male_id}`,    { method: 'PUT', body: JSON.stringify({ statut: 'reproducteur' }) }),
      apiFetch(`/pigeons/${data.femelle_id}`, { method: 'PUT', body: JSON.stringify({ statut: 'reproducteur' }) }),
    ]);

    _coupleEnAttente = null;
    showNotification(t('couples.add.msg.created'));
    closeModal();
    rechargerVueCouples();
  } catch (err) {
    console.error(err);
  }
}

// ── Formulaire ajout nichée ───────────────────────────────────────────────────

async function openAddNichee(coupleId) {
  const today = new Date().toISOString().split('T')[0];
  openModal(t('couples.add_nichee.modal_title'), `
    <div class="form-row">
      <div class="form-group">
        <label class="form-label">${t('couples.add_nichee.ponte_label')}</label>
        <input type="date" class="form-control" id="fn-ponte" value="${today}">
      </div>
      <div class="form-group">
        <label class="form-label">${t('couples.add_nichee.eclosion_label')}</label>
        <input type="date" class="form-control" id="fn-eclosion">
      </div>
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.add_nichee.oeufs_label')}</label>
      <input type="number" class="form-control" id="fn-oeufs"
        value="2" min="1" max="3">
    </div>
    <div class="form-group">
      <label class="form-label">${t('couples.add_nichee.notes_label')}</label>
      <textarea class="form-control" id="fn-notes" rows="2"
        placeholder="${t('couples.add_nichee.notes_placeholder')}"></textarea>
    </div>
    <div class="form-actions">
      <button class="btn btn-secondary"
        onclick="openDetailCouple('${coupleId}')">${t('common.cancel')}</button>
      <button class="btn btn-primary"
        onclick="saveNichee('${coupleId}')">${t('couples.add_nichee.submit')}</button>
    </div>`);
  document.getElementById('modal').style.width = '500px';
}

async function saveNichee(coupleId) {
  const data = {
    date_ponte:    document.getElementById('fn-ponte').value    || null,
    date_eclosion: document.getElementById('fn-eclosion').value || null,
    nombre_oeufs:  parseInt(document.getElementById('fn-oeufs').value) || 2,
    notes:         document.getElementById('fn-notes').value.trim() || null,
  };

  try {
    await apiFetch(`/couples/${coupleId}/nichees`, {
      method: 'POST',
      body: JSON.stringify(data),
    });
    showNotification(t('couples.add_nichee.msg_saved'));
    openDetailCouple(coupleId);
  } catch (err) {
    console.error(err);
  }
}

// ── Actions CRUD ──────────────────────────────────────────────────────────────

function dissolveCouple(id, label) {
  confirmAction(t('couples.msg.dissolve_title'), `${t('couples.msg.dissolve_confirm', { label })}
    <span style="font-size:13px;color:var(--text-light);">${t('couples.msg.dissolve_note')}</span>`,
    t('couples.msg.dissolve_btn'), 'btn-danger', async () => {
    try {
      await apiFetch(`/couples/${id}/dissoudre`, { method: 'PATCH' });
      showNotification(t('couples.msg.dissolved'));
      closeModal();
      rechargerVueCouples();
    } catch (err) {
      console.error(err);
    }
  });
}

function deleteCouple(id, label) {
  confirmDelete(t('couples.msg.delete_confirm', { label }), async () => {
    try {
      await apiFetch(`/couples/${id}`, { method: 'DELETE' });
      showNotification(t('couples.msg.deleted'));
      closeModal();
      rechargerVueCouples();
    } catch (err) {
      if (err.status === 409) afficherSuppressionImpossible(err.message);
      console.error(err);
    }
  });
}

function deleteNichee(nicheeId, coupleId) {
  confirmDelete(t('couples.msg.nichee_delete_confirm'), async () => {
    try {
      await apiFetch(`/nichees/${nicheeId}`, { method: 'DELETE' });
      showNotification(t('couples.msg.nichee_deleted'));
      openDetailCouple(coupleId);
    } catch (err) {
      console.error(err);
    }
  });
}

