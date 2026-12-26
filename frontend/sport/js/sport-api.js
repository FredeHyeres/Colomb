/* ============================================================
   SPORT-API.JS — Couche API centralisée
   Chargé en premier — toutes les fonctions globales ici
   ============================================================ */

// API_URL est défini dans ../js/config.js (chargé avant ce script)

/* ——— Fetch générique ——— */
async function apiFetch(endpoint, options = {}) {
  const response = await fetch(`${API_URL}${endpoint}`, {
    headers: { 'Content-Type': 'application/json', ...options.headers },
    ...options
  });
  if (!response.ok) {
    const error = await response.json().catch(() => ({}));
    const raw = error.detail;
    const msg = texteErreurApi(raw) || (Array.isArray(raw)
      ? raw.map(e => e.msg || JSON.stringify(e)).join(' | ')
      : (raw || t('sport.error.api_error', { status: response.status })));
    const err = new Error(msg);
    err.status = response.status;
    throw err;
  }
  if (response.status === 204) return null;
  return await response.json();
}

/* ——— Instantané pris sans aucune séance sur 30 jours ———
   Rien à évaluer : ni indice, ni fatigue, ni alerte. Vaut aussi pour les
   instantanés enregistrés avant cette correction, où la fatigue était notée
   « élevée » faute de données. */
function instantaneSansSeance(snap) {
  const f = snap && snap.features && typeof snap.features === 'object' ? snap.features : null;
  return !!f && f.sessions_30d === 0;
}

/* ——— Risque de fatigue d'un instantané ———
   'eleve', 'moyen', 'faible', ou null s'il est inconnu. Il découle des notes
   de récupération des 7 derniers jours : sans aucune note, il est inconnu
   (ni jauge, ni alerte), même dans un instantané enregistré avant cette
   correction qui le notait « élevé ». */
function risqueFatigue(features) {
  const f = features && typeof features === 'object' ? features : null;
  if (!f || f.recovery_avg_7d == null) return null;
  return ['eleve', 'moyen', 'faible'].includes(f.fatigue_risk) ? f.fatigue_risk : null;
}

/* ——— Conseil calculé sur moins de 3 séances : résultat indicatif ———
   Étiquette traduite (le titre et le message enregistrés sont en français) ;
   avecTexte ajoute la phrase qui demande au moins 3 séances. */
function badgeIndicatif(rec, avecTexte = false) {
  if (!rec || !rec.indicatif) return '';
  const badge = `<span class="badge badge-secondary" style="margin-right:6px;">${t('sport.ai.indicatif.badge')}</span>`;
  return avecTexte
    ? { badge, texte: `<div class="alert-text" style="margin-top:4px;font-style:italic;">${t('sport.ai.indicatif.text')}</div>` }
    : badge;
}

/* ——— Toast notifications ——— */
function showToast(message, type = 'success', duree = 3500) {
  const container = document.getElementById('toast-container');
  if (!container) return;

  const icons = { success: '✅', error: '❌', warning: '⚠️', info: 'ℹ️' };
  const toast = document.createElement('div');
  toast.className = `toast toast-${type === 'error' ? 'error' : type}`;
  toast.innerHTML = `<span>${icons[type] || ''}</span><span>${message}</span>`;
  container.appendChild(toast);

  // Suppression automatique après 3.5s (par défaut)
  setTimeout(() => {
    toast.classList.add('fade-out');
    setTimeout(() => toast.remove(), 350);
  }, duree);
}

/* ——— Loader dans un container ——— */
function showLoader(containerId) {
  const el = document.getElementById(containerId);
  if (el) el.innerHTML = '<div class="loader-spinner"></div>';
}

/* ——— Formatage date FR ——— */
function formatDate(dateStr) {
  if (!dateStr) return '—';
  const d = new Date(dateStr);
  if (isNaN(d)) return dateStr;
  return d.toLocaleDateString(getLocaleCode(), { day: '2-digit', month: '2-digit', year: 'numeric' });
}

function formatDateShort(dateStr) {
  if (!dateStr) return '—';
  const d = new Date(dateStr);
  if (isNaN(d)) return dateStr;
  return d.toLocaleDateString(getLocaleCode(), { day: '2-digit', month: 'short' });
}

function formatDatetime(dateStr) {
  if (!dateStr) return '—';
  const d = new Date(dateStr);
  if (isNaN(d)) return dateStr;
  return d.toLocaleDateString(getLocaleCode(), { day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
}

/* ——— Score → couleur CSS ——— */
function scoreColor(score) {
  if (score == null) return '#aaa';
  const s = parseFloat(score);
  if (s <= 3) return '#E74C3C';
  if (s <= 6) return '#E67E22';
  if (s <= 8) return '#52BE80';
  return '#27AE60';
}

function scoreClass(score) {
  if (score == null) return 'score-0';
  const s = Math.round(parseFloat(score));
  return `score-${Math.min(10, Math.max(0, s))}`;
}

/* ——— Rendu barre de score ——— */
function renderScoreBar(score) {
  if (score == null) return '<span style="color:#aaa;font-size:0.78rem;">—</span>';
  const pct = (parseFloat(score) / 10) * 100;
  const color = scoreColor(score);
  return `
    <div class="score-bar-wrap">
      <div class="score-bar-track">
        <div class="score-bar-fill ${scoreClass(score)}" style="width:${pct}%;background:${color};"></div>
      </div>
      <span class="score-bar-val">${parseFloat(score).toFixed(1)}</span>
    </div>`;
}

/* ——— Badge type séance ——— */
function sessionTypeBadge(type) {
  const map = {
    loft: { label: t('sport.session_type.loft'), cls: 'badge-loft' },
    toss: { label: t('sport.session_type.toss'), cls: 'badge-toss' },
    race: { label: t('sport.session_type.race'), cls: 'badge-race' }
  };
  const m = map[type] || { label: type || '—', cls: 'badge-secondary' };
  return `<span class="badge ${m.cls}">${m.label}</span>`;
}

/* ——— Jauge circulaire SVG ——— */
function renderProgressRing(value, max, label, color) {
  const r = 34;
  const circ = 2 * Math.PI * r;
  const pct = Math.min(1, Math.max(0, (value || 0) / (max || 100)));
  const offset = circ * (1 - pct);
  const displayVal = value != null ? parseFloat(value).toFixed(0) : '—';
  return `
    <div class="progress-ring-wrap">
      <div class="progress-ring">
        <svg width="80" height="80" viewBox="0 0 80 80">
          <circle class="ring-bg" cx="40" cy="40" r="${r}"/>
          <circle class="ring-fill" cx="40" cy="40" r="${r}"
            stroke="${color || '#2980B9'}"
            stroke-dasharray="${circ}"
            stroke-dashoffset="${offset}"/>
        </svg>
        <div class="ring-label">
          <span>${displayVal}</span>
          <span class="ring-sub">${max > 10 ? '%' : '/10'}</span>
        </div>
      </div>
      <span class="ring-label-text">${label}</span>
    </div>`;
}

/* ============================================================
   SPORT API
   ============================================================ */
const SportAPI = {
  getSessions: (skip = 0, limit = 50) =>
    apiFetch(`/sport/sessions?skip=${skip}&limit=${limit}`),

  getSession: (id) =>
    apiFetch(`/sport/sessions/${id}`),

  createSession: (data) =>
    apiFetch('/sport/sessions', { method: 'POST', body: JSON.stringify(data) }),

  updateSession: (id, data) =>
    apiFetch(`/sport/sessions/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  deleteSession: (id) =>
    apiFetch(`/sport/sessions/${id}`, { method: 'DELETE' }),

  addResult: (sessionId, data) =>
    apiFetch(`/sport/sessions/${sessionId}/results`, { method: 'POST', body: JSON.stringify(data) }),

  getPigeonHistory: (pigeonId) =>
    apiFetch(`/sport/pigeons/${pigeonId}/history`),

  getDashboard: () =>
    apiFetch('/sport/dashboard'),

  getIngredients: () =>
    apiFetch('/sport/nutrition/ingredients'),

  createIngredient: (data) =>
    apiFetch('/sport/nutrition/ingredients', { method: 'POST', body: JSON.stringify(data) }),

  getMixes: () =>
    apiFetch('/sport/nutrition/mixes'),

  createMix: (data) =>
    apiFetch('/sport/nutrition/mixes', { method: 'POST', body: JSON.stringify(data) }),

  getMix: (id) =>
    apiFetch(`/sport/nutrition/mixes/${id}`),

  updateMix: (id, data) =>
    apiFetch(`/sport/nutrition/mixes/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  deleteMix: (id) =>
    apiFetch(`/sport/nutrition/mixes/${id}`, { method: 'DELETE' }),

  getPlans: () =>
    apiFetch('/sport/nutrition/plans'),

  getPlan: (id) =>
    apiFetch(`/sport/nutrition/plans/${id}`),

  createPlan: (data) =>
    apiFetch('/sport/nutrition/plans', { method: 'POST', body: JSON.stringify(data) }),

  updatePlan: (id, data) =>
    apiFetch(`/sport/nutrition/plans/${id}`, { method: 'PUT', body: JSON.stringify(data) }),

  deletePlan: (id) =>
    apiFetch(`/sport/nutrition/plans/${id}`, { method: 'DELETE' }),

  getAffectations: (params = {}) => {
    const p = new URLSearchParams();
    if (params.pigeon_id) p.set('pigeon_id', params.pigeon_id);
    if (params.is_individual !== undefined) p.set('is_individual', params.is_individual);
    return apiFetch(`/sport/nutrition/affectations/?${p}`);
  },

  createAffectations: (data) =>
    apiFetch('/sport/nutrition/affectations/', { method: 'POST', body: JSON.stringify(data) }),

  getAffectationsCalendrier: (semaine) =>
    apiFetch(`/sport/nutrition/affectations/calendrier?semaine=${semaine}`),

  deleteAffectation: (id) =>
    apiFetch(`/sport/nutrition/affectations/${id}`, { method: 'DELETE' }),

  getSupplements: () =>
    apiFetch('/sport/supplements'),

  createSupplement: (data) =>
    apiFetch('/sport/supplements', { method: 'POST', body: JSON.stringify(data) }),
};

/* ============================================================
   AI API
   ============================================================ */
const AIAPI = {
  getRecommendations: (pigeonId) =>
    apiFetch(`/ai/recommendations/${pigeonId}`),

  generateRecommendations: (pigeonId) =>
    apiFetch(`/ai/recommendations/${pigeonId}/generate`, { method: 'POST' }),

  resolveRecommendation: (recId) =>
    apiFetch(`/ai/recommendations/${recId}/resolve`, { method: 'PUT' }),

  resolveRecommendationWithOutcome: (recId, body) =>
    apiFetch(`/recommendations/${recId}/resolve`, {
      method: 'PATCH',
      body: JSON.stringify(body)
    }),

  submitConcoursFeedback: (body) =>
    apiFetch('/feedback/concours', {
      method: 'POST',
      body: JSON.stringify(body)
    }),

  getSnapshots: (pigeonId) =>
    apiFetch(`/ai/snapshots/${pigeonId}`),

  buildSnapshot: (pigeonId) =>
    apiFetch(`/ai/snapshots/${pigeonId}/build`, { method: 'POST' }),

  getEvents: (pigeonId) =>
    apiFetch(`/ai/events/${pigeonId}`),

  getDashboard: (pigeonId) =>
    apiFetch(`/ai/dashboard/${pigeonId}`),
};

/* ============================================================
   ÉLEVAGE API (lecture seule)
   ============================================================ */
const ElevageAPI = {
  getPigeons: () =>
    apiFetch('/pigeons/'),

  getPigeonHealth: (pigeonId) =>
    apiFetch(`/sante/pigeon/${pigeonId}`),

  getPigeonPerfs: (pigeonId) =>
    apiFetch(`/performances/?pigeon_id=${pigeonId}`),
};

/* ——— Cache pigeons global ——— */
let _pigeonsCache = null;

async function getPigeonsCache() {
  if (!_pigeonsCache) {
    _pigeonsCache = await ElevageAPI.getPigeons().catch(() => []);
    _pigeonsCache = (_pigeonsCache || []).filter(p => !['decede', 'perdu', 'ancetre'].includes(p.statut));
  }
  return _pigeonsCache || [];
}

function invalidatePigeonsCache() {
  _pigeonsCache = null;
}

/* ——— Utilitaire : construire un <select> de pigeons ——— */
async function buildPigeonSelect(selectEl, emptyLabel = t('sport.choose_pigeon_placeholder')) {
  const pigeons = await getPigeonsCache();
  selectEl.innerHTML = `<option value="">${emptyLabel}</option>` +
    pigeons.map(p =>
      `<option value="${p.id}">${p.matricule}${p.nom ? ' — ' + p.nom : ''}</option>`
    ).join('');
  return pigeons;
}
