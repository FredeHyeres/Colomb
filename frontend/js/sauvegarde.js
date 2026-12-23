// ===== SAUVEGARDE ET RESTAURATION (mode bureau seulement) =====
// Carte « Sauvegarde » de Mon Élevage, et restauration depuis l'assistant de
// premier lancement. Sous Docker, rien ne s'affiche (adresses absentes).
// Dépend de js/config.js (API_ROOT) et js/i18n.js (t, echapperHtml,
// getLocaleCode, getCurrentLang, texteErreurApi). Voir backend/routers/sauvegarde.py.

const Sauvegarde = (() => {
  const adresse = (chemin) => `${API_ROOT}/api/sauvegarde${chemin}`;

  async function modeBureau() {
    try {
      const reponse = await fetch(`${API_ROOT}/health`, { cache: 'no-store' });
      return (await reponse.json()).mode === 'bureau';
    } catch (e) {
      return false;
    }
  }

  async function appeler(chemin, options = {}) {
    const reponse = await fetch(adresse(chemin), options);
    if (!reponse.ok) {
      const corps = await reponse.json().catch(() => ({}));
      const texte = texteErreurApi(corps.detail)
        || (typeof corps.detail === 'string' ? corps.detail : t('error.api_generic'));
      const erreur = new Error(texte);
      erreur.detail = corps.detail;
      throw erreur;
    }
    return reponse.status === 204 ? null : reponse.json();
  }

  function envoyerJson(chemin, corps) {
    return appeler(chemin, { method: 'POST', headers: { 'Content-Type': 'application/json' },
                             body: JSON.stringify(corps) });
  }

  // ── Mise en forme ───────────────────────────────────────────────────────────
  function taille(octets) {
    const unites = [['gigabyte', 1024 ** 3], ['megabyte', 1024 ** 2], ['kilobyte', 1024]];
    for (const [unite, valeur] of unites) {
      if (octets >= valeur) {
        return new Intl.NumberFormat(getLocaleCode(), { style: 'unit', unit: unite, maximumFractionDigits: 1 })
          .format(octets / valeur);
      }
    }
    return new Intl.NumberFormat(getLocaleCode(), { style: 'unit', unit: 'byte' }).format(octets);
  }

  function date(iso) {
    const d = iso ? new Date(iso) : null;
    if (!d || isNaN(d)) return echapperHtml(iso || '?');
    return d.toLocaleString(getLocaleCode(), { dateStyle: 'long', timeStyle: 'short' });
  }

  const pigeons = (n) => (n === null || n === undefined) ? '?' : t('sauvegarde.nb_pigeons', { count: n });
  const photos = (n) => t('sauvegarde.nb_photos', { count: n });

  function encadre(texte, couleur = 'var(--warning)') {
    return `<div style="border-left:4px solid ${couleur}; background:var(--bg); padding:10px 14px;
      border-radius:6px; margin:12px 0; font-size:14px; line-height:1.5;">${texte}</div>`;
  }

  // ── Restauration (commune à Mon Élevage et à l'assistant) ─────────────────
  // zone : élément où s'affichent vérification, aperçu, confirmation et résultat.
  // demande : { fichier } (sauvegarde complète), { copie: nom } (copie
  // automatique) ou { securite: nom } (copie d'avant restauration).
  async function restaurer(zone, demande, apresSucces) {
    zone.innerHTML = encadre(`⏳ ${t('sauvegarde.verification')}`, 'var(--accent)');
    let apercu;
    try {
      if (demande.fichier) {
        apercu = await appeler('/verifier', { method: 'POST', headers: { 'Content-Type': 'application/zip' },
                                              body: demande.fichier });
      } else if (demande.securite) {
        apercu = await envoyerJson('/verifier-copie-securite', { nom: demande.securite });
      } else {
        apercu = await envoyerJson('/verifier-copie', { nom: demande.copie });
      }
    } catch (erreur) {
      afficherErreur(zone, erreur);
      return;
    }
    afficherApercu(zone, apercu, apresSucces);
  }

  function afficherApercu(zone, apercu, apresSucces) {
    const actuelles = apercu.actuelles || {};
    const lignes = [];
    if (apercu.type === 'fichier') {
      lignes.push(t('sauvegarde.apercu_fichier', { date: date(apercu.date),
        version: echapperHtml(apercu.version_colomb || '?'), pigeons: pigeons(apercu.pigeons),
        photos: photos(apercu.photos) }));
      lignes.push(`<strong>${t('sauvegarde.apercu_remplace', { pigeons: pigeons(actuelles.pigeons),
        photos: photos(actuelles.photos) })}</strong>`);
    } else if (apercu.type === 'securite') {
      lignes.push(t('sauvegarde.apercu_securite', { date: date(apercu.date), pigeons: pigeons(apercu.pigeons) }));
      lignes.push(`<strong>${t('sauvegarde.apercu_securite_remplace', { pigeons: pigeons(actuelles.pigeons),
        photos: photos(actuelles.photos) })}</strong>`);
      if (apercu.photos !== null && apercu.photos !== undefined) {
        lignes.push(t('sauvegarde.apercu_securite_photos', { photos: photos(apercu.photos) }));
      } else {
        let sansPhotos = `⚠️ ${t('sauvegarde.apercu_securite_sans_photos')}`;
        if (apercu.photos_manquantes > 0) {
          sansPhotos += ` ${t('sauvegarde.apercu_photos_manquantes', { count: apercu.photos_manquantes })}`;
        }
        lignes.push(sansPhotos);
      }
      if (!apercu.reglages) lignes.push(t('sauvegarde.apercu_securite_sans_reglages'));
    } else {
      lignes.push(t('sauvegarde.apercu_copie', { date: date(apercu.date), pigeons: pigeons(apercu.pigeons) }));
      lignes.push(`<strong>${t('sauvegarde.apercu_copie_remplace', { pigeons: pigeons(actuelles.pigeons) })}</strong>`);
      let photosAvert = `⚠️ ${t('sauvegarde.apercu_photos_peuvent_manquer')}`;
      if (apercu.photos_manquantes > 0) {
        photosAvert += ` ${t('sauvegarde.apercu_photos_manquantes', { count: apercu.photos_manquantes })}`;
      }
      lignes.push(photosAvert);
    }
    if (apercu.migree) lignes.push(t('sauvegarde.apercu_migree'));
    lignes.push(t('sauvegarde.apercu_copie_securite'));
    if (apercu.type === 'securite') lignes.push(t('sauvegarde.apercu_securite_intacte'));
    const libelleConfirmer = apercu.type === 'securite' ? t('sauvegarde.revenir') : t('sauvegarde.confirmer');

    zone.innerHTML = encadre(`
      <div style="font-weight:600; margin-bottom:6px;">${t(apercu.type === 'securite'
        ? 'sauvegarde.apercu_titre_securite' : 'sauvegarde.apercu_titre')}</div>
      ${lignes.map(l => `<p style="margin:6px 0;">${l}</p>`).join('')}
      <div class="form-actions" style="display:flex; justify-content:flex-end; gap:8px; margin-top:12px;">
        <button type="button" class="btn btn-secondary" data-sv="annuler">${t('common.cancel')}</button>
        <button type="button" class="btn btn-danger" data-sv="confirmer">${libelleConfirmer}</button>
      </div>`, 'var(--danger)');

    zone.querySelector('[data-sv="annuler"]').addEventListener('click', async () => {
      zone.innerHTML = '';
      try { await envoyerJson('/annuler', { jeton: apercu.jeton }); } catch (e) { /* rien à faire */ }
    });
    zone.querySelector('[data-sv="confirmer"]').addEventListener('click', () => appliquer(zone, apercu, apresSucces));
  }

  async function appliquer(zone, apercu, apresSucces) {
    zone.innerHTML = encadre(`⏳ ${t('sauvegarde.en_cours')}`, 'var(--accent)');
    try {
      const resultat = await envoyerJson('/restaurer', { jeton: apercu.jeton, lang: getCurrentLang() });
      if (resultat.lang) localStorage.setItem(I18N_STORAGE_KEY, resultat.lang);
      zone.innerHTML = encadre(`✅ ${t('sauvegarde.reussie', { pigeons: pigeons(resultat.pigeons) })}<br>
        <span style="font-size:13px; color:var(--text-light);">${t('sauvegarde.copie_securite_ou',
          { dossier: echapperHtml(resultat.copie_securite) })}</span>`, 'var(--success)');
      setTimeout(() => apresSucces(resultat), 2500);
    } catch (erreur) {
      afficherErreur(zone, erreur);
    }
  }

  function afficherErreur(zone, erreur) {
    zone.innerHTML = encadre(`❌ ${echapperHtml(erreur.message)}
      <div class="form-actions" style="display:flex; justify-content:flex-end; margin-top:8px;">
        <button type="button" class="btn btn-secondary" data-sv="fermer">${t('common.close')}</button>
      </div>`, 'var(--danger)');
    zone.querySelector('[data-sv="fermer"]').addEventListener('click', () => { zone.innerHTML = ''; });
  }

  // ── Télécharger une sauvegarde ──────────────────────────────────────────────
  async function telecharger(bouton, zone) {
    bouton.disabled = true;
    zone.innerHTML = encadre(`⏳ ${t('sauvegarde.preparation')}`, 'var(--accent)');
    try {
      const pret = await appeler('/creer', { method: 'POST' });
      const lien = document.createElement('a');
      lien.href = adresse(`/telecharger/${encodeURIComponent(pret.jeton)}`);
      lien.download = pret.nom;
      document.body.appendChild(lien);
      lien.click();
      lien.remove();
      zone.innerHTML = encadre(`✅ ${t('sauvegarde.prete', { nom: echapperHtml(pret.nom), taille: taille(pret.taille),
        pigeons: pigeons(pret.pigeons), photos: photos(pret.photos) })}`, 'var(--success)');
    } catch (erreur) {
      afficherErreur(zone, erreur);
    } finally {
      bouton.disabled = false;
    }
  }

  // ── Carte de Mon Élevage ────────────────────────────────────────────────────
  function libelleCopie(copie) {
    return t(`sauvegarde.type_copie.${copie.type}`);
  }

  function tableauCopies(copies) {
    if (!copies.length) return `<p style="color:var(--text-light);">${t('sauvegarde.copies_aucune')}</p>`;
    const lignes = copies.map(c => {
      const action = c.etat === 'ok'
        ? `<button type="button" class="btn btn-secondary" style="padding:6px 12px; font-size:13px;"
             data-sv-copie="${echapperHtml(c.nom)}">${t('sauvegarde.restaurer_copie')}</button>`
        : `<span style="color:var(--text-light); font-size:13px;">${t(`sauvegarde.etat_copie.${c.etat}`)}</span>`;
      return `<tr><td>${date(c.date)}</td><td>${libelleCopie(c)}</td><td>${pigeons(c.pigeons)}</td>
        <td style="text-align:right;">${action}</td></tr>`;
    }).join('');
    return `<div class="table-container"><table>
      <thead><tr><th>${t('sauvegarde.col_date')}</th><th>${t('sauvegarde.col_type')}</th>
        <th>${t('sauvegarde.col_pigeons')}</th><th></th></tr></thead>
      <tbody>${lignes}</tbody></table></div>`;
  }

  // Copies d'avant restauration : revenir à ces données, ou les supprimer.
  function tableauCopiesSecurite(copies) {
    if (!copies.length) return `<p style="color:var(--text-light);">${t('sauvegarde.securite_aucune')}</p>`;
    const petit = 'style="padding:6px 12px; font-size:13px;"';
    const lignes = copies.map(c => {
      const nom = echapperHtml(c.nom);
      const revenir = c.etat === 'ok'
        ? `<button type="button" class="btn btn-secondary" ${petit} data-sv-revenir="${nom}">${t('sauvegarde.revenir')}</button>`
        : `<span style="color:var(--text-light); font-size:13px;">${t(`sauvegarde.etat_copie.${c.etat}`)}</span>`;
      const sansPhotos = (c.photos === null || c.photos === undefined)
        ? `<br><span style="font-size:12px; color:var(--text-light);">${t('sauvegarde.securite_sans_photos')}</span>` : '';
      return `<tr><td>${date(c.date)}</td><td>${pigeons(c.pigeons)}</td><td>${taille(c.taille)}${sansPhotos}</td>
        <td style="text-align:right; white-space:nowrap;">${revenir}
          <button type="button" class="btn btn-danger" ${petit} data-sv-supprimer="${nom}">${t('sauvegarde.supprimer')}</button>
        </td></tr>`;
    }).join('');
    return `<div class="table-container"><table>
      <thead><tr><th>${t('sauvegarde.col_date')}</th><th>${t('sauvegarde.col_pigeons')}</th>
        <th>${t('sauvegarde.col_taille')}</th><th></th></tr></thead>
      <tbody>${lignes}</tbody></table></div>`;
  }

  function confirmerSuppression(zone, copie, apresSuppression) {
    zone.innerHTML = encadre(`
      <p style="margin:0;">${t('sauvegarde.suppression_confirmer', { date: date(copie.date), taille: taille(copie.taille) })}</p>
      <div class="form-actions" style="display:flex; justify-content:flex-end; gap:8px; margin-top:12px;">
        <button type="button" class="btn btn-secondary" data-sv="annuler">${t('common.cancel')}</button>
        <button type="button" class="btn btn-danger" data-sv="supprimer">${t('sauvegarde.supprimer')}</button>
      </div>`, 'var(--danger)');
    zone.querySelector('[data-sv="annuler"]').addEventListener('click', () => { zone.innerHTML = ''; });
    zone.querySelector('[data-sv="supprimer"]').addEventListener('click', async (e) => {
      e.currentTarget.disabled = true;
      try {
        await envoyerJson('/supprimer-copie-securite', { nom: copie.nom });
        apresSuppression();
      } catch (erreur) {
        afficherErreur(zone, erreur);
      }
    });
  }

  async function afficherCarte(conteneur, message) {
    if (!conteneur || !(await modeBureau())) return;
    let etat;
    try {
      etat = await appeler('/etat');
    } catch (erreur) {
      conteneur.innerHTML = '';
      return;
    }
    const avertissements = [];
    if (etat.recuperation) {
      avertissements.push(encadre(`⚠️ ${t('sauvegarde.recuperation', { dossier: echapperHtml(etat.recuperation.copie) })}`));
    }
    if (etat.copie_du_jour && etat.copie_du_jour.statut === 'echec') {
      avertissements.push(encadre(`⚠️ ${t('sauvegarde.copie_du_jour_echec', {
        erreur: echapperHtml(etat.copie_du_jour.erreur || '') })}`, 'var(--danger)'));
    }

    conteneur.innerHTML = `
      <div class="card" id="carte-sauvegarde-contenu" style="margin-top:24px;">
        <div class="card-title">💾 ${t('sauvegarde.titre')}</div>
        ${avertissements.join('')}
        <p style="margin-bottom:12px;">${t('sauvegarde.intro')}</p>
        <div style="display:flex; gap:12px; flex-wrap:wrap;">
          <button type="button" class="btn btn-primary" id="sv-telecharger">${t('sauvegarde.telecharger')}</button>
          <label class="btn btn-secondary" style="cursor:pointer;">
            ${t('sauvegarde.restaurer_fichier')}
            <input type="file" id="sv-fichier" accept=".zip,application/zip" style="display:none;">
          </label>
        </div>
        ${encadre(`🔒 ${t('sauvegarde.avertissement_coordonnees')}`)}
        <div id="sv-zone" aria-live="polite"></div>

        <div style="font-weight:600; font-size:14px; margin:24px 0 8px; padding-bottom:8px;
          border-bottom:1px solid var(--border);">${t('sauvegarde.copies_titre')}</div>
        <p style="margin:6px 0;">${t('sauvegarde.copies_intro')}</p>
        ${encadre(`💽 ${t('sauvegarde.copies_meme_disque')}`)}
        ${tableauCopies(etat.copies)}

        <div style="font-weight:600; font-size:14px; margin:24px 0 8px; padding-bottom:8px;
          border-bottom:1px solid var(--border);">${t('sauvegarde.securite_titre')}</div>
        <p style="margin:6px 0;">${t('sauvegarde.securite_intro')}</p>
        ${tableauCopiesSecurite(etat.copies_securite || [])}
        <p style="margin-top:10px; font-size:12px; color:var(--text-light); word-break:break-all;">
          ${t('sauvegarde.dossier', { dossier: echapperHtml(etat.dossier_sauvegardes) })}</p>
      </div>`;

    const zone = conteneur.querySelector('#sv-zone');
    const recharger = () => window.location.reload();
    conteneur.querySelector('#sv-telecharger').addEventListener('click', (e) => telecharger(e.currentTarget, zone));
    conteneur.querySelector('#sv-fichier').addEventListener('change', (e) => {
      const fichier = e.target.files[0];
      e.target.value = '';
      if (fichier) restaurer(zone, { fichier }, recharger);
    });
    conteneur.querySelectorAll('[data-sv-copie]').forEach(bouton => {
      bouton.addEventListener('click', () => {
        zone.scrollIntoView({ behavior: 'smooth', block: 'center' });
        restaurer(zone, { copie: bouton.dataset.svCopie }, recharger);
      });
    });
    const copiesSecurite = new Map((etat.copies_securite || []).map(c => [c.nom, c]));
    conteneur.querySelectorAll('[data-sv-revenir]').forEach(bouton => {
      bouton.addEventListener('click', () => {
        zone.scrollIntoView({ behavior: 'smooth', block: 'center' });
        restaurer(zone, { securite: bouton.dataset.svRevenir }, recharger);
      });
    });
    conteneur.querySelectorAll('[data-sv-supprimer]').forEach(bouton => {
      bouton.addEventListener('click', () => {
        zone.scrollIntoView({ behavior: 'smooth', block: 'center' });
        confirmerSuppression(zone, copiesSecurite.get(bouton.dataset.svSupprimer),
          () => afficherCarte(conteneur, `✅ ${t('sauvegarde.suppression_faite')}`));
      });
    });
    if (message) zone.innerHTML = encadre(message, 'var(--success)');
  }

  return { modeBureau, afficherCarte, restaurer };
})();
