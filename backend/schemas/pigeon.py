from pydantic import BaseModel, Field, StringConstraints
from typing import Annotated, Literal, Optional
from enum import Enum
from datetime import datetime


class SexeEnum(str, Enum):
    male = "male"
    femelle = "femelle"


class StatutEnum(str, Enum):
    actif = "actif"
    reproducteur = "reproducteur"
    concours = "concours"
    retraite = "retraite"
    perdu = "perdu"
    decede = "decede"
    ancetre = "ancetre"


class LigneeResponse(BaseModel):
    id: str
    nom: str
    origine: Optional[str] = None
    couleur_label: Optional[str] = None

    class Config:
        from_attributes = True


class PigeonBase(BaseModel):
    matricule: str
    annee_naissance: int
    sexe: SexeEnum
    couleur_plumage: Optional[str] = None
    statut: StatutEnum = StatutEnum.actif
    colombier_case: Optional[str] = None
    notes: Optional[str] = None
    lignee_id: Optional[str] = None
    pere_id: Optional[str] = None
    mere_id: Optional[str] = None


class PigeonCreate(PigeonBase):
    pass


class PigeonUpdate(PigeonBase):
    matricule: Optional[str] = None
    annee_naissance: Optional[int] = None
    sexe: Optional[SexeEnum] = None


class PigeonResponse(PigeonBase):
    id: str
    photo: Optional[str] = None
    date_creation: Optional[datetime] = None

    class Config:
        from_attributes = True


class PigeonDetail(PigeonResponse):
    lignee: Optional[LigneeResponse] = None
    pere: Optional[PigeonResponse] = None
    mere: Optional[PigeonResponse] = None

    class Config:
        from_attributes = True


class ParentAjout(BaseModel):
    """Parent ajouté depuis une case « Inconnu » de l'arbre (règle G14) : le
    pigeon de ce matricule est relié s'il existe, sinon il est créé au statut
    « ancêtre » (l'année est alors obligatoire)."""
    role: Literal["pere", "mere"]
    matricule: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
    annee_naissance: Optional[int] = Field(None, ge=1900, le=2100)


class ParentAjoutResponse(BaseModel):
    parent: PigeonResponse
    cree: bool
