"""Les INSERT écrits en SQL brut doivent renseigner les colonnes à défaut Python.

Un `default=` SQLAlchemy n'est appliqué que par l'ORM : la base n'en sait rien.
Un INSERT écrit à la main qui omet la colonne y laisse donc NULL. Sur la démo,
cela faisait échouer GET /api/sport/nutrition/affectations/ (created_at NULL
refusé par le schéma de réponse) et marquait chaque pigeon de démo
« Titre de propriété manquant » à l'engagement en concours.

Le test lit les sources (seeds, scripts de migration…) sans toucher à la base.
Lancement depuis backend/ : python -m pytest

Les seeds de catalogue et de démo passent désormais par SQLAlchemy (seed_outils.py),
qui applique lui-même ces valeurs par défaut ; test_seeds.py le vérifie sur une
vraie base. Seul seed.py (ancienne démo, réservée à PostgreSQL) écrit encore du
SQL brut : c'est lui que l'analyse doit voir.
"""
import re
from pathlib import Path

import pytest

try:
    import models  # noqa: F401  (peuple Base.metadata avec tous les modèles)
    from database import Base
except Exception as exc:  # configuration de la base absente (hors Docker)
    pytest.skip(f"Modèles non importables hors Docker : {exc}", allow_module_level=True)

BACKEND = Path(__file__).resolve().parent.parent
# Les migrations Alembic décrivent des états passés du schéma : hors périmètre.
EXCLUS = {"tests", "alembic"}

# INSERT INTO [schema.]table (col1, col2, …) — la liste de colonnes est requise.
INSERT = re.compile(r'INSERT\s+INTO\s+([\w".]+)\s*\(([^)]*)\)', re.IGNORECASE)


def colonnes_a_defaut_python(table):
    """Colonnes dont la valeur par défaut n'existe que côté Python."""
    return {
        c.name for c in table.columns
        if c.default is not None and c.server_default is None
    }


def inserts_bruts():
    """(emplacement, table, colonnes listées) pour chaque INSERT brut du backend."""
    for chemin in sorted(BACKEND.rglob("*.py")):
        if EXCLUS & set(chemin.relative_to(BACKEND).parts):
            continue
        source = chemin.read_text(encoding="utf-8")
        for m in INSERT.finditer(source):
            table = m.group(1).replace('"', "").split(".")[-1]
            colonnes = {c.strip() for c in m.group(2).split(",")}
            ligne = source.count("\n", 0, m.start()) + 1
            yield f"{chemin.relative_to(BACKEND).as_posix()}:{ligne}", table, colonnes


def test_les_inserts_bruts_restants_sont_bien_analyses():
    # Garde-fou : si l'expression régulière ne voyait plus rien, le test
    # suivant passerait sans rien vérifier.
    if not (BACKEND / "seed.py").is_file():
        pytest.skip("seed.py n'est pas dans le dossier installé (script du dépôt seulement)")
    vus = {(emplacement.split(":")[0], table) for emplacement, table, _ in inserts_bruts()}
    assert ("seed.py", "nutrition_assignments") in vus
    assert ("seed.py", "pigeons") in vus


def test_aucun_insert_brut_n_omet_une_colonne_a_defaut_python():
    tables = Base.metadata.tables
    oublis = []
    for emplacement, table, colonnes in inserts_bruts():
        if table not in tables:
            continue
        manquantes = colonnes_a_defaut_python(tables[table]) - colonnes
        if manquantes:
            oublis.append(f"{emplacement} INSERT INTO {table} : {', '.join(sorted(manquantes))}")
    assert not oublis, (
        "Ces INSERT bruts laissent NULL des colonnes dont le défaut n'existe "
        "que côté ORM ; renseignez-les explicitement :\n  " + "\n  ".join(oublis)
    )
