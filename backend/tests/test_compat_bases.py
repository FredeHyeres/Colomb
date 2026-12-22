"""Mêmes résultats sur SQLite et PostgreSQL : dates avec fuseau, identifiants,
année des concours, nichées sans date, énumérations.

Lancés sur SQLite ; aussi sur PostgreSQL si COLOMB_TEST_PG_URL est défini
(voir conftest.py).
"""
import asyncio
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from models import Couple, FeedMix, Nichee, Pigeon, Sante
from models.pigeon import Sexe, Statut
from models.sante import TypeEvenement


def run(coro):
    return asyncio.run(coro)


async def ajouter(moteur, *objets):
    async with AsyncSession(moteur, expire_on_commit=False) as s:
        s.add_all(objets)
        await s.commit()
    return objets


def test_date_heure_relue_avec_fuseau_utc(moteur_base, client_api):
    heure_ete = timezone(timedelta(hours=2))
    ecrite = datetime(2026, 6, 1, 14, 30, 15, tzinfo=heure_ete)
    run(ajouter(moteur_base, Pigeon(matricule="BE-2026-1", annee_naissance=2026,
                                    sexe=Sexe.male, date_creation=ecrite)))

    async def relire():
        async with AsyncSession(moteur_base) as s:
            return (await s.execute(select(Pigeon.date_creation))).scalar_one()
    lue = run(relire())
    assert lue == ecrite                      # même instant
    assert lue.utcoffset() == timedelta(0)    # rendu en UTC

    # L'API renvoie l'heure avec son fuseau (sinon le navigateur la croit locale).
    reponse = client_api(moteur_base).get("/api/pigeons/").json()
    assert datetime.fromisoformat(reponse[0]["date_creation"]) == ecrite


def test_date_heure_par_defaut_avec_fuseau(moteur_base):
    run(ajouter(moteur_base, Pigeon(matricule="BE-2026-2", annee_naissance=2026, sexe=Sexe.male)))

    async def relire():
        async with AsyncSession(moteur_base) as s:
            return (await s.execute(select(Pigeon.date_creation))).scalar_one()
    lue = run(relire())
    assert lue.tzinfo is not None
    assert abs(datetime.now(timezone.utc) - lue) < timedelta(minutes=5)


def test_identifiant_supprime_jamais_reutilise(moteur_base):
    m1, m2, m3 = run(ajouter(moteur_base, FeedMix(name="m1"), FeedMix(name="m2"), FeedMix(name="m3")))

    async def supprimer_le_dernier():
        async with AsyncSession(moteur_base) as s:
            await s.execute(delete(FeedMix).where(FeedMix.id == m3.id))
            await s.commit()
    run(supprimer_le_dernier())
    (m4,) = run(ajouter(moteur_base, FeedMix(name="m4")))
    assert m4.id > m3.id


def test_filtre_par_annee_des_concours(moteur_base, client_api):
    client = client_api(moteur_base)
    for nom, jour in (("C 2025", "2025-06-01"), ("C 2026", "2026-05-10"), ("C fin 2026", "2026-12-31")):
        r = client.post("/api/concours/", json={"nom": nom, "date": jour, "distance_m": 150000})
        assert r.status_code == 201, r.text

    noms = lambda annee: sorted(c["nom"] for c in client.get(f"/api/concours/?annee={annee}").json())
    assert noms(2026) == ["C 2026", "C fin 2026"]
    assert noms(2025) == ["C 2025"]
    assert noms(2024) == []
    assert client.get("/api/concours/stats/as-pigeon?annee=2026").status_code == 200


def test_nichees_sans_date_de_ponte_en_dernier(moteur_base, client_api):
    male = Pigeon(id="m", matricule="M-1", annee_naissance=2022, sexe=Sexe.male)
    femelle = Pigeon(id="f", matricule="F-1", annee_naissance=2022, sexe=Sexe.femelle)
    run(ajouter(moteur_base, male, femelle))
    run(ajouter(moteur_base, Couple(id="c", male_id="m", femelle_id="f", annee=2026)))
    run(ajouter(moteur_base,
                Nichee(couple_id="c", date_ponte=None, notes="sans date"),
                Nichee(couple_id="c", date_ponte=date(2026, 4, 2), notes="avril"),
                Nichee(couple_id="c", date_ponte=date(2026, 3, 1), notes="mars")))

    nichees = client_api(moteur_base).get("/api/couples/c/nichees").json()
    assert [n["notes"] for n in nichees] == ["mars", "avril", "sans date"]


def test_enumerations_stockees_par_leur_nom(moteur_base):
    p = Pigeon(id="p", matricule="FR-1990-9", annee_naissance=1990, sexe=Sexe.femelle,
               statut=Statut.ancetre)
    run(ajouter(moteur_base, p))
    run(ajouter(moteur_base, Sante(pigeon_id="p", date=date(2026, 1, 10),
                                   type=TypeEvenement.visite_veterinaire)))

    async def relire():
        async with moteur_base.connect() as conn:
            brut = (await conn.execute(text(
                "SELECT CAST(s.type AS VARCHAR), CAST(p.statut AS VARCHAR) "
                "FROM sante s JOIN pigeons p ON p.id = s.pigeon_id"))).one()
        async with AsyncSession(moteur_base) as s:
            orm = (await s.execute(select(Sante.type, Pigeon.statut).join(Pigeon))).one()
        return tuple(brut), tuple(orm)
    brut, orm = run(relire())
    assert brut == ("visite_veterinaire", "ancetre")
    assert orm == (TypeEvenement.visite_veterinaire, Statut.ancetre)
