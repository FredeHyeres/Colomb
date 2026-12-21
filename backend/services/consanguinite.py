"""Consanguinité : coefficient de Wright, parenté et ancêtres communs.

Le calcul se fait entièrement en mémoire, sur le graphe id → (père, mère)
chargé en une seule requête par `charger_genealogie`. Le reste du module
ne dépend pas de la base, ce qui permet de le tester sans Docker.

Définitions
-----------
- Coefficient de parenté f(a, b) : probabilité qu'un gène tiré au hasard
  chez a et un gène tiré au hasard chez b soient identiques par descendance.
    f(a, a) = (1 + F(a)) / 2
    f(a, b) = ½ [f(a, père de b) + f(a, mère de b)], b étant le plus
              « récent » des deux (profondeur généalogique la plus grande).
- Coefficient de consanguinité F(x) = f(père de x, mère de x).
- Un ancêtre inconnu est traité comme non apparenté : F est un minimum.

Le total vient toujours du calcul récursif exact. La liste des ancêtres
communs (méthode des chemins de Wright, Σ (½)^(n1+n2+1) (1 + F_A)) ne sert
qu'à expliquer ce total ; elle est plafonnée pour rester rapide sur des
ascendances très profondes et très consanguines.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

# Seuils d'alerte, bornes basses incluses (cf. REGLES_METIER.md, G6).
SEUIL_MODEREE = 0.0625       # cousins germains
SEUIL_ELEVEE = 0.125         # demi-frère × demi-sœur, grand-père × petite-fille
SEUIL_TRES_ELEVEE = 0.25     # frère × sœur, père × fille
_EPSILON = 1e-12

# Indice de complétude : mesuré sur les 3 générations de l'arbre affiché
# (parents, grands-parents, arrière-grands-parents = 14 positions).
GENERATIONS_COMPLETUDE = 3
SEUIL_COMPLETUDE_FIABLE = 50.0   # en %, en dessous F est probablement sous-estimé

# Garde-fous de l'énumération des chemins de Wright (explication seulement).
MAX_CHEMINS_PAR_COTE = 20_000
MAX_PAIRES_DE_CHEMINS = 200_000


class CycleGenealogique(ValueError):
    """La généalogie contient une boucle : un pigeon est son propre ancêtre."""

    def __init__(self, pigeon_id: str):
        super().__init__(f"Boucle généalogique autour du pigeon {pigeon_id}")
        self.pigeon_id = pigeon_id


def niveau_alerte(coefficient: float) -> str:
    """Niveau d'alerte d'un coefficient : faible, moderee, elevee, tres_elevee."""
    if coefficient >= SEUIL_TRES_ELEVEE - _EPSILON:
        return "tres_elevee"
    if coefficient >= SEUIL_ELEVEE - _EPSILON:
        return "elevee"
    if coefficient >= SEUIL_MODEREE - _EPSILON:
        return "moderee"
    return "faible"


@dataclass
class AncetreCommun:
    id: str
    matricule: Optional[str]
    contribution: float
    # Une entrée par chemin : (génération côté père, génération côté mère),
    # comptées depuis le jeune (le père et la mère sont en génération 1).
    chemins: list[tuple[int, int]] = field(default_factory=list)


@dataclass
class Completude:
    connus: int
    total: int

    @property
    def pourcentage(self) -> float:
        return 100.0 * self.connus / self.total if self.total else 0.0

    @property
    def fiable(self) -> bool:
        return self.pourcentage >= SEUIL_COMPLETUDE_FIABLE


@dataclass
class AnalyseConsanguinite:
    coefficient: float
    niveau: str
    completude: Completude
    ancetres_communs: list[AncetreCommun]
    chemins_tronques: bool


class Genealogie:
    """Graphe des filiations, avec calculs mémoïsés.

    `parents` associe à chaque id de pigeon le couple (père, mère), chacun
    pouvant être None. Un parent absent du graphe est traité comme inconnu.
    """

    def __init__(
        self,
        parents: dict[str, tuple[Optional[str], Optional[str]]],
        matricules: Optional[dict[str, str]] = None,
    ):
        self._parents = {
            pid: (
                pere if pere in parents else None,
                mere if mere in parents else None,
            )
            for pid, (pere, mere) in parents.items()
        }
        self.matricules = matricules or {}
        self._profondeurs: dict[str, int] = {}
        self._memo_parente: dict[tuple[str, str], float] = {}
        self._memo_consanguinite: dict[str, float] = {}

    # ── Accès de base ─────────────────────────────────────────────────────

    def contient(self, pid: Optional[str]) -> bool:
        return pid in self._parents

    def parents(self, pid: Optional[str]) -> tuple[Optional[str], Optional[str]]:
        return self._parents.get(pid, (None, None))

    def est_ancetre(self, ancetre_id: str, pid: str) -> bool:
        """Vrai si `ancetre_id` figure dans l'ascendance de `pid` (lui exclu).

        Tolère un graphe qui contiendrait déjà une boucle.
        """
        vus: set[str] = set()
        a_visiter = [x for x in self.parents(pid) if x is not None]
        while a_visiter:
            courant = a_visiter.pop()
            if courant == ancetre_id:
                return True
            if courant in vus:
                continue
            vus.add(courant)
            a_visiter.extend(x for x in self.parents(courant) if x is not None)
        return False

    def lien(self, male: Optional[str], femelle: Optional[str]) -> Optional[str]:
        """Lien de parenté direct entre les deux pigeons d'un couple envisagé :
        « pere_fille », « mere_fils », « ancetre » (l'un figure plus haut dans
        l'ascendance de l'autre), « freres » (mêmes père et mère),
        « demi_freres » (un seul parent connu en commun), sinon None.
        """
        if not male or not femelle or male == femelle:
            return None
        parents_male, parents_femelle = self.parents(male), self.parents(femelle)
        if parents_femelle[0] == male:
            return "pere_fille"
        if parents_male[1] == femelle:
            return "mere_fils"
        if self.est_ancetre(male, femelle) or self.est_ancetre(femelle, male):
            return "ancetre"
        communs = {x for x in parents_male if x} & {x for x in parents_femelle if x}
        if len(communs) == 2:
            return "freres"
        if len(communs) == 1:
            return "demi_freres"
        return None

    # ── Profondeur généalogique (et détection des boucles) ────────────────

    def profondeur(self, pid: Optional[str]) -> int:
        """Profondeur = 0 pour un pigeon sans parent connu, sinon
        1 + profondeur du parent le plus profond. Un ancêtre a toujours une
        profondeur strictement inférieure à celle de ses descendants.

        Lève CycleGenealogique si l'ascendance de `pid` contient une boucle.
        Une boucle ailleurs dans le graphe ne gêne pas ce pigeon.
        """
        if pid is None or pid not in self._parents:
            return 0
        profondeurs = self._profondeurs
        if pid in profondeurs:
            return profondeurs[pid]

        en_cours: set[str] = set()   # pigeons sur le chemin de parcours courant
        pile: list[tuple[str, bool]] = [(pid, False)]
        while pile:
            courant, parents_traites = pile.pop()
            if parents_traites:
                connus = [x for x in self._parents[courant] if x is not None]
                profondeurs[courant] = 1 + max(profondeurs[x] for x in connus) if connus else 0
                en_cours.discard(courant)
                continue
            if courant in profondeurs:
                continue
            if courant in en_cours:
                raise CycleGenealogique(courant)
            en_cours.add(courant)
            pile.append((courant, True))
            for parent in self._parents[courant]:
                if parent is None or parent in profondeurs:
                    continue
                if parent in en_cours:
                    raise CycleGenealogique(parent)
                pile.append((parent, False))
        return profondeurs[pid]

    # ── Parenté et consanguinité (calcul exact) ───────────────────────────

    def parente(self, a: Optional[str], b: Optional[str]) -> float:
        """Coefficient de parenté f(a, b) ; 0 si l'un des deux est inconnu."""
        if a is None or b is None:
            return 0.0
        if a == b:
            return 0.5 * (1.0 + self.consanguinite(a))
        cle = (a, b) if a < b else (b, a)
        if cle in self._memo_parente:
            return self._memo_parente[cle]

        # On remonte toujours par le plus récent, qui ne peut pas être
        # un ancêtre de l'autre.
        if self.profondeur(a) > self.profondeur(b):
            a, b = b, a
        pere_b, mere_b = self.parents(b)
        valeur = 0.5 * (self.parente(a, pere_b) + self.parente(a, mere_b))
        self._memo_parente[cle] = valeur
        return valeur

    def consanguinite(self, pid: Optional[str]) -> float:
        """Coefficient de consanguinité F d'un pigeon existant."""
        if pid is None:
            return 0.0
        if pid in self._memo_consanguinite:
            return self._memo_consanguinite[pid]
        pere, mere = self.parents(pid)
        valeur = self.parente(pere, mere) if pere and mere else 0.0
        self._memo_consanguinite[pid] = valeur
        return valeur

    # ── Complétude ────────────────────────────────────────────────────────

    def completude(
        self,
        pere: Optional[str],
        mere: Optional[str],
        generations: int = GENERATIONS_COMPLETUDE,
    ) -> Completude:
        """Part des positions connues dans l'arbre d'un jeune de ce père et
        de cette mère, sur `generations` générations d'ascendants."""
        connus, total = 0, 0
        rang: list[Optional[str]] = [pere, mere]
        for _ in range(generations):
            total += len(rang)
            connus += sum(1 for x in rang if x is not None)
            suivant: list[Optional[str]] = []
            for x in rang:
                suivant.extend(self.parents(x) if x is not None else (None, None))
            rang = suivant
        return Completude(connus=connus, total=total)

    # ── Ancêtres communs (méthode des chemins de Wright) ──────────────────

    def _chemins_vers_ancetres(self, depart: str):
        """Pour chaque ancêtre A de `depart` (lui compris), la liste des
        chemins depart → A : (individus traversés, nombre de générations)."""
        chemins: dict[str, list[tuple[frozenset[str], int]]] = {}
        pile = [(depart, frozenset((depart,)), 0)]
        nb = 0
        while pile:
            nb += 1
            if nb > MAX_CHEMINS_PAR_COTE:
                return chemins, True
            pid, traverses, longueur = pile.pop()
            chemins.setdefault(pid, []).append((traverses, longueur))
            for parent in self.parents(pid):
                if parent is not None:
                    pile.append((parent, traverses | {parent}, longueur + 1))
        return chemins, False

    def ancetres_communs(
        self, pere: Optional[str], mere: Optional[str]
    ) -> tuple[list[AncetreCommun], bool]:
        """Ancêtres communs au père et à la mère, avec leur contribution au
        coefficient du jeune. Renvoie aussi un indicateur de troncature."""
        if pere is None or mere is None:
            return [], False
        # Garantit l'absence de boucle avant d'énumérer les chemins.
        self.profondeur(pere)
        self.profondeur(mere)
        chemins_pere, tronque_pere = self._chemins_vers_ancetres(pere)
        chemins_mere, tronque_mere = self._chemins_vers_ancetres(mere)
        tronque = tronque_pere or tronque_mere

        resultat: list[AncetreCommun] = []
        paires = 0
        for ancetre in chemins_pere.keys() & chemins_mere.keys():
            if paires > MAX_PAIRES_DE_CHEMINS:
                tronque = True
                break
            facteur = 1.0 + self.consanguinite(ancetre)
            commun = AncetreCommun(
                id=ancetre,
                matricule=self.matricules.get(ancetre),
                contribution=0.0,
            )
            for traverses_p, n1 in chemins_pere[ancetre]:
                if paires > MAX_PAIRES_DE_CHEMINS:
                    tronque = True
                    break
                for traverses_m, n2 in chemins_mere[ancetre]:
                    paires += 1
                    # Un chemin valide ne passe qu'une fois par chaque individu.
                    if traverses_p & traverses_m != {ancetre}:
                        continue
                    commun.contribution += 0.5 ** (n1 + n2 + 1) * facteur
                    commun.chemins.append((n1 + 1, n2 + 1))
            if commun.chemins:
                commun.chemins.sort()
                resultat.append(commun)

        resultat.sort(key=lambda c: (-c.contribution, c.matricule or c.id))
        return resultat, tronque

    # ── Analyses complètes ────────────────────────────────────────────────

    def analyser_accouplement(
        self, pere: Optional[str], mere: Optional[str]
    ) -> AnalyseConsanguinite:
        """Analyse d'un jeune (réel ou envisagé) issu de ce père et de cette mère."""
        coefficient = self.parente(pere, mere) if pere and mere else 0.0
        communs, tronque = self.ancetres_communs(pere, mere)
        return AnalyseConsanguinite(
            coefficient=coefficient,
            niveau=niveau_alerte(coefficient),
            completude=self.completude(pere, mere),
            ancetres_communs=communs,
            chemins_tronques=tronque,
        )

    def analyser_pigeon(self, pid: str) -> AnalyseConsanguinite:
        pere, mere = self.parents(pid)
        return self.analyser_accouplement(pere, mere)


async def charger_genealogie(db) -> Genealogie:
    """Charge toutes les filiations en une requête."""
    # Imports locaux : le reste du module reste utilisable sans base.
    from sqlalchemy import select
    from models.pigeon import Pigeon

    result = await db.execute(
        select(Pigeon.id, Pigeon.pere_id, Pigeon.mere_id, Pigeon.matricule)
    )
    lignes = result.all()
    return Genealogie(
        {ligne.id: (ligne.pere_id, ligne.mere_id) for ligne in lignes},
        {ligne.id: ligne.matricule for ligne in lignes},
    )
