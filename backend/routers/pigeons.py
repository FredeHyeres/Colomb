from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from database import get_db
from models import Pigeon
from models.pigeon import Sexe, Statut
from models.sport import NutritionAssignment
from schemas import PigeonCreate, PigeonUpdate, PigeonResponse, PigeonDetail
from schemas.consanguinite import ConsanguiniteResponse
from schemas.pigeon import ParentAjout, ParentAjoutResponse
from services.consanguinite import CycleGenealogique, charger_genealogie
from typing import List
import reglages
import uuid
import os
import shutil
import csv
import io

router = APIRouter(prefix="/pigeons", tags=["Pigeons"])

UPLOAD_DIR = str(reglages.dossier_photos(reglages.settings))


async def _validate_parents(
    pere_id: str | None,
    mere_id: str | None,
    db: AsyncSession,
    pigeon_id: str | None = None,
) -> None:
    if pere_id:
        r = await db.execute(select(Pigeon).where(Pigeon.id == pere_id))
        pere = r.scalar_one_or_none()
        if not pere:
            raise HTTPException(status_code=400, detail="Père introuvable")
        if pere.sexe != Sexe.male:
            raise HTTPException(status_code=400, detail="Le père doit être un mâle")
    if mere_id:
        r = await db.execute(select(Pigeon).where(Pigeon.id == mere_id))
        mere = r.scalar_one_or_none()
        if not mere:
            raise HTTPException(status_code=400, detail="Mère introuvable")
        if mere.sexe != Sexe.femelle:
            raise HTTPException(status_code=400, detail="La mère doit être une femelle")

    # Garde-fou anti-boucle (règle G4) : un pigeon existant ne peut pas avoir
    # pour parent lui-même ni l'un de ses descendants.
    if pigeon_id and (pere_id or mere_id):
        genealogie = await charger_genealogie(db)
        for parent_id in (pere_id, mere_id):
            if not parent_id:
                continue
            if parent_id == pigeon_id:
                raise HTTPException(
                    status_code=400,
                    detail="Un pigeon ne peut pas être son propre parent",
                )
            if genealogie.est_ancetre(pigeon_id, parent_id):
                matricule = genealogie.matricules.get(parent_id, parent_id)
                raise HTTPException(
                    status_code=400,
                    detail=f"Boucle généalogique : {matricule} est un descendant de ce pigeon",
                )


@router.get("/", response_model=List[PigeonResponse])
async def get_pigeons(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pigeon)
        .options(selectinload(Pigeon.lignee))
        .order_by(Pigeon.date_creation.asc())
    )
    return result.scalars().all()


@router.post("/import/csv")
async def import_pigeons_csv(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    content = await file.read()
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("latin-1")

    reader = csv.DictReader(io.StringIO(text), delimiter=";")
    importes, erreurs = 0, []

    for i, row in enumerate(reader, start=2):
        matricule = (row.get("matricule") or "").strip()
        annee = (row.get("annee_naissance") or "").strip()
        sexe = (row.get("sexe") or "").strip().lower()

        if not matricule:
            erreurs.append(f"Ligne {i} : matricule manquant")
            continue
        if not annee or not annee.isdigit():
            erreurs.append(f"Ligne {i} ({matricule}) : année invalide")
            continue
        if sexe not in ("male", "femelle"):
            erreurs.append(f"Ligne {i} ({matricule}) : sexe invalide (male/femelle)")
            continue

        existing = await db.execute(select(Pigeon).where(Pigeon.matricule == matricule))
        if existing.scalar_one_or_none():
            erreurs.append(f"Ligne {i} ({matricule}) : matricule déjà existant, ignoré")
            continue

        statut_val = (row.get("statut") or "actif").strip()
        from models.pigeon import Statut, Sexe as SexeModel
        try:
            statut_enum = Statut(statut_val)
        except ValueError:
            statut_enum = Statut.actif

        db.add(Pigeon(
            matricule=matricule,
            annee_naissance=int(annee),
            sexe=SexeModel(sexe),
            couleur_plumage=(row.get("couleur_plumage") or "").strip() or None,
            statut=statut_enum,
            colombier_case=(row.get("colombier_case") or "").strip() or None,
            notes=(row.get("notes") or "").strip() or None,
        ))
        importes += 1

    await db.commit()
    return {"importes": importes, "erreurs": erreurs}


@router.get("/export/csv")
async def export_pigeons_csv(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pigeon)
        .options(selectinload(Pigeon.lignee))
        .order_by(Pigeon.annee_naissance.asc(), Pigeon.matricule.asc())
    )
    pigeons = result.scalars().all()

    output = io.StringIO()
    writer = csv.writer(output, delimiter=";")
    writer.writerow(["matricule", "annee_naissance", "sexe", "couleur_plumage",
                     "statut", "lignee", "colombier_case", "notes"])
    for p in pigeons:
        writer.writerow([
            p.matricule,
            p.annee_naissance,
            p.sexe.value if p.sexe else "",
            p.couleur_plumage or "",
            p.statut.value if p.statut else "",
            p.lignee.nom if p.lignee else "",
            p.colombier_case or "",
            (p.notes or "").replace("\n", " "),
        ])

    output.seek(0)
    return StreamingResponse(
        iter([output.getvalue()]),
        media_type="text/csv; charset=utf-8-sig",
        headers={"Content-Disposition": "attachment; filename=pigeons.csv"},
    )


@router.get("/{pigeon_id}", response_model=PigeonDetail)
async def get_pigeon(pigeon_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Pigeon)
        .options(
            selectinload(Pigeon.lignee),
            selectinload(Pigeon.pere),
            selectinload(Pigeon.mere),
            selectinload(Pigeon.performances),
            selectinload(Pigeon.sante)
        )
        .where(Pigeon.id == pigeon_id)
    )
    pigeon = result.scalar_one_or_none()
    if not pigeon:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")
    return pigeon


@router.post("/", response_model=PigeonResponse, status_code=201)
async def create_pigeon(pigeon: PigeonCreate, db: AsyncSession = Depends(get_db)):
    data = pigeon.model_dump()
    await _validate_parents(data.get("pere_id"), data.get("mere_id"), db)
    db_pigeon = Pigeon(**data)
    db.add(db_pigeon)
    await db.commit()
    await db.refresh(db_pigeon)
    return db_pigeon


@router.put("/{pigeon_id}", response_model=PigeonResponse)
async def update_pigeon(pigeon_id: str, pigeon: PigeonUpdate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pigeon).where(Pigeon.id == pigeon_id))
    db_pigeon = result.scalar_one_or_none()
    if not db_pigeon:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")
    data = pigeon.model_dump(exclude_unset=True)
    await _validate_parents(data.get("pere_id"), data.get("mere_id"), db, pigeon_id)
    for key, value in data.items():
        setattr(db_pigeon, key, value)
    await db.commit()
    await db.refresh(db_pigeon)
    return db_pigeon


@router.delete("/{pigeon_id}", status_code=204)
async def delete_pigeon(pigeon_id: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Pigeon).where(Pigeon.id == pigeon_id))
    db_pigeon = result.scalar_one_or_none()
    if not db_pigeon:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")

    aff_count = await db.execute(
        select(func.count()).where(NutritionAssignment.pigeon_id == pigeon_id)
    )
    if aff_count.scalar() > 0:
        raise HTTPException(
            status_code=409,
            detail="Ce pigeon possède des affectations nutritionnelles actives. Marquez-le comme « Perdu » pour le retirer du suivi tout en conservant l'historique.",
        )

    await db.delete(db_pigeon)
    await db.commit()


@router.post("/{pigeon_id}/photo", response_model=PigeonResponse)
async def upload_photo(
    pigeon_id: str,
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(Pigeon).where(Pigeon.id == pigeon_id))
    db_pigeon = result.scalar_one_or_none()
    if not db_pigeon:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")

    # Vérifier l'extension
    ext = os.path.splitext(file.filename)[1].lower()
    if ext not in [".jpg", ".jpeg", ".png", ".webp"]:
        raise HTTPException(status_code=400, detail="Format image non supporté")

    # Sauvegarder la photo
    filename = f"{pigeon_id}{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    with open(filepath, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)

    # Mettre à jour le chemin en base
    db_pigeon.photo = f"/uploads/{filename}"
    await db.commit()
    await db.refresh(db_pigeon)
    return db_pigeon

@router.get("/{pigeon_id}/consanguinite", response_model=ConsanguiniteResponse)
async def get_consanguinite(pigeon_id: str, db: AsyncSession = Depends(get_db)):
    """Coefficient de consanguinité (Wright) du pigeon, calculé à la volée sur
    toute l'ascendance connue, avec ancêtres communs et complétude."""
    genealogie = await charger_genealogie(db)
    if not genealogie.contient(pigeon_id):
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")
    try:
        analyse = genealogie.analyser_pigeon(pigeon_id)
    except CycleGenealogique as e:
        matricule = genealogie.matricules.get(e.pigeon_id, e.pigeon_id)
        raise HTTPException(
            status_code=409,
            detail=f"Boucle généalogique autour de {matricule} : corrigez son père ou sa mère",
        )
    return ConsanguiniteResponse.depuis_analyse(analyse)


@router.get("/{pigeon_id}/pedigree")
async def get_pedigree(pigeon_id: str, db: AsyncSession = Depends(get_db)):
    async def get_ancetre(pid: str, generation: int):
        if not pid or generation > 4:
            return None
        result = await db.execute(
            select(Pigeon).where(Pigeon.id == pid)
        )
        p = result.scalar_one_or_none()
        if not p:
            return None
        return {
            "id": p.id,
            "matricule": p.matricule,
            "sexe": p.sexe.value if p.sexe else None,
            "annee_naissance": p.annee_naissance,
            "couleur_plumage": p.couleur_plumage,
            "statut": p.statut.value if p.statut else None,
            "photo": p.photo,
            "lignee_id": p.lignee_id,
            "pere": await get_ancetre(p.pere_id, generation + 1),
            "mere": await get_ancetre(p.mere_id, generation + 1),
        }

    data = await get_ancetre(pigeon_id, 1)
    if not data:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")
    return data


# ===== AJOUT D'UN PARENT DEPUIS L'ARBRE (règle G14) =====

async def _pigeon_par_id(db: AsyncSession, pigeon_id: str):
    result = await db.execute(select(Pigeon).where(Pigeon.id == pigeon_id))
    return result.scalar_one_or_none()


async def _pigeon_par_matricule(db: AsyncSession, matricule: str):
    """Pigeon de ce matricule, sans tenir compte de la casse (correspondance exacte d'abord)."""
    result = await db.execute(
        select(Pigeon).where(func.lower(Pigeon.matricule) == matricule.lower())
    )
    trouves = result.scalars().all()
    exacts = [p for p in trouves if p.matricule == matricule]
    return (exacts or trouves or [None])[0]


def _controle_ajout_parent(enfant, role: str, existant, genealogie) -> None:
    """Refuse un ajout impossible. `existant` est le pigeon déjà enregistré sous
    ce matricule, ou None s'il faut le créer."""
    if getattr(enfant, f"{role}_id"):
        raise HTTPException(
            status_code=409,
            detail="Ce pigeon a déjà un père" if role == "pere" else "Ce pigeon a déjà une mère",
        )
    if existant is None:
        return
    if existant.id == enfant.id:
        raise HTTPException(status_code=400, detail="Un pigeon ne peut pas être son propre parent")
    if role == "pere" and existant.sexe != Sexe.male:
        raise HTTPException(status_code=400, detail=f"Le père doit être un mâle : {existant.matricule} est une femelle")
    if role == "mere" and existant.sexe != Sexe.femelle:
        raise HTTPException(status_code=400, detail=f"La mère doit être une femelle : {existant.matricule} est un mâle")
    if genealogie.est_ancetre(enfant.id, existant.id):
        raise HTTPException(
            status_code=400,
            detail=f"Boucle généalogique : {existant.matricule} est un descendant de ce pigeon",
        )


@router.post("/{pigeon_id}/parent", response_model=ParentAjoutResponse)
async def ajouter_parent(pigeon_id: str, body: ParentAjout, db: AsyncSession = Depends(get_db)):
    """Case « Inconnu » de l'arbre : relie comme père ou mère le pigeon de ce
    matricule, ou le crée au statut « ancêtre » (hors colombier) s'il n'existe
    pas. Création et lien sont enregistrés ensemble."""
    enfant = await _pigeon_par_id(db, pigeon_id)
    if not enfant:
        raise HTTPException(status_code=404, detail="Pigeon non trouvé")

    existant = await _pigeon_par_matricule(db, body.matricule)
    genealogie = await charger_genealogie(db) if existant else None
    _controle_ajout_parent(enfant, body.role, existant, genealogie)

    if existant:
        parent = existant
    else:
        if body.annee_naissance is None:
            raise HTTPException(status_code=422, detail="Année de naissance requise pour créer l'ancêtre")
        parent = Pigeon(
            id=str(uuid.uuid4()),
            matricule=body.matricule,
            annee_naissance=body.annee_naissance,
            sexe=Sexe.male if body.role == "pere" else Sexe.femelle,
            statut=Statut.ancetre,
        )
        db.add(parent)
        await db.flush()  # l'ancêtre existe avant que l'enfant ne pointe vers lui

    setattr(enfant, f"{body.role}_id", parent.id)
    await db.commit()
    await db.refresh(parent)
    return {"parent": parent, "cree": existant is None}
