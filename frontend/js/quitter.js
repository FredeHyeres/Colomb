// ===== QUITTER COLOMB (mode bureau seulement) =====
// Entrée « Quitter Colomb » du menu (index.html et sport/index.html). Cachée
// sous Docker ; affichée quand /health indique le mode bureau. Après
// confirmation : POST /api/bureau/quitter (refusé s'il vient d'une autre page,
// voir backend/protection_locale.py), Colomb s'arrête proprement et sa
// fenêtre se ferme, puis la page indique que l'onglet peut être fermé.
// Utilise la fenêtre modale commune aux deux pages (#modal-overlay).
(function () {
  const element = (id) => document.getElementById(id);

  async function modeBureau() {
    try {
      const reponse = await fetch(`${API_ROOT}/health`, { cache: 'no-store' });
      return reponse.ok && (await reponse.json()).mode === 'bureau';
    } catch (e) {
      return false;
    }
  }

  function ouvrirFenetre(titre, html) {
    element('modal-title').textContent = titre;
    element('modal-body').innerHTML = html;
    element('modal-overlay').style.display = 'flex';
  }

  function fermerFenetre() {
    element('modal-overlay').style.display = 'none';
  }

  function demanderConfirmation() {
    ouvrirFenetre(t('quitter.titre'), `
      <div style="text-align:center; padding:8px 0 20px;">
        <div style="font-size:48px; margin-bottom:16px;" aria-hidden="true">🚪</div>
        <div style="font-size:15px; color:var(--text); line-height:1.5;">${echapperHtml(t('quitter.message'))}</div>
        <div id="quitter-erreur" style="display:none; margin-top:16px; color:#c0392b; font-size:14px;"></div>
      </div>
      <div style="display:flex; justify-content:flex-end; gap:12px;">
        <button class="btn btn-secondary" id="quitter-annuler">${echapperHtml(t('common.cancel'))}</button>
        <button class="btn btn-danger" id="quitter-confirmer">${echapperHtml(t('quitter.confirmer'))}</button>
      </div>`);
    element('quitter-annuler').addEventListener('click', fermerFenetre);
    element('quitter-confirmer').addEventListener('click', (e) => quitter(e.currentTarget));
  }

  async function quitter(bouton) {
    bouton.disabled = true;
    const logo = document.querySelector('.sidebar-logo img')?.src || '';
    let reponse;
    try {
      reponse = await fetch(`${API_ROOT}/api/bureau/quitter`, { method: 'POST' });
    } catch (e) {
      reponse = null;
    }
    if (!reponse || !reponse.ok) {
      let detail = '';
      try { detail = (await reponse.json()).detail; } catch (e) { /* pas de réponse */ }
      const zone = element('quitter-erreur');
      zone.textContent = t('quitter.erreur', { message: detail || t('error.api_generic') });
      zone.style.display = 'block';
      bouton.disabled = false;
      return;
    }
    afficherColombFerme(logo);
  }

  // Colomb s'arrête : plus aucune page ne peut être chargée, d'où un message
  // écrit directement dans la page (le logo est déjà dans le cache).
  function afficherColombFerme(logo) {
    document.title = t('quitter.ferme_titre');
    document.body.innerHTML = `
      <main id="colomb-ferme" style="position:fixed; inset:0; display:flex; align-items:center; justify-content:center;
        padding:24px; text-align:center; background:var(--bg); color:var(--text);">
        <div>
          ${logo ? `<img src="${logo}" alt="" style="width:96px; height:96px; margin-bottom:20px;" onerror="this.remove()">` : ''}
          <h1 style="font-family:'Playfair Display',serif; font-size:30px; margin-bottom:12px;">${echapperHtml(t('quitter.ferme_titre'))}</h1>
          <p style="font-size:17px; margin-bottom:8px;">${echapperHtml(t('quitter.ferme_message'))}</p>
          <p style="font-size:14px; opacity:0.7;">${echapperHtml(t('quitter.ferme_relancer'))}</p>
        </div>
      </main>`;
  }

  async function initialiser() {
    const lien = element('nav-quitter');
    if (!lien) return;
    lien.addEventListener('click', (e) => {
      e.preventDefault();
      demanderConfirmation();
    });
    if (typeof i18nReady !== 'undefined') await i18nReady;
    if (await modeBureau()) lien.style.display = '';
  }

  initialiser();
})();
