"""Classements par moyenne de récupération : les pigeons sans score passent
en dernier, sur PostgreSQL comme sur SQLite.

PostgreSQL range les NULL en tête d'un tri décroissant : un pigeon dont les
résultats n'ont pas de score de récupération (moyenne NULL) arrivait premier
du « top pigeons » du tableau de bord Sport. SQLite les range en dernier.
"""
import asyncio
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from models import Pigeon, PigeonTrainingResult, TrainingSession
from models.pigeon import Sexe
from models.sport import SessionType
from services.analytics_service import get_sport_dashboard


def run(coro):
    return asyncio.run(coro)


def preparer(moteur):
    """A : moyenne 8,5 ; C : moyenne 5 ; B : résultats sans score (moyenne NULL)."""
    async def inserer():
        async with AsyncSession(moteur) as s:
            s.add_all([Pigeon(id=k, matricule=f"BE-2024-{k}", annee_naissance=2024, sexe=Sexe.male)
                       for k in "ABC"])
            s1 = TrainingSession(date=date(2026, 4, 1), session_type=SessionType.toss, distance_km=50)
            s2 = TrainingSession(date=date(2026, 4, 8), session_type=SessionType.toss, distance_km=60)
            s.add_all([s1, s2])
            await s.flush()
            for session, scores in ((s1, {"A": 8, "B": None, "C": 5}), (s2, {"A": 9, "B": None})):
                for pigeon, score in scores.items():
                    s.add(PigeonTrainingResult(session_id=session.id, pigeon_id=pigeon,
                                               recovery_score=score))
            await s.commit()
    run(inserer())


def test_top_pigeons_du_tableau_de_bord_sans_score_en_dernier(moteur_base, client_api):
    preparer(moteur_base)
    top = client_api(moteur_base).get("/api/sport/dashboard").json()["top_pigeons"]
    assert [p["pigeon_id"] for p in top] == ["A", "C", "B"]
    assert top[-1]["avg_recovery"] is None


def test_meilleur_pigeon_des_statistiques_ignore_les_scores_vides(moteur_base):
    preparer(moteur_base)

    async def stats():
        async with AsyncSession(moteur_base) as s:
            return await get_sport_dashboard(s)
    assert run(stats())["best_recovery_pigeon_id"] == "A"
