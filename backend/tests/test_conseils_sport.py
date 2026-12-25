"""Conseils du module Sport (services/xai_engine.py) : règles écrites d'avance.

- sans aucune séance sur 30 jours : ni score, ni conseil, ni alerte, rien
  d'enregistré ; la réponse dit « données insuffisantes » et les pages
  invitent à saisir des séances, en français, néerlandais et anglais ;
- l'instantané pris sans séance ne déclare pas de fatigue « élevée » ;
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


def creer_seance(client, pigeon_id, il_y_a_jours, recuperation=8, condition=8, km=150):
    seance = client.post("/api/sport/sessions", json={
        "date": str(date.today() - timedelta(days=il_y_a_jours)), "session_type": "toss", "distance_km": km})
    assert seance.status_code == 201, seance.text
    resultat = client.post(f"/api/sport/sessions/{seance.json()['id']}/results", json={
        "pigeon_id": pigeon_id, "return_time": 3600, "internal_rank": 1,
        "recovery_score": recuperation, "condition_score": condition})
    assert resultat.status_code == 201, resultat.text


def test_sans_seance_ni_score_ni_conseil_ni_alerte(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    jamais = creer_pigeon(client, "BE-2022-0000001")
    ancien = creer_pigeon(client, "BE-2022-0000002")
    creer_seance(client, ancien, il_y_a_jours=45)            # hors des 30 derniers jours

    for pigeon_id in (jamais, ancien):
        reponse = client.post(f"/api/ai/recommendations/{pigeon_id}/generate")
        assert reponse.status_code == 200, reponse.text
        assert reponse.json() == {"statut": "donnees_insuffisantes", "seances_30j": 0}
        # Rien d'enregistré : ni conseil (donc pas d'alerte au tableau de bord), ni événement.
        assert client.get(f"/api/ai/recommendations/{pigeon_id}").json() == []
        assert client.get(f"/api/ai/recommendations/{pigeon_id}/all").json() == []
        assert client.get(f"/api/ai/events/{pigeon_id}").json() == []
        resume = client.get(f"/api/ai/dashboard/{pigeon_id}").json()
        assert resume["last_recommendation"] is None and resume["score_global"] is None
    texte = json.dumps(reponse.json(), ensure_ascii=False)
    assert "reforme" not in texte and "vétérinaire" not in texte


def test_instantane_sans_seance_sans_fatigue_elevee(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    pigeon_id = creer_pigeon(client, "BE-2022-0000003")
    reponse = client.post(f"/api/ai/snapshots/{pigeon_id}/build")
    assert reponse.status_code == 200, reponse.text
    f = reponse.json()["features"]
    assert f["sessions_30d"] == 0 and f["data_quality"] == "insuffisant"
    assert f["fatigue_risk"] is None                         # et non « eleve »
    assert f["recovery_avg_7d"] is None and f["condition_avg_7d"] is None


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
    js = FRONTEND / "sport" / "js"
    ai = (js / "sport-ai.js").read_text(encoding="utf-8")
    assert "'donnees_insuffisantes'" in ai and "sport.ai.no_data.text" in ai
    # Un instantané pris sans séance n'alimente ni indice, ni alerte, ni catégorie.
    for page in ("sport-ai.js", "sport-condition.js", "sport-colony.js"):
        assert "instantaneSansSeance(" in (js / page).read_text(encoding="utf-8"), page
    assert "function instantaneSansSeance" in (js / "sport-api.js").read_text(encoding="utf-8")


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
