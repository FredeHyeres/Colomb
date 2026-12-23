import json
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, or_
from sqlalchemy.orm import selectinload
from database import get_db
from suppressions import compter_liens, refuser_si_utilise
from models.sport import (
    TrainingSession, PigeonTrainingResult,
    FeedIngredient, FeedMix, NutritionPlan, NutritionAssignment, Supplement,
)
from models.pigeon import Pigeon, Statut
from schemas.sport import (
    TrainingSessionCreate, TrainingSessionUpdate, TrainingSessionResponse,
    PigeonTrainingResultCreate, PigeonTrainingResultResponse,
    FeedIngredientCreate, FeedIngredientUpdate, FeedIngredientResponse,
    FeedMixCreate, FeedMixUpdate, FeedMixResponse,
    NutritionPlanCreate, NutritionPlanUpdate, NutritionPlanResponse,
    NutritionAssignmentCreate, NutritionAssignmentResponse,
    NutritionAssignmentBulkCreate, NutritionCalendarRow, CalendarMixEntry,
    SupplementCreate, SupplementUpdate, SupplementResponse,
    SportDashboardResponse,
)
from typing import List, Optional
from datetime import date, timedelta

router = APIRouter(prefix="/sport", tags=["Sport"])


# ── Sessions d'entraînement ───────────────────────────────────────────────────

@router.get("/sessions", response_model=List[TrainingSessionResponse])
async def get_sessions(skip: int = 0, limit: int = 50, db: AsyncSession = Depends(get_db)):
    """Liste toutes les séances d'entraînement, du plus récent au plus ancien."""
    result = await db.execute(
        select(TrainingSession)
        .options(selectinload(TrainingSession.results))
        .order_by(TrainingSession.date.desc())
        .offset(skip)
        .limit(limit)
    )
    return result.scalars().all()


@router.get("/sessions/{session_id}", response_model=TrainingSessionResponse)
async def get_session(session_id: int, db: AsyncSession = Depends(get_db)):
    """Retourne le détail d'une séance avec ses résultats."""
    result = await db.execute(
        select(TrainingSession)
        .options(selectinload(TrainingSession.results))
        .where(TrainingSession.id == session_id)
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Séance non trouvée")
    return session


@router.post("/sessions", response_model=TrainingSessionResponse, status_code=201)
async def create_session(data: TrainingSessionCreate, db: AsyncSession = Depends(get_db)):
    """Crée une nouvelle séance d'entraînement."""
    session = TrainingSession(**data.model_dump())
    db.add(session)
    await db.commit()
    result = await db.execute(
        select(TrainingSession)
        .options(selectinload(TrainingSession.results))
        .where(TrainingSession.id == session.id)
    )
    return result.scalar_one()


@router.put("/sessions/{session_id}", response_model=TrainingSessionResponse)
async def update_session(session_id: int, data: TrainingSessionUpdate, db: AsyncSession = Depends(get_db)):
    """Met à jour une séance d'entraînement."""
    result = await db.execute(select(TrainingSession).where(TrainingSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Séance non trouvée")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(session, key, value)
    await db.commit()
    result2 = await db.execute(
        select(TrainingSession)
        .options(selectinload(TrainingSession.results))
        .where(TrainingSession.id == session_id)
    )
    return result2.scalar_one()


@router.delete("/sessions/{session_id}", status_code=204)
async def delete_session(session_id: int, db: AsyncSession = Depends(get_db)):
    """Supprime une séance (et ses résultats par cascade)."""
    result = await db.execute(select(TrainingSession).where(TrainingSession.id == session_id))
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Séance non trouvée")
    await db.delete(session)
    await db.commit()


@router.post("/sessions/{session_id}/results", response_model=PigeonTrainingResultResponse, status_code=201)
async def add_result(session_id: int, data: PigeonTrainingResultCreate, db: AsyncSession = Depends(get_db)):
    """Ajoute le résultat d'un pigeon pour une séance."""
    r = await db.execute(select(TrainingSession).where(TrainingSession.id == session_id))
    if not r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Séance non trouvée")
    result_obj = PigeonTrainingResult(session_id=session_id, **data.model_dump())
    db.add(result_obj)
    await db.commit()
    await db.refresh(result_obj)
    return result_obj


@router.get("/pigeons/{pigeon_id}/history", response_model=List[PigeonTrainingResultResponse])
async def get_pigeon_history(pigeon_id: str, db: AsyncSession = Depends(get_db)):
    """Retourne l'historique d'entraînement complet d'un pigeon avec la date de séance."""
    result = await db.execute(
        select(PigeonTrainingResult)
        .options(selectinload(PigeonTrainingResult.session))
        .where(PigeonTrainingResult.pigeon_id == pigeon_id)
        .order_by(PigeonTrainingResult.id.desc())
    )
    rows = result.scalars().all()
    out = []
    for r in rows:
        d = PigeonTrainingResultResponse.model_validate(r)
        if r.session:
            d.session_date = r.session.date
            d.session_type = r.session.session_type.value if r.session.session_type else None
            d.distance_km = r.session.distance_km
            d.weather = r.session.weather
        out.append(d)
    return out


# ── Dashboard analytique ──────────────────────────────────────────────────────

@router.get("/dashboard", response_model=SportDashboardResponse)
async def get_dashboard(db: AsyncSession = Depends(get_db)):
    """
    Retourne les statistiques globales du domaine sport :
    - total_sessions
    - pigeons_en_forme (recovery >= 7 sur dernière séance)
    - alertes_actives (recovery < 4)
    - sessions_recentes (5 dernières)
    - top_pigeons
    """
    # Total sessions
    total_result = await db.execute(select(func.count(TrainingSession.id)))
    total_sessions = total_result.scalar() or 0

    # 5 dernières sessions
    recent_result = await db.execute(
        select(TrainingSession)
        .options(selectinload(TrainingSession.results))
        .order_by(TrainingSession.date.desc())
        .limit(5)
    )
    sessions_recentes = recent_result.scalars().all()

    # Pigeons en forme : recovery >= 7 sur leur dernier résultat
    # Sous-requête : dernier résultat par pigeon
    subq = (
        select(
            PigeonTrainingResult.pigeon_id,
            func.max(PigeonTrainingResult.id).label("last_id"),
        )
        .group_by(PigeonTrainingResult.pigeon_id)
        .subquery()
    )
    forme_result = await db.execute(
        select(func.count()).select_from(
            select(PigeonTrainingResult)
            .join(subq, PigeonTrainingResult.id == subq.c.last_id)
            .where(PigeonTrainingResult.recovery_score >= 7)
            .subquery()
        )
    )
    pigeons_en_forme = forme_result.scalar() or 0

    # Alertes actives : recovery < 4 sur le dernier résultat
    alerte_result = await db.execute(
        select(func.count()).select_from(
            select(PigeonTrainingResult)
            .join(subq, PigeonTrainingResult.id == subq.c.last_id)
            .where(PigeonTrainingResult.recovery_score < 4)
            .subquery()
        )
    )
    alertes_actives = alerte_result.scalar() or 0

    # Top pigeons : meilleur score de récupération moyen
    top_result = await db.execute(
        select(
            PigeonTrainingResult.pigeon_id,
            func.avg(PigeonTrainingResult.recovery_score).label("avg_recovery"),
            func.count(PigeonTrainingResult.id).label("nb_sessions"),
        )
        .group_by(PigeonTrainingResult.pigeon_id)
        # Pigeons sans score de récupération en dernier (PostgreSQL les mettait en tête).
        .order_by(func.avg(PigeonTrainingResult.recovery_score).desc().nulls_last())
        .limit(5)
    )
    top_pigeons = [
        {
            "pigeon_id": row.pigeon_id,
            "avg_recovery": round(float(row.avg_recovery), 1) if row.avg_recovery else None,
            "nb_sessions": row.nb_sessions,
        }
        for row in top_result.all()
    ]

    return SportDashboardResponse(
        total_sessions=total_sessions,
        pigeons_en_forme=pigeons_en_forme,
        alertes_actives=alertes_actives,
        sessions_recentes=sessions_recentes,
        top_pigeons=top_pigeons,
    )


# ── Nutrition — Ingrédients ───────────────────────────────────────────────────

@router.get("/nutrition/ingredients", response_model=List[FeedIngredientResponse])
async def list_ingredients(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FeedIngredient).order_by(FeedIngredient.name).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.post("/nutrition/ingredients", response_model=FeedIngredientResponse, status_code=201)
async def create_ingredient(data: FeedIngredientCreate, db: AsyncSession = Depends(get_db)):
    obj = FeedIngredient(**data.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.put("/nutrition/ingredients/{ingredient_id}", response_model=FeedIngredientResponse)
async def update_ingredient(ingredient_id: int, data: FeedIngredientUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedIngredient).where(FeedIngredient.id == ingredient_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Ingrédient non trouvé")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/nutrition/ingredients/{ingredient_id}", status_code=204)
async def delete_ingredient(ingredient_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedIngredient).where(FeedIngredient.id == ingredient_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Ingrédient non trouvé")
    await db.delete(obj)
    await db.commit()


# ── Nutrition — Mélanges ──────────────────────────────────────────────────────

@router.get("/nutrition/mixes", response_model=List[FeedMixResponse])
async def list_mixes(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(FeedMix).order_by(FeedMix.name).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.post("/nutrition/mixes", response_model=FeedMixResponse, status_code=201)
async def create_mix(data: FeedMixCreate, db: AsyncSession = Depends(get_db)):
    obj = FeedMix(**data.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/nutrition/mixes/{mix_id}", response_model=FeedMixResponse)
async def get_mix(mix_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedMix).where(FeedMix.id == mix_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Mélange non trouvé")
    return obj


@router.put("/nutrition/mixes/{mix_id}", response_model=FeedMixResponse)
async def update_mix(mix_id: int, data: FeedMixUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedMix).where(FeedMix.id == mix_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Mélange non trouvé")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/nutrition/mixes/{mix_id}", status_code=204)
async def delete_mix(mix_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(FeedMix).where(FeedMix.id == mix_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Mélange non trouvé")
    # Mélange choisi dans un plan alimentaire : 409, rien n'est supprimé.
    # Sa composition (feed_mix_ingredients) part avec lui, comme avant.
    comptes = await compter_liens(db, "feed_mixes", mix_id, ignorer={("feed_mix_ingredients", "mix_id")})
    refuser_si_utilise(comptes, "melange", obj.name, "melange_plans")
    await db.delete(obj)
    await db.commit()


# ── Nutrition — Plans ─────────────────────────────────────────────────────────

@router.get("/nutrition/plans", response_model=List[NutritionPlanResponse])
async def list_plans(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(NutritionPlan).order_by(NutritionPlan.name).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.post("/nutrition/plans", response_model=NutritionPlanResponse, status_code=201)
async def create_plan(data: NutritionPlanCreate, db: AsyncSession = Depends(get_db)):
    obj = NutritionPlan(**data.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/nutrition/plans/{plan_id}", response_model=NutritionPlanResponse)
async def get_plan(plan_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(NutritionPlan).where(NutritionPlan.id == plan_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Plan non trouvé")
    return obj


@router.put("/nutrition/plans/{plan_id}", response_model=NutritionPlanResponse)
async def update_plan(plan_id: int, data: NutritionPlanUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(NutritionPlan).where(NutritionPlan.id == plan_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Plan non trouvé")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/nutrition/plans/{plan_id}", status_code=204)
async def delete_plan(plan_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(NutritionPlan).where(NutritionPlan.id == plan_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Plan non trouvé")
    # Plan affecté à des pigeons : 409, rien n'est supprimé.
    comptes = await compter_liens(db, "nutrition_plans", plan_id)
    refuser_si_utilise(comptes, "plan", obj.name, "plan_affectations")
    await db.delete(obj)
    await db.commit()


# ── Nutrition — Affectations (période) ───────────────────────────────────────

@router.get("/nutrition/affectations/", response_model=List[NutritionAssignmentResponse])
async def get_affectations(
    pigeon_id: Optional[str] = None,
    is_individual: Optional[bool] = None,
    db: AsyncSession = Depends(get_db),
):
    """Liste les affectations, optionnellement filtrées par pigeon ou type."""
    q = (
        select(NutritionAssignment)
        .options(selectinload(NutritionAssignment.plan))
        .order_by(NutritionAssignment.date_debut.desc())
    )
    if pigeon_id:
        q = q.where(NutritionAssignment.pigeon_id == pigeon_id)
    if is_individual is not None:
        q = q.where(NutritionAssignment.is_individual == is_individual)
    result = await db.execute(q)
    return result.scalars().all()


@router.post("/nutrition/affectations/", response_model=List[NutritionAssignmentResponse], status_code=201)
async def create_affectations(data: NutritionAssignmentBulkCreate, db: AsyncSession = Depends(get_db)):
    """
    Crée une affectation de plan pour une liste de pigeons.
    Si un pigeon possède déjà une affectation, elle est supprimée avant la création
    de la nouvelle (règle : une affectation active par pigeon).
    """
    pigeon_ids = list(data.pigeon_ids)

    if pigeon_ids:
        # Supprimer toutes les affectations existantes pour ces pigeons
        existing_res = await db.execute(
            select(NutritionAssignment).where(
                NutritionAssignment.pigeon_id.in_(pigeon_ids)
            )
        )
        for existing in existing_res.scalars().all():
            await db.delete(existing)
        await db.flush()

    created = []
    for pid in pigeon_ids:
        obj = NutritionAssignment(
            pigeon_id=pid,
            plan_id=data.plan_id,
            date_debut=data.date_debut,
            date_fin=data.date_fin,
            is_individual=data.is_individual,
            groupe=data.groupe,
        )
        db.add(obj)
        created.append(obj)

    await db.commit()
    for obj in created:
        await db.refresh(obj)

    # Recharger avec les relations
    if not created:
        return []
    ids = [obj.id for obj in created]
    result = await db.execute(
        select(NutritionAssignment)
        .options(selectinload(NutritionAssignment.plan))
        .where(NutritionAssignment.id.in_(ids))
    )
    return result.scalars().all()


@router.get("/nutrition/affectations/calendrier", response_model=List[NutritionCalendarRow])
async def get_affectations_calendrier(
    semaine: str,  # format ISO : "2025-W22"
    db: AsyncSession = Depends(get_db),
):
    """
    Retourne le planning de la semaine ISO :
    - Une ligne par GROUPE pour les affectations de groupe
    - Une ligne par PIGEON pour les affectations individuelles
    """
    try:
        year_str, week_str = semaine.split("-W")
        week_start = date.fromisocalendar(int(year_str), int(week_str), 1)
    except (ValueError, AttributeError):
        raise HTTPException(status_code=400, detail="Format semaine invalide. Attendu: YYYY-Www")
    week_end = week_start + timedelta(days=6)

    day_names = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]

    # Mélanges (id → {name, description})
    mixes_res = await db.execute(select(FeedMix))
    mix_map = {m.id: {"name": m.name, "description": m.description} for m in mixes_res.scalars().all()}

    def resolve_plan_days(plan) -> dict:
        """Retourne {day: [CalendarMixEntry]} pour un plan."""
        result = {}
        for day in day_names:
            entries: List[CalendarMixEntry] = []
            day_json = getattr(plan, day, None)
            if day_json:
                try:
                    parsed = json.loads(day_json)
                    if isinstance(parsed, list):
                        for item in parsed:
                            mid = item.get("id") if isinstance(item, dict) else item
                            pct = item.get("pct") if isinstance(item, dict) else None
                            mix_info = mix_map.get(mid, {})
                            entries.append(CalendarMixEntry(
                                name=mix_info.get("name", f"Mél.#{mid}"),
                                pct=pct,
                                description=mix_info.get("description"),
                            ))
                    else:
                        entries = [CalendarMixEntry(name=str(day_json)[:60])]
                except (json.JSONDecodeError, TypeError, ValueError):
                    entries = [CalendarMixEntry(name=day_json[:60].rstrip())]
            result[day] = entries
        return result

    # Toutes les affectations actives sur la semaine (tous pigeons)
    aff_res = await db.execute(
        select(NutritionAssignment)
        .options(selectinload(NutritionAssignment.plan))
        .where(
            NutritionAssignment.date_debut <= week_end,
            or_(
                NutritionAssignment.date_fin == None,  # noqa: E711
                NutritionAssignment.date_fin >= week_start,
            ),
        )
    )
    all_aff = aff_res.scalars().all()

    rows = []
    seen_groups: set = set()
    seen_pigeons: set = set()

    # ── 1. Lignes GROUPE (is_individual=False) ─────────────────────────────────
    for aff in all_aff:
        if aff.is_individual or not aff.groupe or aff.groupe in seen_groups:
            continue
        seen_groups.add(aff.groupe)
        if not aff.plan:
            continue
        day_data = resolve_plan_days(aff.plan)
        row = NutritionCalendarRow(
            row_id=f"group_{aff.groupe}",
            label=aff.groupe.capitalize(),
            is_group=True,
            plan_id=aff.plan.id if aff.plan else None,
            plan_name=aff.plan.name if aff.plan else None,
            **day_data,
        )
        rows.append(row)

    # Trier les lignes groupe par label
    rows.sort(key=lambda r: r.label)

    # ── 2. Lignes PIGEON individuel (is_individual=True) ───────────────────────
    # Charger les pigeons concernés
    indiv_pigeon_ids = list({a.pigeon_id for a in all_aff if a.is_individual})
    if indiv_pigeon_ids:
        pig_res = await db.execute(
            select(Pigeon)
            .where(
                Pigeon.id.in_(indiv_pigeon_ids),
                Pigeon.statut.notin_([Statut.perdu, Statut.decede, Statut.ancetre]),
            )
            .order_by(Pigeon.matricule)
        )
        pigeons_by_id = {p.id: p for p in pig_res.scalars().all()}

        for aff in sorted(all_aff, key=lambda a: a.pigeon_id):
            if not aff.is_individual or aff.pigeon_id in seen_pigeons:
                continue
            seen_pigeons.add(aff.pigeon_id)
            if not aff.plan:
                continue
            pigeon = pigeons_by_id.get(aff.pigeon_id)
            if not pigeon:
                continue
            day_data = resolve_plan_days(aff.plan)
            row = NutritionCalendarRow(
                row_id=aff.pigeon_id,
                label=pigeon.matricule,
                sous_label=getattr(pigeon, "nom", None),
                is_group=False,
                plan_id=aff.plan.id if aff.plan else None,
                plan_name=aff.plan.name if aff.plan else None,
                **day_data,
            )
            rows.append(row)

    return rows


@router.delete("/nutrition/affectations/{affectation_id}", status_code=204)
async def delete_affectation(affectation_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(NutritionAssignment).where(NutritionAssignment.id == affectation_id)
    )
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Affectation non trouvée")
    await db.delete(obj)
    await db.commit()


# ── Suppléments ───────────────────────────────────────────────────────────────

@router.get("/supplements", response_model=List[SupplementResponse])
async def list_supplements(skip: int = 0, limit: int = 100, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Supplement).order_by(Supplement.name).offset(skip).limit(limit)
    )
    return result.scalars().all()


@router.post("/supplements", response_model=SupplementResponse, status_code=201)
async def create_supplement(data: SupplementCreate, db: AsyncSession = Depends(get_db)):
    obj = Supplement(**data.model_dump())
    db.add(obj)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.get("/supplements/{supplement_id}", response_model=SupplementResponse)
async def get_supplement(supplement_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Supplement).where(Supplement.id == supplement_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Supplément non trouvé")
    return obj


@router.put("/supplements/{supplement_id}", response_model=SupplementResponse)
async def update_supplement(supplement_id: int, data: SupplementUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Supplement).where(Supplement.id == supplement_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Supplément non trouvé")
    for key, value in data.model_dump(exclude_unset=True).items():
        setattr(obj, key, value)
    await db.commit()
    await db.refresh(obj)
    return obj


@router.delete("/supplements/{supplement_id}", status_code=204)
async def delete_supplement(supplement_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Supplement).where(Supplement.id == supplement_id))
    obj = result.scalar_one_or_none()
    if not obj:
        raise HTTPException(status_code=404, detail="Supplément non trouvé")
    await db.delete(obj)
    await db.commit()
