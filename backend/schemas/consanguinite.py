from typing import List, Literal, Optional, Tuple

from pydantic import BaseModel


NiveauConsanguinite = Literal["faible", "moderee", "elevee", "tres_elevee"]


class AncetreCommunResponse(BaseModel):
    id: str
    matricule: Optional[str] = None
    contribution: float
    # (génération côté père, génération côté mère), comptées depuis le jeune
    chemins: List[Tuple[int, int]]


class CompletudeResponse(BaseModel):
    connus: int
    total: int
    pourcentage: float
    fiable: bool


class ConsanguiniteResponse(BaseModel):
    coefficient: float
    niveau: NiveauConsanguinite
    completude: CompletudeResponse
    ancetres_communs: List[AncetreCommunResponse]
    chemins_tronques: bool

    @classmethod
    def depuis_analyse(cls, analyse) -> "ConsanguiniteResponse":
        return cls(
            coefficient=analyse.coefficient,
            niveau=analyse.niveau,
            completude=CompletudeResponse(
                connus=analyse.completude.connus,
                total=analyse.completude.total,
                pourcentage=round(analyse.completude.pourcentage, 1),
                fiable=analyse.completude.fiable,
            ),
            ancetres_communs=[
                AncetreCommunResponse(
                    id=a.id,
                    matricule=a.matricule,
                    contribution=a.contribution,
                    chemins=a.chemins,
                )
                for a in analyse.ancetres_communs
            ],
            chemins_tronques=analyse.chemins_tronques,
        )


# Lien direct entre le mâle et la femelle d'un couple (cf. Genealogie.lien).
LienParente = Literal["pere_fille", "mere_fils", "ancetre", "freres", "demi_freres"]


class SimulationCoupleResponse(ConsanguiniteResponse):
    """Consanguinité prévisionnelle des jeunes d'un couple envisagé."""
    lien: Optional[LienParente] = None


# ── Matrice d'accouplement ────────────────────────────────────────────────────

class PigeonMatrice(BaseModel):
    id: str
    matricule: str
    statut: Optional[str] = None
    couleur_plumage: Optional[str] = None


class CelluleMatrice(BaseModel):
    """Jeunes d'une paire mâle × femelle. Sur une boucle généalogique, seul
    `erreur` est renseigné."""
    coefficient: Optional[float] = None
    niveau: Optional[NiveauConsanguinite] = None
    # Pedigree des jeunes connu à 50 % au moins (sinon F est probablement
    # sous-estimé).
    fiable: Optional[bool] = None
    # Couple actif déjà formé par cette paire.
    couple_id: Optional[str] = None
    erreur: Optional[Literal["boucle"]] = None


class MatriceAccouplementResponse(BaseModel):
    males: List[PigeonMatrice]
    femelles: List[PigeonMatrice]
    # cellules[i][j] : jeunes de males[i] × femelles[j]
    cellules: List[List[CelluleMatrice]]
