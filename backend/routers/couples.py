from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional
from datetime import date as date_type
import uuid

from database import get_db
from suppressions import compter_liens, refuser_si_utilise
from models.couple import Couple
from models.nichee import Nichee
from models.pigeon import Pigeon, Sexe, Statut
from schemas.consanguinite import MatriceAccouplementResponse, SimulationCoupleResponse
from services.consanguinite import (
    CycleGenealogique,
    charger_genealogie,
    niveau_alerte,
)

router = APIRouter(tags=["Couples"])


# ── Schémas ───────────────────────────────────────────────────────────────────

class CoupleCreate(BaseModel):
    male_id: str
    femelle_id: str
    case_numero: Optional[str] = None
    annee: int
    notes: Optional[str] = None


class CoupleUpdate(BaseModel):
    case_numero: Optional[str] = None
    annee: Optional[int] = None
    notes: Optional[str] = None
    actif: Optional[bool] = None


class NicheeCreate(BaseModel):
    date_ponte: Optional[str] = None
    date_eclosion: Optional[str] = None
    nombre_oeufs: Optional[int] = 2
    notes: Optional[str] = None


# ── Sérialiseurs ──────────────────────────────────────────────────────────────

def _pigeon_dict(p):
    if not p:
        return None
    return {
        "id": p.id,
        "matricule": p.matricule,
        "couleur_plumage": p.couleur_plumage,
        "lignee_id": p.lignee_id,
        "statut": p.statut.value if p.statut else None,
        "sexe": p.sexe.value if p.sexe else None,
    }


def _nichee_dict(n):
    return {
        "id": n.id,
        "couple_id": n.couple_id,
        "date_ponte": n.date_ponte.isoformat() if n.date_ponte else None,
        "date_eclosion": n.date_eclosion.isoformat() if n.date_eclosion else None,
        "nombre_oeufs": n.nombre_oeufs,
        "notes": n.notes,
    }


def _prevision(genealogie, male_id, femelle_id):
    """Coefficient prévisionnel des jeunes d'une paire, ou erreur de boucle."""
    try:
        coefficient = genealogie.parente(male_id, femelle_id)
    except CycleGenealogique:
        return {"erreur": "boucle"}
    return {"coefficient": coefficient, "niveau": niveau_alerte(coefficient)}


def _consanguinite_jeunes(c, genealogie):
    """Coefficient prévisionnel des jeunes du couple (liste des couples)."""
    if not (genealogie.contient(c.male_id) and genealogie.contient(c.femelle_id)):
        return None
    return _prevision(genealogie, c.male_id, c.femelle_id)


def _cellule_matrice(genealogie, male_id, femelle_id, couple_id=None):
    """Case de la matrice d'accouplement : prévision, fiabilité du pedigree
    des jeunes et couple actif déjà formé par la paire."""
    cellule = _prevision(genealogie, male_id, femelle_id)
    if "erreur" not in cellule:
        cellule["fiable"] = genealogie.completude(male_id, femelle_id).fiable
    if couple_id:
        cellule["couple_id"] = couple_id
    return cellule


def _couple_dict(c, genealogie=None):
    d = {
        "id": c.id,
        "male_id": c.male_id,
        "femelle_id": c.femelle_id,
        "case_numero": c.case_numero,
        "annee": c.annee,
        "actif": c.actif,
        "notes": c.notes,
        "male": _pigeon_dict(c.male),
        "femelle": _pigeon_dict(c.femelle),
        "nichees": [_nichee_dict(n) for n in sorted(c.nichees, key=lambda n: n.date_ponte or date_type.min)],
        "nb_nichees": len(c.nichees),
    }
    if genealogie is not None:
        d["consanguinite"] = _consanguinite_jeunes(c, genealogie)
    return d


async def _load_couple(couple_id: str, db: AsyncSession):
    result = await db.execute(
        select(Couple)
        .options(
            selectinload(Couple.male),
            selectinload(Couple.femelle),
            selectinload(Couple.nichees),
        )
        .where(Couple.id == couple_id)
    )
    return result.scalar_one_or_none()


# ── Routes couples ────────────────────────────────────────────────────────────

@router.get("/couples/")
async def get_couples(
    actif: Optional[bool] = Query(None),
    db: AsyncSession = Depends(get_db),
):
    query = (
        select(Couple)
        .options(
            selectinload(Couple.male),
            selectinload(Couple.femelle),
            selectinload(Couple.nichees),
        )
        .order_by(Couple.annee.desc())
    )
    if actif is not None:
        query = query.where(Couple.actif == actif)
    result = await db.execute(query)
    couples = result.scalars().all()
    genealogie = await charger_genealogie(db)
    return [_couple_dict(c, genealogie) for c in couples]


# Déclarée avant /couples/{couple_id}, qui capterait sinon « simulation ».
@router.get("/couples/simulation", response_model=SimulationCoupleResponse)
async def simuler_couple(
    male_id: str = Query(...),
    femelle_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
):
    """Consanguinité prévisionnelle (Wright) des jeunes d'un couple envisagé,
    avec le lien direct entre les deux pigeons. Simple information : la
    création d'un couple n'est jamais bloquée."""
    genealogie = await charger_genealogie(db)
    if not genealogie.contient(male_id):
        raise HTTPException(status_code=404, detail="Mâle introuvable")
    if not genealogie.contient(femelle_id):
        raise HTTPException(status_code=404, detail="Femelle introuvable")
    try:
        analyse = genealogie.analyser_accouplement(male_id, femelle_id)
    except CycleGenealogique as e:
        matricule = genealogie.matricules.get(e.pigeon_id, e.pigeon_id)
        raise HTTPException(
            status_code=409,
            detail=f"Boucle généalogique autour de {matricule} : corrigez son père ou sa mère",
        )
    reponse = SimulationCoupleResponse.depuis_analyse(analyse)
    reponse.lien = genealogie.lien(male_id, femelle_id)
    return reponse


# Statuts exclus de la matrice d'accouplement (l'ancêtre est hors colombier).
STATUTS_HORS_MATRICE = (Statut.perdu, Statut.decede, Statut.ancetre)


def _pigeon_matrice(p):
    return {
        "id": p.id,
        "matricule": p.matricule,
        "statut": p.statut.value if p.statut else None,
        "couleur_plumage": p.couleur_plumage,
    }


async def _candidats_matrice(db: AsyncSession, reproducteurs: bool):
    """Mâles et femelles proposés dans la matrice, triés par matricule."""
    query = (
        select(Pigeon.id, Pigeon.matricule, Pigeon.sexe, Pigeon.statut, Pigeon.couleur_plumage)
        .where(or_(Pigeon.statut.is_(None), Pigeon.statut.notin_(STATUTS_HORS_MATRICE)))
        .order_by(Pigeon.matricule)
    )
    if reproducteurs:
        query = query.where(Pigeon.statut == Statut.reproducteur)
    pigeons = (await db.execute(query)).all()
    males = [p for p in pigeons if p.sexe == Sexe.male]
    femelles = [p for p in pigeons if p.sexe == Sexe.femelle]
    return males, femelles


async def _couples_actifs(db: AsyncSession):
    """(mâle, femelle) → id du couple actif formé par cette paire."""
    result = await db.execute(
        select(Couple.id, Couple.male_id, Couple.femelle_id).where(Couple.actif.is_(True))
    )
    return {(c.male_id, c.femelle_id): c.id for c in result.all()}


# Déclarée avant /couples/{couple_id}, qui capterait sinon « matrice ».
@router.get(
    "/couples/matrice",
    response_model=MatriceAccouplementResponse,
    response_model_exclude_none=True,
)
async def matrice_accouplement(
    reproducteurs: bool = Query(False, description="Reproducteurs seulement"),
    db: AsyncSession = Depends(get_db),
):
    """Consanguinité prévisionnelle des jeunes pour chaque paire mâle ×
    femelle (pigeons perdus et décédés exclus). Une seule lecture de la
    généalogie et une seule mémoïsation pour toutes les paires."""
    males, femelles = await _candidats_matrice(db, reproducteurs)
    couples_actifs = await _couples_actifs(db)
    genealogie = await charger_genealogie(db)
    return {
        "males": [_pigeon_matrice(m) for m in males],
        "femelles": [_pigeon_matrice(f) for f in femelles],
        "cellules": [
            [
                _cellule_matrice(genealogie, m.id, f.id, couples_actifs.get((m.id, f.id)))
                for f in femelles
            ]
            for m in males
        ],
    }


@router.get("/couples/{couple_id}")
async def get_couple(couple_id: str, db: AsyncSession = Depends(get_db)):
    couple = await _load_couple(couple_id, db)
    if not couple:
        raise HTTPException(status_code=404, detail="Couple non trouvé")
    return _couple_dict(couple)


@router.post("/couples/", status_code=201)
async def create_couple(body: CoupleCreate, db: AsyncSession = Depends(get_db)):
    # Validation mâle
    r = await db.execute(select(Pigeon).where(Pigeon.id == body.male_id))
    male = r.scalar_one_or_none()
    if not male:
        raise HTTPException(status_code=400, detail="Mâle introuvable")
    if male.sexe != Sexe.male:
        raise HTTPException(status_code=400, detail="Le mâle doit être un pigeon mâle")

    # Validation femelle
    r = await db.execute(select(Pigeon).where(Pigeon.id == body.femelle_id))
    femelle = r.scalar_one_or_none()
    if not femelle:
        raise HTTPException(status_code=400, detail="Femelle introuvable")
    if femelle.sexe != Sexe.femelle:
        raise HTTPException(status_code=400, detail="La femelle doit être un pigeon femelle")

    # Anti-doublon
    r = await db.execute(
        select(Couple).where(
            and_(
                Couple.male_id == body.male_id,
                Couple.femelle_id == body.femelle_id,
                Couple.annee == body.annee,
            )
        )
    )
    if r.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Ce couple existe déjà pour cette année")

    couple = Couple(
        id=str(uuid.uuid4()),
        male_id=body.male_id,
        femelle_id=body.femelle_id,
        case_numero=body.case_numero,
        annee=body.annee,
        notes=body.notes,
        actif=True,
    )
    db.add(couple)
    await db.commit()
    couple = await _load_couple(couple.id, db)
    return _couple_dict(couple)


@router.put("/couples/{couple_id}")
async def update_couple(couple_id: str, body: CoupleUpdate, db: AsyncSession = Depends(get_db)):
    couple = await _load_couple(couple_id, db)
    if not couple:
        raise HTTPException(status_code=404, detail="Couple non trouvé")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(couple, field, value)
    await db.commit()
    couple = await _load_couple(couple_id, db)
    return _couple_dict(couple)


@router.delete("/couples/{couple_id}", status_code=204)
async def delete_couple(couple_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Couple).where(Couple.id == couple_id))
    couple = result.scalar_one_or_none()
    if not couple:
        raise HTTPException(status_code=404, detail="Couple non trouvé")
    # Couple avec des nichées : 409, rien n'est supprimé.
    comptes = await compter_liens(db, "couples", couple_id)
    if comptes:
        male = await db.scalar(select(Pigeon.matricule).where(Pigeon.id == couple.male_id))
        femelle = await db.scalar(select(Pigeon.matricule).where(Pigeon.id == couple.femelle_id))
        refuser_si_utilise(comptes, "couple", f"{male} × {femelle}", "couple_nichees")
    await db.delete(couple)
    await db.commit()


@router.patch("/couples/{couple_id}/dissoudre")
async def dissoudre_couple(couple_id: str, db: AsyncSession = Depends(get_db)):
    couple = await _load_couple(couple_id, db)
    if not couple:
        raise HTTPException(status_code=404, detail="Couple non trouvé")
    couple.actif = False
    if couple.male:
        couple.male.statut = Statut.actif
    if couple.femelle:
        couple.femelle.statut = Statut.actif
    await db.commit()
    return {"message": "Couple dissous"}


# ── Routes nichées ────────────────────────────────────────────────────────────

@router.get("/couples/{couple_id}/nichees")
async def get_nichees(couple_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Nichee)
        .where(Nichee.couple_id == couple_id)
        # Nichées sans date de ponte en dernier, sur PostgreSQL comme sur SQLite.
        .order_by(Nichee.date_ponte.asc().nulls_last())
    )
    return [_nichee_dict(n) for n in result.scalars().all()]


@router.post("/couples/{couple_id}/nichees", status_code=201)
async def create_nichee(couple_id: str, body: NicheeCreate, db: AsyncSession = Depends(get_db)):
    r = await db.execute(select(Couple).where(Couple.id == couple_id))
    if not r.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Couple non trouvé")

    def parse(s):
        return date_type.fromisoformat(s) if s else None

    nichee = Nichee(
        id=str(uuid.uuid4()),
        couple_id=couple_id,
        date_ponte=parse(body.date_ponte),
        date_eclosion=parse(body.date_eclosion),
        nombre_oeufs=body.nombre_oeufs,
        notes=body.notes,
    )
    db.add(nichee)
    await db.commit()
    await db.refresh(nichee)
    return _nichee_dict(nichee)


@router.get("/nichees/{nichee_id}")
async def get_nichee(nichee_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Nichee).where(Nichee.id == nichee_id))
    nichee = result.scalar_one_or_none()
    if not nichee:
        raise HTTPException(status_code=404, detail="Nichée non trouvée")
    return _nichee_dict(nichee)


@router.put("/nichees/{nichee_id}")
async def update_nichee(nichee_id: str, body: NicheeCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Nichee).where(Nichee.id == nichee_id))
    nichee = result.scalar_one_or_none()
    if not nichee:
        raise HTTPException(status_code=404, detail="Nichée non trouvée")

    def parse(s):
        return date_type.fromisoformat(s) if s else None

    for field, value in body.model_dump(exclude_unset=True).items():
        if field in ('date_ponte', 'date_eclosion'):
            setattr(nichee, field, parse(value))
        else:
            setattr(nichee, field, value)

    await db.commit()
    await db.refresh(nichee)
    return _nichee_dict(nichee)


@router.delete("/nichees/{nichee_id}", status_code=204)
async def delete_nichee(nichee_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Nichee).where(Nichee.id == nichee_id))
    nichee = result.scalar_one_or_none()
    if not nichee:
        raise HTTPException(status_code=404, detail="Nichée non trouvée")
    await db.delete(nichee)
    await db.commit()
