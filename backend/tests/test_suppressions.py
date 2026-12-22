"""Suppression d'éléments utilisés ailleurs : même résultat sur SQLite et PostgreSQL.

Aucune clé étrangère du modèle ne précise ON DELETE et rien n'est supprimé en
cascade. Un élément encore utilisé n'est pas supprimé : l'API répond 409 avec
ce qui bloque et quoi faire (backend/suppressions.py), traduit par l'interface.

Sur main, sept de ces suppressions renvoyaient une erreur 500 brute
(CORRIGEES_DEPUIS_MAIN) ; rien n'était supprimé non plus.
"""
import asyncio
import datetime
import json
from pathlib import Path

import pytest
from sqlalchemy import func, insert, select

import models  # noqa: F401
import suppressions
from database import Base

T = Base.metadata.tables
JOUR = datetime.date(2026, 4, 1)

# Erreur 500 relevée sur main (contrainte de la base), devenue une 409.
CORRIGEES_DEPUIS_MAIN = {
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
        # Pigeon suivi seulement par le module Sport & IA.
        await pigeon("PS", "BE-22-010")
        seance = await ajouter("training_sessions", date=JOUR, session_type="loft")
        await ajouter("pigeon_training_results", session_id=seance, pigeon_id="PS")
        await ajouter("sport_events", pigeon_id="PS", event_type="blessure", event_date=JOUR)
        await ajouter("ai_recommendations", pigeon_id="PS")
        await ajouter("ai_snapshots", pigeon_id="PS", snapshot_date=JOUR)
        await ajouter("concours_feedback", pigeon_id="PS", concours_date=JOUR, outcome="bon")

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
    """500 : nature de l'erreur de base ; 409 : ce qui bloque et le conseil."""
    if reponse.status_code == 409:
        d = reponse.json()["detail"]
        assert d["code"] == "suppression_impossible" and d["message"].startswith("Impossible de supprimer")
        return {"liens": {l["type"]: l["nombre"] for l in d["liens"]}, "conseil": d["conseil"]}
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
    supprimer("pigeon_suivi_en_sport", "/api/pigeons/PS").update(
        pigeon=await compter(moteur, "pigeons", id="PS"),
        donnees_sport=sum([await compter(moteur, t, pigeon_id="PS") for t in (
            "pigeon_training_results", "sport_events", "ai_recommendations", "ai_snapshots",
            "concours_feedback")]))
    return resultats


STATUT = "statut_pigeon"
ATTENDU = {
    "pigeon_avec_historique": {"statut": 409, "pigeon": 1, "performances": 1, "sante": 1,
                               "erreur": {"liens": {"performances": 1, "sante": 1}, "conseil": STATUT}},
    "pigeon_parent": {"statut": 409, "pigeon": 1, "pere_du_jeune": "PB",
                      "erreur": {"liens": {"enfants": 1}, "conseil": STATUT}},
    "pigeon_en_couple": {"statut": 409, "pigeon": 1, "couple": 1,
                         "erreur": {"liens": {"couples": 1}, "conseil": STATUT}},
    "pigeon_avec_affectation": {"statut": 409, "pigeon": 1,
                                "erreur": {"liens": {"affectations": 1}, "conseil": STATUT}},
    "pigeon_engage": {"statut": 409, "pigeon": 1, "engagements": 1,
                      "erreur": {"liens": {"concours": 1}, "conseil": STATUT}},
    "couple_avec_nichee": {"statut": 409, "couple": 1, "nichee": 1,
                           "erreur": {"liens": {"nichees": 1}, "conseil": "couple_nichees"}},
    "lignee_utilisee": {"statut": 204, "erreur": None, "lignee": 0, "lignees_des_pigeons": ["None", "None"]},
    "melange_utilise": {"statut": 409, "melange": 1, "ingredients_du_melange": 2, "plan_garde_le_melange": True,
                        "erreur": {"liens": {"plans": 1}, "conseil": "melange_plans"}},
    "plan_utilise": {"statut": 409, "plan": 1, "affectation": 1,
                     "erreur": {"liens": {"affectations": 1}, "conseil": "plan_affectations"}},
    "pigeon_suivi_en_sport": {"statut": 409, "pigeon": 1, "donnees_sport": 5,
                              "erreur": {"liens": {"sport": 5}, "conseil": STATUT}},
}


def test_suppressions_identiques_sur_les_deux_bases(moteur_base, client_api):
    """Plus aucune erreur 500 : chaque élément utilisé est refusé (409) et rien
    n'est supprimé ; la lignée garde son comportement (ses pigeons la perdent)."""
    client = client_api(moteur_base, erreurs_en_reponse=True)
    resultats = asyncio.run(scenarios(client, moteur_base))
    assert resultats == ATTENDU
    assert set(CORRIGEES_DEPUIS_MAIN) <= {n for n, r in resultats.items() if r["statut"] == 409}


def test_message_dit_ce_qui_bloque_et_quoi_faire(moteur_sqlite, client_api):
    client = client_api(moteur_sqlite)
    asyncio.run(creer_donnees(moteur_sqlite))
    detail = client.delete("/api/pigeons/PA").json()["detail"]
    assert detail["nom"] == "BE-22-001" and detail["objet"] == "pigeon"
    assert detail["message"] == (
        "Impossible de supprimer le pigeon BE-22-001 : il est encore utilisé "
        "(1 performance, 1 événement santé). Pour le retirer du suivi tout en conservant "
        "son historique, changez plutôt son statut (par exemple « Perdu », « Retraité » ou « Décédé »).")
    detail = client.delete("/api/couples/C1").json()["detail"]
    assert detail["nom"] == "BE-22-004 × BE-22-005"
    assert detail["message"].startswith("Impossible de supprimer le couple BE-22-004 × BE-22-005 : "
                                        "il est encore utilisé (1 nichée). Supprimez d'abord ses nichées")


def test_toute_reference_a_un_type_de_lien():
    """Chaque clé étrangère vers un élément supprimable a un libellé précis
    (sinon elle serait comptée dans « autres éléments »)."""
    supprimables = {"pigeons", "couples", "feed_mixes", "nutrition_plans"}
    ignorees = {("feed_mix_ingredients", "mix_id")}   # composition du mélange, supprimée avec lui
    references = {(t.name, fk.parent.name) for t in Base.metadata.sorted_tables for fk in t.foreign_keys
                  if fk.column.table.name in supprimables} - ignorees
    assert references == set(suppressions.TYPES)


LOCALES = Path(__file__).resolve().parents[2] / "frontend" / "locales"


@pytest.mark.skipif(not LOCALES.is_dir(), reason="frontend absent (conteneur)")
@pytest.mark.parametrize("langue", ["fr", "nl", "en"])
def test_messages_traduits(langue):
    """Chaque objet, lien et conseil a son texte dans les trois langues ; le
    français de l'interface est celui de l'API."""
    textes = json.loads((LOCALES / f"{langue}.json").read_text(encoding="utf-8"))["error"]["suppression"]
    assert set(suppressions.PHRASES_FR) <= set(textes)
    assert set(textes["liens"]) == set(suppressions.ORDRE) == set(suppressions.LIENS_FR)
    assert set(textes["conseils"]) == set(suppressions.CONSEILS_FR)
    for objet in suppressions.PHRASES_FR:
        assert "{nom}" in textes[objet] and "{liens}" in textes[objet]
    for lien in textes["liens"].values():
        assert set(lien) == {"one", "other"} and all("{count}" in v for v in lien.values())
    if langue == "fr":
        assert {k: textes[k] for k in suppressions.PHRASES_FR} == suppressions.PHRASES_FR
        assert {k: (v["one"], v["other"]) for k, v in textes["liens"].items()} == suppressions.LIENS_FR
        assert textes["conseils"] == suppressions.CONSEILS_FR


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


@pytest.mark.skipif(not LOCALES.is_dir(), reason="frontend absent (conteneur)")
def test_le_module_sport_n_appelle_pas_les_fenetres_de_l_application_principale():
    """confirmDelete et confirmAction n'existent que dans js/app.js, que la page
    Sport ne charge pas : le bouton « supprimer le plan » ne faisait rien."""
    sport = LOCALES.parent / "sport"
    scripts = sport.joinpath("index.html").read_text(encoding="utf-8")
    assert "js/app.js" not in scripts.replace("sport-app.js", "")
    for fichier in sorted((sport / "js").glob("*.js")):
        texte = fichier.read_text(encoding="utf-8")
        assert "confirmDelete(" not in texte and "confirmAction(" not in texte, fichier.name
