"""Conseils du module Sport (services/xai_engine.py) : règles écrites d'avance.

- sans aucune séance sur 30 jours, ou sans aucune note de récupération sur
  ces séances : ni score, ni conseil, ni alerte, rien d'enregistré ; la
  réponse dit « données insuffisantes » et les pages invitent à saisir des
  séances ou à noter la récupération, en français, néerlandais et anglais ;
- moins de 3 séances : résultat indicatif, jamais « concours » ni « réforme »,
  avec les mêmes poids et les mêmes seuils ;
- sans note de récupération sur 7 jours, l'instantané a une fatigue inconnue
  (et non « élevée ») : ni alerte de surcharge, ni classement « Alerte » ;
- colonie : un pigeon sans instantané est « Non évalué » ; tableau de bord :
  « Aucun conseil actif » au lieu de « en bonne condition » ;
- avec des séances, le conseil est calculé et enregistré comme avant ;
- l'âge (yearling ou adulte) change le texte du conseil, pas le score.

Sur SQLite, et sur PostgreSQL quand COLOMB_TEST_PG_URL est défini.
"""
import json
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

FRONTEND = Path(__file__).resolve().parents[2] / "frontend"
sans_frontend = pytest.mark.skipif(not FRONTEND.is_dir(), reason="frontend absent (conteneur)")


def creer_pigeon(client, matricule, annee=2022):
    reponse = client.post("/api/pigeons/", json={"matricule": matricule, "annee_naissance": annee, "sexe": "male"})
    assert reponse.status_code in (200, 201), reponse.text
    return reponse.json()["id"]


def creer_seance(client, pigeon_id, il_y_a_jours, recuperation=8, condition=8, km=150, rang=1, retour=3600):
    seance = client.post("/api/sport/sessions", json={
        "date": str(date.today() - timedelta(days=il_y_a_jours)), "session_type": "toss", "distance_km": km})
    assert seance.status_code == 201, seance.text
    resultat = client.post(f"/api/sport/sessions/{seance.json()['id']}/results", json={
        "pigeon_id": pigeon_id, "return_time": retour, "internal_rank": rang,
        "recovery_score": recuperation, "condition_score": condition})
    assert resultat.status_code == 201, resultat.text


def rien_d_enregistre(client, pigeon_id):
    """Ni conseil (donc pas d'alerte au tableau de bord), ni événement."""
    assert client.get(f"/api/ai/recommendations/{pigeon_id}").json() == []
    assert client.get(f"/api/ai/recommendations/{pigeon_id}/all").json() == []
    assert client.get(f"/api/ai/events/{pigeon_id}").json() == []
    resume = client.get(f"/api/ai/dashboard/{pigeon_id}").json()
    assert resume["last_recommendation"] is None and resume["score_global"] is None


def test_sans_seance_ni_score_ni_conseil_ni_alerte(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    jamais = creer_pigeon(client, "BE-2022-0000001")
    ancien = creer_pigeon(client, "BE-2022-0000002")
    creer_seance(client, ancien, il_y_a_jours=45)            # hors des 30 derniers jours

    for pigeon_id in (jamais, ancien):
        reponse = client.post(f"/api/ai/recommendations/{pigeon_id}/generate")
        assert reponse.status_code == 200, reponse.text
        assert reponse.json() == {"statut": "donnees_insuffisantes", "motif": "sans_seance", "seances_30j": 0}
        rien_d_enregistre(client, pigeon_id)
    texte = json.dumps(reponse.json(), ensure_ascii=False)
    assert "reforme" not in texte and "vétérinaire" not in texte


def test_sans_note_de_recuperation_pas_assez_de_donnees(moteur_base, client_api):
    """5 séances de 100 km, avec heure de retour, sans rang ni note de
    récupération : 29/100 avec une récupération comptée 0, donc « réforme »
    et « Bilan vétérinaire urgent ». Désormais : pas assez de données."""
    from services.xai_engine import compute_endurance_score, compute_forme_score, compute_recommendation

    client = client_api(moteur_base, erreurs_en_reponse=True)
    pigeon_id = creer_pigeon(client, "BE-2022-0000007")
    for jours in (2, 6, 10, 14, 18):
        creer_seance(client, pigeon_id, jours, recuperation=None, condition=None, km=100, rang=None)
    reponse = client.post(f"/api/ai/recommendations/{pigeon_id}/generate")
    assert reponse.status_code == 200, reponse.text
    assert reponse.json() == {"statut": "donnees_insuffisantes", "motif": "sans_recuperation", "seances_30j": 5}
    rien_d_enregistre(client, pigeon_id)

    # Le cas signalé, avec le calcul (inchangé) : 29/100, « réforme ».
    class Seance:
        distance_km = 100
    class Resultat:
        return_time, internal_rank, recovery_score, session = 3600, None, None, Seance()
    resultats = [Resultat() for _ in range(5)]
    scores = {"forme": compute_forme_score(resultats, resultats[:1])["score"],
              "endurance": compute_endurance_score(resultats)["score"]}
    calcul = compute_recommendation(scores, 0.0)
    assert (calcul["score_global"], calcul["recommendation"]) == (29.0, "reforme")

    # Une seule note de récupération suffit : le conseil est calculé.
    creer_seance(client, pigeon_id, 1, recuperation=8, condition=None, km=100, rang=None)
    conseil = client.post(f"/api/ai/recommendations/{pigeon_id}/generate").json()
    assert "statut" not in conseil and conseil["seances_30j"] == 6 and conseil["indicatif"] is False


def test_moins_de_3_seances_resultat_indicatif(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)

    # 1 excellente séance : 73,6/100, au-dessus du seuil « concours » (70).
    bon = creer_pigeon(client, "BE-2022-0000008")
    creer_seance(client, bon, 1, recuperation=10, condition=10, km=300)
    conseil = client.post(f"/api/ai/recommendations/{bon}/generate").json()
    assert conseil["score_global"] == 73.6                   # score inchangé
    assert conseil["recommendation"] == "entrainement_leger" and conseil["tendance"] == "stable"
    assert conseil["indicatif"] is True and conseil["seances_30j"] == 1
    assert "oncours" not in conseil["title"]

    # 2 très mauvaises séances : sous le seuil « réforme » (30).
    faible = creer_pigeon(client, "BE-2022-0000009")
    for jours in (1, 3):
        creer_seance(client, faible, jours, recuperation=1, condition=1, km=10, rang=10, retour=None)
    conseil = client.post(f"/api/ai/recommendations/{faible}/generate").json()
    assert conseil["score_global"] < 30
    assert conseil["recommendation"] == "repos" and conseil["indicatif"] is True
    assert "vétérinaire" not in conseil["title"] + conseil["message"] + conseil["action"]
    # La liste des conseils le dit aussi (tableau de bord, historique).
    (enregistre,) = client.get(f"/api/ai/recommendations/{faible}").json()
    assert enregistre["indicatif"] is True and enregistre["seances_30j"] == 2

    # À partir de 3 séances, le calcul décide comme avant.
    for jours in (5,):
        creer_seance(client, faible, jours, recuperation=1, condition=1, km=10, rang=10, retour=None)
    conseil = client.post(f"/api/ai/recommendations/{faible}/generate").json()
    assert conseil["recommendation"] == "reforme" and conseil["indicatif"] is False
    for jours in (3, 5):
        creer_seance(client, bon, jours, recuperation=10, condition=10, km=300)
    conseil = client.post(f"/api/ai/recommendations/{bon}/generate").json()
    assert conseil["recommendation"] == "concours" and conseil["indicatif"] is False


def test_poids_et_seuils_du_score_inchanges():
    """Les corrections portent sur les messages, pas sur le calcul."""
    from services.xai_engine import WEIGHTS, compute_recommendation
    assert WEIGHTS == {"recovery": 0.40, "condition": 0.35, "regularity": 0.25}
    # forme × 0,40 + endurance × 0,35 + récupération × 10 × 0,25 ; seuils 70, 50, 30.
    cas = (((100, 20), 9.2, 70.0, "concours"), ((100, 20), 9.1, 69.8, "entrainement_leger"),
           ((75, 0), 8.0, 50.0, "entrainement_leger"), ((75, 0), 7.9, 49.8, "repos"),
           ((25, 0), 8.0, 30.0, "repos"), ((25, 0), 7.9, 29.8, "reforme"))
    for (forme, endurance), recuperation, score, attendu in cas:
        rec = compute_recommendation({"forme": forme, "endurance": endurance}, recuperation)
        assert (rec["score_global"], rec["recommendation"]) == (score, attendu), rec


def test_conseils_enregistres_avant_lus_comme_indicatifs():
    """Le caractère indicatif se lit dans les facteurs explicatifs : vaut aussi
    pour les conseils déjà enregistrés (dont les « réforme » sans séance)."""
    from services.xai_engine import seances_du_conseil
    assert seances_du_conseil([{"nom": "Recuperation", "valeur": 0.0},
                               {"nom": "Regularite entrainement", "valeur": 0}]) == 0
    assert seances_du_conseil([{"nom": "Regularite entrainement", "valeur": 7}]) == 7
    assert seances_du_conseil(None) is None and seances_du_conseil("texte") is None


def test_instantane_sans_seance_sans_fatigue_elevee(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    pigeon_id = creer_pigeon(client, "BE-2022-0000003")
    reponse = client.post(f"/api/ai/snapshots/{pigeon_id}/build")
    assert reponse.status_code == 200, reponse.text
    f = reponse.json()["features"]
    assert f["sessions_30d"] == 0 and f["data_quality"] == "insuffisant"
    assert f["fatigue_risk"] is None                         # et non « eleve »
    assert f["recovery_avg_7d"] is None and f["condition_avg_7d"] is None


def test_instantane_sans_recuperation_sur_7_jours_fatigue_inconnue(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    # Séances de la semaine sans note de récupération.
    sans_note = creer_pigeon(client, "BE-2022-0000010")
    for jours in (1, 3, 5):
        creer_seance(client, sans_note, jours, recuperation=None)
    # Une séance notée, mais il y a 10 jours : rien sur les 7 derniers jours.
    ancienne = creer_pigeon(client, "BE-2022-0000011")
    creer_seance(client, ancienne, 10, recuperation=8)
    for pigeon_id in (sans_note, ancienne):
        f = client.post(f"/api/ai/snapshots/{pigeon_id}/build").json()["features"]
        assert f["recovery_avg_7d"] is None and f["fatigue_risk"] is None, f   # et non « eleve »
    # Avec des notes, mêmes seuils qu'avant (< 4 : élevé, < 6 : moyen).
    for recuperation, attendu in ((2, "eleve"), (5, "moyen"), (7, "faible")):
        pigeon_id = creer_pigeon(client, f"BE-2022-00001{recuperation}0")
        creer_seance(client, pigeon_id, 1, recuperation=recuperation)
        assert client.post(f"/api/ai/snapshots/{pigeon_id}/build").json()["features"]["fatigue_risk"] == attendu


def test_avec_des_seances_le_conseil_est_calcule_et_enregistre(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    pigeon_id = creer_pigeon(client, "BE-2022-0000004")
    for jours in (1, 3, 5):
        creer_seance(client, pigeon_id, jours)
    reponse = client.post(f"/api/ai/recommendations/{pigeon_id}/generate")
    assert reponse.status_code == 200, reponse.text
    conseil = reponse.json()
    assert "statut" not in conseil
    assert conseil["score_global"] > 0 and conseil["recommendation"] != "reforme"
    assert conseil["title"] and conseil["message"] and conseil["action"]
    assert [r["id"] for r in client.get(f"/api/ai/recommendations/{pigeon_id}").json()] == [conseil["id"]]
    f = client.post(f"/api/ai/snapshots/{pigeon_id}/build").json()["features"]
    assert f["sessions_30d"] == 3 and f["fatigue_risk"] == "faible"


def test_l_age_change_le_texte_du_conseil_pas_le_score(moteur_sqlite, client_api):
    """Ce que dit le manuel (§ 11.6) : à séances égales, un yearling et un
    adulte ont le même score et le même conseil ; seul le texte peut changer
    (ici, récupération basse : 12 jours de repos pour un yearling, 10 pour un
    adulte)."""
    client = client_api(moteur_sqlite)
    yearling = creer_pigeon(client, "BE-0000005", annee=date.today().year)
    adulte = creer_pigeon(client, "BE-0000006", annee=date.today().year - 3)
    for pigeon_id in (yearling, adulte):
        for jours in (1, 3):
            creer_seance(client, pigeon_id, jours, recuperation=2, condition=3)
    a, b = (client.post(f"/api/ai/recommendations/{p}/generate").json() for p in (yearling, adulte))
    for champ in ("score_global", "score_forme", "score_endurance", "recommendation", "confiance", "title"):
        assert a[champ] == b[champ], champ
    assert a["recommendation"] == "repos"
    assert "Repos 12 jours" in a["action"] and "Repos 10 jours" in b["action"]
    assert "Première saison" in a["message"] and "Première saison" not in b["message"]


@sans_frontend
def test_pages_sport_invitent_a_saisir_des_seances_dans_les_trois_langues():
    for langue in ("fr", "nl", "en"):
        sport = json.loads((FRONTEND / "locales" / f"{langue}.json").read_text(encoding="utf-8"))["sport"]
        for texte in (sport["ai"]["no_data"]["title"], sport["ai"]["no_data"]["text"],
                      sport["ai"]["no_data"]["toast"], sport["condition"]["no_sessions"]):
            assert texte.strip(), langue
        assert "30" in sport["ai"]["no_data"]["text"] and "30" in sport["condition"]["no_sessions"]
        # Ni alerte ni conseil vétérinaire dans ces textes.
        assert not re.search(r"(?i)vétérin|veterin|dierenarts|alerte|alarm|réform|hervorm|retire",
                             json.dumps(sport["ai"]["no_data"], ensure_ascii=False) + sport["condition"]["no_sessions"])
        # Sans note de récupération : demander de la noter.
        sans_recuperation = sport["ai"]["no_data"]["text_no_recovery"]
        assert set(sans_recuperation) == {"one", "other"} and "{count}" in sans_recuperation["other"]
        assert sport["ai"]["no_data"]["toast_no_recovery"].strip()
        # Moins de 3 séances : résultat indicatif.
        assert sport["ai"]["indicatif"]["badge"].strip() and "3" in sport["ai"]["indicatif"]["text"]
        assert not re.search(r"(?i)vétérin|veterin|dierenarts|alerte|alarm|réform|hervorm|retire",
                             json.dumps([sport["ai"]["no_data"], sport["ai"]["indicatif"]], ensure_ascii=False))
        # Tableau de bord : « Aucun conseil actif », plus « tous en bonne condition ».
        alertes = sport["dashboard"]["ai_alerts"]
        assert "none_text" not in alertes
        assert not re.search(r"(?i)bonne condition|goede conditie|good condition", json.dumps(alertes, ensure_ascii=False))
        # Colonie : les pigeons sans instantané ne sont plus cités en alerte.
        assert "no_snapshot" not in sport["colony"]["alerts"]
        assert "{count}" in sport["colony"]["legend_summary"]["non_evalue"]
    assert json.loads((FRONTEND / "locales" / "fr.json").read_text(encoding="utf-8"))[
        "sport"]["dashboard"]["ai_alerts"]["none_title"] == "Aucun conseil actif"
    # Page Recommandations, pigeon sans conseil actif : plus « en bonne condition ».
    sans_conseil = {
        "fr": "Aucun conseil actif pour ce pigeon. Lancez une analyse pour en obtenir un.",
        "nl": "Geen actief advies voor deze duif. Start een analyse om advies te krijgen.",
        "en": "No active advice for this pigeon. Run an analysis to get some.",
    }
    for langue, attendu in sans_conseil.items():
        locale = (FRONTEND / "locales" / f"{langue}.json").read_text(encoding="utf-8")
        assert json.loads(locale)["sport"]["ai"]["recs"]["none_active_text"] == attendu, langue
        assert not re.search(r"(?i)bonne condition|goede conditie|good condition", locale), langue
    js = FRONTEND / "sport" / "js"
    ai = (js / "sport-ai.js").read_text(encoding="utf-8")
    assert "'donnees_insuffisantes'" in ai and "sport.ai.no_data.text" in ai
    assert "'sans_recuperation'" in ai and "sport.ai.no_data.text_no_recovery" in ai
    # Un instantané pris sans séance n'alimente ni indice, ni alerte, ni catégorie.
    for page in ("sport-ai.js", "sport-condition.js", "sport-colony.js"):
        assert "instantaneSansSeance(" in (js / page).read_text(encoding="utf-8"), page
    api = (js / "sport-api.js").read_text(encoding="utf-8")
    assert "function instantaneSansSeance" in api and "function risqueFatigue" in api
    # Le risque de fatigue ne se lit plus qu'à travers risqueFatigue (inconnu
    # sans note de récupération sur 7 jours, y compris dans les anciens instantanés).
    for page in ("sport-ai.js", "sport-condition.js", "sport-colony.js"):
        texte = (js / page).read_text(encoding="utf-8")
        assert "risqueFatigue(" in texte and ".fatigue_risk" not in texte, page
    # Colonie : « Non évalué » sans instantané, sans séance sur 30 jours, ou sans
    # aucune note de récupération ni de condition sur 7 jours ; même règle pour
    # le classement et pour le badge de la carte.
    colonie = (js / "sport-colony.js").read_text(encoding="utf-8")
    assert "if (!snap || instantaneSansSeance(snap)) return true;" in colonie
    assert "f.recovery_avg_7d == null && f.condition_avg_7d == null" in colonie
    assert colonie.count("pigeonNonEvalue(snap)") == 3            # définition, classement, badge
    assert "categories.surveillance.push" in colonie and "no_snapshot" not in colonie
    # Sans alerte, encadré bleu « Aucune alerte » (et non « Colonie en bonne
    # santé » avec une coche verte), même quand aucun pigeon n'est évalué.
    debut = colonie.index("function renderColonyAlerts")
    sans_alerte = colonie[debut:colonie.index("return alerts.map", debut)]
    assert '<div class="alert-card info">' in sans_alerte
    assert "alert-card success" not in sans_alerte and "✅" not in sans_alerte
    assert "sport.colony.alerts.none_title" in sans_alerte and "healthy" not in colonie
    aucune_alerte = {
        "fr": ("Aucune alerte", "Aucune alerte parmi les pigeons évalués. Les pigeons non évalués ne sont pas pris en compte."),
        "nl": ("Geen waarschuwingen", "Geen waarschuwingen bij de geëvalueerde duiven. Niet-geëvalueerde duiven tellen niet mee."),
        "en": ("No alerts", "No alerts among the evaluated pigeons. Pigeons not evaluated are not taken into account."),
    }
    for langue, (titre, texte) in aucune_alerte.items():
        alertes = json.loads((FRONTEND / "locales" / f"{langue}.json").read_text(encoding="utf-8"))["sport"]["colony"]["alerts"]
        assert (alertes["none_title"], alertes["none_text"]) == (titre, texte), langue
        assert "healthy_title" not in alertes and "healthy_text" not in alertes, langue
    # Résultat indicatif signalé partout où un conseil s'affiche.
    for page in ("sport-ai.js", "sport-dashboard.js", "sport-history.js"):
        assert "badgeIndicatif(" in (js / page).read_text(encoding="utf-8"), page
    assert "ai_alerts.none_text" not in (js / "sport-dashboard.js").read_text(encoding="utf-8")
    # Encadré neutre (information), sans coche verte, sur la page Recommandations.
    debut = ai.index("function renderRecommendations")
    rendu = ai[debut:ai.index("const recMap", debut)]
    assert '<div class="alert-card info">' in rendu and "alert-card success" not in rendu and "✅" not in rendu


def test_le_manuel_dit_ce_que_fait_le_calcul():
    """§ 11.6 à 11.8 : ce que vérifient les tests ci-dessus est écrit dans le manuel."""
    manuel = Path(__file__).resolve().parents[2] / "MANUEL_UTILISATION.md"
    if not manuel.is_file():
        pytest.skip("manuel absent (conteneur)")
    texte = manuel.read_text(encoding="utf-8")
    debut, fin = texte.index("### 11.6"), texte.index("## 12.")
    partie = texte[debut:fin]
    assert "ne change ni le score ni le type de conseil" in partie
    assert "Pas assez de données" in partie and "30 derniers jours" in partie
    assert "ne changent ni les indices ni les conseils" in partie       # événements santé
    assert "Intégration des événements santé récents" not in partie
    assert "Profil génétique" not in partie


def test_le_manuel_dit_quand_colomb_ne_conclut_pas():
    """Pas assez de données, résultat indicatif, fatigue inconnue, non évalués,
    « Aucun conseil actif » : le manuel le dit."""
    manuel = Path(__file__).resolve().parents[2] / "MANUEL_UTILISATION.md"
    if not manuel.is_file():
        pytest.skip("manuel absent (conteneur)")
    texte = manuel.read_text(encoding="utf-8")
    partie = texte[texte.index("### 11.6"):texte.index("## 12.")]
    assert "aucune de ces séances n'a de note de récupération" in partie
    assert "**Indicatif**" in partie and "au moins 3 séances" in partie
    assert "jamais « Concours »" in partie and "ni « Réforme »" in partie
    assert "le risque de fatigue est inconnu" in partie
    assert "la récupération compte comme 0" not in partie
    assert "ne sont comptés ni en **Surveillance médicale** ni dans les alertes" in partie
    assert "est compté dans **Surveillance médicale**" not in partie
    assert "**Aucun conseil actif**" in texte and "bonne condition" not in texte
    assert "**Aucun conseil actif pour ce pigeon**" in partie
