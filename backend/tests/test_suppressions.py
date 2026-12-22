"""Suppression d'éléments utilisés ailleurs : même résultat sur SQLite et PostgreSQL.

Aucune clé étrangère du modèle ne précise ON DELETE : le résultat dépend des
relations SQLAlchemy et des contraintes de la base (désormais actives aussi
sous SQLite). Les comportements attendus ci-dessous sont ceux de main sur
PostgreSQL, relevés avant toute modification ; certains sont des erreurs
déjà présentes sur main (voir ERREURS_DEJA_SUR_MAIN), volontairement non
corrigées dans cette branche.
"""
import asyncio
import datetime

import pytest
from sqlalchemy import func, insert, select

import models  # noqa: F401
from database import Base

T = Base.metadata.tables
JOUR = datetime.date(2026, 4, 1)

# Supprimer ces éléments renvoie une erreur 500 (contrainte de la base), sur
# main comme dans cette branche. Rien n'est supprimé.
ERREURS_DEJA_SUR_MAIN = {
    "pigeon_avec_historique": "NOT NULL",   # performances.pigeon_id mis à NULL par l'ORM
    "pigeon_parent": "FOREIGN KEY",         # pere_id d'un jeune
    "pigeon_en_couple": "FOREIGN KEY",      # couples.male_id
    "pigeon_engage": "FOREIGN KEY",         # concours_engagements.pigeon_id
    "couple_avec_nichee": "NOT NULL",       # nichees.couple_id mis à NULL par l'ORM
    "melange_utilise": "FOREIGN KEY",       # nutrition_plans.mix_id
    "plan_utilise": "FOREIGN KEY",          # nutrition_assignments.plan_id
}


async def creer_donnees(moteur):
    ids = {}
    async with moteur.begin() as c:
        async def ajouter(table, **valeurs):
            r = await c.execute(insert(T[table]).values(**valeurs))
            return r.inserted_primary_key[0]

        def pigeon(id_, matricule, sexe="male", **autres):
            return ajouter("pigeons", id=id_, matricule=matricule, annee_naissance=2022,
                           sexe=sexe, **autres)

        await ajouter("lignees", id="L1", nom="Lignée à supprimer")
        await pigeon("PA", "BE-22-001")
        await ajouter("performances", pigeon_id="PA", date=JOUR, nom_concours="Bourges")
        await ajouter("sante", pigeon_id="PA", date=JOUR, type="vaccination")
        await pigeon("PB", "BE-22-002")
        await pigeon("PC", "BE-22-003", pere_id="PB")
        await pigeon("PM", "BE-22-004")
        await pigeon("PF", "BE-22-005", sexe="femelle")
        await ajouter("couples", id="C1", annee=2026, male_id="PM", femelle_id="PF")
        await ajouter("nichees", id="N1", couple_id="C1")
        await pigeon("PN", "BE-22-006")
        await pigeon("PE", "BE-22-007")
        await ajouter("concours", id="K1", nom="Orléans", date=JOUR)
        await ajouter("concours_engagements", id="E1", concours_id="K1", pigeon_id="PE",
                      categorie="yearlings")
        await pigeon("PL", "BE-22-008", lignee_id="L1")
        await pigeon("PL2", "BE-22-009", sexe="femelle", lignee_id="L1")

        i1 = await ajouter("feed_ingredients", name="Maïs (test)")
        i2 = await ajouter("feed_ingredients", name="Pois (test)")
        ids["M1"] = await ajouter("feed_mixes", name="Mélange à supprimer")
        for i in (i1, i2):
            await ajouter("feed_mix_ingredients", mix_id=ids["M1"], ingredient_id=i)
        ids["PL0"] = await ajouter("nutrition_plans", name="Plan avec mélange", mix_id=ids["M1"])
        ids["PL1"] = await ajouter("nutrition_plans", name="Plan affecté")
        ids["A1"] = await ajouter("nutrition_assignments", pigeon_id="PN", plan_id=ids["PL1"],
                                  date_debut=JOUR)
    return ids


async def lire(moteur, requete):
    async with moteur.connect() as c:
        return (await c.execute(requete)).all()


async def compter(moteur, table, **filtres):
    t = T[table]
    q = select(func.count()).select_from(t)
    for colonne, valeur in filtres.items():
        q = q.where(t.c[colonne] == valeur)
    async with moteur.connect() as c:
        return await c.scalar(q)


def nature(reponse):
    if reponse.status_code != 500:
        return None
    detail = str(reponse.json().get("detail", "")).lower()
    if "not null" in detail or "not-null" in detail:
        return "NOT NULL"
    if "foreign key" in detail:
        return "FOREIGN KEY"
    return detail[:120]


async def scenarios(client, moteur):
    """Exécute chaque suppression et relève l'état qui en résulte."""
    ids = await creer_donnees(moteur)
    p, m = T["pigeons"], T["nutrition_plans"]
    resultats = {}

    def supprimer(nom, url):
        r = client.delete(url)
        resultats[nom] = {"statut": r.status_code, "erreur": nature(r)}
        return resultats[nom]

    supprimer("pigeon_avec_historique", "/api/pigeons/PA").update(
        pigeon=await compter(moteur, "pigeons", id="PA"),
        performances=await compter(moteur, "performances", pigeon_id="PA"),
        sante=await compter(moteur, "sante", pigeon_id="PA"))
    supprimer("pigeon_parent", "/api/pigeons/PB").update(
        pigeon=await compter(moteur, "pigeons", id="PB"),
        pere_du_jeune=(await lire(moteur, select(p.c.pere_id).where(p.c.id == "PC")))[0][0])
    supprimer("pigeon_en_couple", "/api/pigeons/PM").update(
        pigeon=await compter(moteur, "pigeons", id="PM"),
        couple=await compter(moteur, "couples", id="C1"))
    supprimer("pigeon_avec_affectation", "/api/pigeons/PN").update(
        pigeon=await compter(moteur, "pigeons", id="PN"))
    supprimer("pigeon_engage", "/api/pigeons/PE").update(
        pigeon=await compter(moteur, "pigeons", id="PE"),
        engagements=await compter(moteur, "concours_engagements", pigeon_id="PE"))
    supprimer("couple_avec_nichee", "/api/couples/C1").update(
        couple=await compter(moteur, "couples", id="C1"),
        nichee=await compter(moteur, "nichees", couple_id="C1"))
    supprimer("lignee_utilisee", "/api/lignees/L1").update(
        lignee=await compter(moteur, "lignees", id="L1"),
        lignees_des_pigeons=sorted(str(v) for (v,) in await lire(
            moteur, select(p.c.lignee_id).where(p.c.id.in_(["PL", "PL2"])))))
    supprimer("melange_utilise", f"/api/sport/nutrition/mixes/{ids['M1']}").update(
        melange=await compter(moteur, "feed_mixes", id=ids["M1"]),
        ingredients_du_melange=await compter(moteur, "feed_mix_ingredients", mix_id=ids["M1"]),
        plan_garde_le_melange=(await lire(moteur, select(m.c.mix_id).where(m.c.id == ids["PL0"])))[0][0]
        == ids["M1"])
    supprimer("plan_utilise", f"/api/sport/nutrition/plans/{ids['PL1']}").update(
        plan=await compter(moteur, "nutrition_plans", id=ids["PL1"]),
        affectation=await compter(moteur, "nutrition_assignments", id=ids["A1"]))
    return resultats


ATTENDU = {
    "pigeon_avec_historique": {"statut": 500, "erreur": "NOT NULL", "pigeon": 1, "performances": 1, "sante": 1},
    "pigeon_parent": {"statut": 500, "erreur": "FOREIGN KEY", "pigeon": 1, "pere_du_jeune": "PB"},
    "pigeon_en_couple": {"statut": 500, "erreur": "FOREIGN KEY", "pigeon": 1, "couple": 1},
    "pigeon_avec_affectation": {"statut": 409, "erreur": None, "pigeon": 1},
    "pigeon_engage": {"statut": 500, "erreur": "FOREIGN KEY", "pigeon": 1, "engagements": 1},
    "couple_avec_nichee": {"statut": 500, "erreur": "NOT NULL", "couple": 1, "nichee": 1},
    "lignee_utilisee": {"statut": 204, "erreur": None, "lignee": 0, "lignees_des_pigeons": ["None", "None"]},
    "melange_utilise": {"statut": 500, "erreur": "FOREIGN KEY", "melange": 1, "ingredients_du_melange": 2,
                        "plan_garde_le_melange": True},
    "plan_utilise": {"statut": 500, "erreur": "FOREIGN KEY", "plan": 1, "affectation": 1},
}


def test_suppressions_identiques_sur_les_deux_bases(moteur_base, client_api):
    client = client_api(moteur_base, erreurs_en_reponse=True)
    resultats = asyncio.run(scenarios(client, moteur_base))
    assert resultats == ATTENDU
    assert {n: r["erreur"] for n, r in resultats.items() if r["statut"] == 500} == ERREURS_DEJA_SUR_MAIN


def test_suppression_simple_sans_dependance(moteur_base, client_api):
    """Contrôle : un élément sans dépendance se supprime normalement."""
    client = client_api(moteur_base, erreurs_en_reponse=True)

    async def creer():
        async with moteur_base.begin() as c:
            await c.execute(insert(T["pigeons"]).values(id="P0", matricule="BE-22-100",
                                                        annee_naissance=2022, sexe="male"))
    asyncio.run(creer())
    assert client.delete("/api/pigeons/P0").status_code == 204
    assert asyncio.run(compter(moteur_base, "pigeons", id="P0")) == 0
