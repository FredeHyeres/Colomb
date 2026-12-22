"""Suppressions refusées : réponse 409 qui dit ce qui bloque et quoi faire.

Aucune clé étrangère ne précise ON DELETE et rien n'est supprimé en cascade :
un élément encore utilisé ailleurs n'est pas supprimé. Sans ce contrôle, la
base refusait la suppression et l'API renvoyait une erreur 500 brute.

Le détail de la réponse est structuré pour que l'interface le traduise
(frontend/locales/*.json, clés error.suppression.*) :

    {"code": "suppression_impossible", "objet": "pigeon", "nom": "BE-22-001",
     "liens": [{"type": "couples", "nombre": 1}, ...], "conseil": "statut_pigeon",
     "message": "Impossible de supprimer le pigeon BE-22-001 : ..."}

« message » est le texte français, pour les autres clients de l'API.
"""
from fastapi import HTTPException
from sqlalchemy import func, select

from database import Base

# (table, colonne) qui référence l'élément -> type de lien affiché.
# Une référence absente de cette liste compte dans « autres » : une nouvelle
# table liée ne peut donc pas rétablir l'erreur 500.
TYPES = {
    ("pigeons", "pere_id"): "enfants",
    ("pigeons", "mere_id"): "enfants",
    ("couples", "male_id"): "couples",
    ("couples", "femelle_id"): "couples",
    ("concours_engagements", "pigeon_id"): "concours",
    ("performances", "pigeon_id"): "performances",
    ("sante", "pigeon_id"): "sante",
    ("nutrition_assignments", "pigeon_id"): "affectations",
    ("nutrition_assignments", "plan_id"): "affectations",
    ("pigeon_training_results", "pigeon_id"): "sport",
    ("sport_events", "pigeon_id"): "sport",
    ("ai_recommendations", "pigeon_id"): "sport",
    ("ai_snapshots", "pigeon_id"): "sport",
    ("concours_feedback", "pigeon_id"): "sport",
    ("nichees", "couple_id"): "nichees",
    ("nutrition_plans", "mix_id"): "plans",
}
ORDRE = ["enfants", "couples", "concours", "performances", "sante", "affectations",
         "sport", "nichees", "plans", "autres"]

# Textes français : identiques à frontend/locales/fr.json (vérifié par les tests).
PHRASES_FR = {
    "pigeon": "Impossible de supprimer le pigeon {nom} : il est encore utilisé ({liens}).",
    "couple": "Impossible de supprimer le couple {nom} : il est encore utilisé ({liens}).",
    "melange": "Impossible de supprimer le mélange « {nom} » : il est encore utilisé ({liens}).",
    "plan": "Impossible de supprimer le plan alimentaire « {nom} » : il est encore utilisé ({liens}).",
}
LIENS_FR = {
    "enfants": ("père ou mère de {count} pigeon", "père ou mère de {count} pigeons"),
    "couples": ("{count} couple", "{count} couples"),
    "concours": ("{count} engagement en concours", "{count} engagements en concours"),
    "performances": ("{count} performance", "{count} performances"),
    "sante": ("{count} événement santé", "{count} événements santé"),
    "affectations": ("{count} affectation nutritionnelle", "{count} affectations nutritionnelles"),
    "sport": ("{count} donnée du module Sport & IA", "{count} données du module Sport & IA"),
    "nichees": ("{count} nichée", "{count} nichées"),
    "plans": ("{count} plan alimentaire", "{count} plans alimentaires"),
    "autres": ("{count} autre élément", "{count} autres éléments"),
}
CONSEILS_FR = {
    "statut_pigeon": "Pour le retirer du suivi tout en conservant son historique, changez plutôt "
                     "son statut (par exemple « Perdu », « Retraité » ou « Décédé »).",
    "couple_nichees": "Supprimez d'abord ses nichées, ou dissolvez le couple : il restera dans l'historique.",
    "melange_plans": "Choisissez un autre mélange dans ces plans alimentaires, ou supprimez-les d'abord.",
    "plan_affectations": "Retirez d'abord ce plan des pigeons qui le suivent (onglet « Affectation »).",
}


async def compter_liens(db, table_cible: str, id_, ignorer=()) -> dict:
    """Nombre de lignes qui référencent l'élément, par type de lien.

    `ignorer` : (table, colonne) supprimées avec l'élément par l'application
    elle-même (ex. la composition d'un mélange)."""
    comptes = {}
    for table in Base.metadata.sorted_tables:
        for fk in table.foreign_keys:
            if fk.column.table.name != table_cible or (table.name, fk.parent.name) in ignorer:
                continue
            nombre = await db.scalar(select(func.count()).select_from(table).where(fk.parent == id_))
            if nombre:
                type_ = TYPES.get((table.name, fk.parent.name), "autres")
                comptes[type_] = comptes.get(type_, 0) + nombre
    return comptes


def message_fr(objet: str, nom: str, liens: list, conseil: str) -> str:
    textes = [LIENS_FR[l["type"]][0 if l["nombre"] == 1 else 1].format(count=l["nombre"]) for l in liens]
    return PHRASES_FR[objet].format(nom=nom, liens=", ".join(textes)) + " " + CONSEILS_FR[conseil]


def refuser_si_utilise(comptes: dict, objet: str, nom: str, conseil: str) -> None:
    """Lève une 409 structurée si l'élément est encore référencé."""
    if not comptes:
        return
    liens = [{"type": t, "nombre": comptes[t]} for t in ORDRE if t in comptes]
    raise HTTPException(status_code=409, detail={
        "code": "suppression_impossible",
        "objet": objet,
        "nom": nom,
        "liens": liens,
        "conseil": conseil,
        "message": message_fr(objet, nom, liens, conseil),
    })
