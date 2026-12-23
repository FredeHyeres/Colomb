// ===== À PROPOS DE COLOMB =====
// Entrée « À propos » du menu (index.html et sport/index.html) : version,
// licence (GNU AGPL v3 ou ultérieure), absence de garantie, lien vers le
// code source et composants inclus avec leur licence.
// « Vérifier les mises à jour » : un simple lien vers la page des versions,
// ouvert dans le navigateur. Colomb ne contacte jamais Internet de lui-même
// (aucune vérification automatique, aucun envoi).
// Affiche aussi la version sous le menu (#version-colomb), lue dans /health :
// le numéro n'est écrit qu'à un endroit, backend/VERSION.
// Utilise la fenêtre modale commune aux deux pages (#modal-overlay).
(function () {
  const COPYRIGHT = 'Copyright (C) 2025-2026 Fred Tourneur';
  const CODE_SOURCE = 'https://github.com/FredeHyeres/Colomb';
  const LICENCE = 'https://www.gnu.org/licenses/agpl-3.0.html';
  const MISES_A_JOUR = 'https://github.com/FredeHyeres/Colomb/releases';
  const element = (id) => document.getElementById(id);

  async function versionColomb() {
    try {
      const reponse = await fetch(`${API_ROOT}/health`, { cache: 'no-store' });
      if (reponse.ok) return (await reponse.json()).version || '';
    } catch (e) {
      /* Colomb injoignable : la fenêtre s'affiche sans la version */
    }
    return '';
  }

  function lien(adresse, texte) {
    // Couleur du texte, soulignée : lisible dans les deux thèmes.
    return `<a href="${adresse}" target="_blank" rel="noopener noreferrer"
      style="color:inherit; text-decoration:underline; font-weight:600;">${echapperHtml(texte)}</a>`;
  }

  function fermer() {
    element('modal-overlay').style.display = 'none';
  }

  async function ouvrir() {
    const version = await versionColomb();
    const logo = document.querySelector('.sidebar-logo img')?.src || '';
    element('modal-title').textContent = t('apropos.titre');
    element('modal-body').innerHTML = `
      <div id="apropos" style="font-size:14px; line-height:1.55; color:var(--text);">
        <div style="text-align:center; margin-bottom:16px;">
          ${logo ? `<img src="${logo}" alt="" style="width:64px; height:64px; margin-bottom:8px;" onerror="this.remove()">` : ''}
          <div style="font-family:'Playfair Display',serif; font-size:22px;">Colomb</div>
          ${version ? `<div style="opacity:0.7;">${echapperHtml(t('apropos.version', { version }))}</div>` : ''}
          <div style="margin-top:4px;">${echapperHtml(COPYRIGHT)}</div>
        </div>
        <p style="margin-bottom:10px;">${lien(MISES_A_JOUR, t('apropos.mises_a_jour'))}<br>
          <span style="font-size:13px; opacity:0.7;">${echapperHtml(t('apropos.mises_a_jour_note'))}</span></p>
        <p style="margin-bottom:10px;">${echapperHtml(t('apropos.libre'))}</p>
        <p style="margin-bottom:10px;">${echapperHtml(t('apropos.garantie'))}</p>
        <p style="margin-bottom:10px;">${lien(LICENCE, t('apropos.licence_lien'))}. ${echapperHtml(t('apropos.licence_fichier'))}</p>
        <p style="margin-bottom:10px;">${lien(CODE_SOURCE, t('apropos.code_lien'))}<br>
          <span style="opacity:0.7;">${echapperHtml(CODE_SOURCE.replace('https://', ''))}</span></p>
        <p style="margin-bottom:16px; font-size:13px; opacity:0.8;">${echapperHtml(t('apropos.composants'))}</p>
      </div>
      <div style="display:flex; justify-content:flex-end;">
        <button class="btn btn-secondary" id="apropos-fermer">${echapperHtml(t('common.close'))}</button>
      </div>`;
    element('modal-overlay').style.display = 'flex';
    element('apropos-fermer').addEventListener('click', fermer);
  }

  async function afficherVersion() {
    const zone = element('version-colomb');
    if (!zone) return;
    const version = await versionColomb();
    if (version) zone.textContent = `v${version}`;
  }

  function initialiser() {
    afficherVersion();
    const entree = element('nav-apropos');
    if (!entree) return;
    entree.addEventListener('click', (e) => {
      e.preventDefault();
      ouvrir();
    });
  }

  initialiser();
})();
