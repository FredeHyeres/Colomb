"""Manuel d'utilisation : une seule source, trois fichiers qui disent la même
chose.

MANUEL_UTILISATION.md est la source ; fabriquer_manuel.py en fabrique
MANUEL_UTILISATION.html et frontend/MANUEL_UTILISATION.html. Ce test refait
le HTML à partir du Markdown et échoue au moindre écart avec l'un des deux
fichiers (après une modification du Markdown : python fabriquer_manuel.py).

Sauté là où le dépôt complet manque (conteneur, dossier installé).
"""
import importlib.util
import re
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parents[2]
SCRIPT = RACINE / "fabriquer_manuel.py"
SOURCE = RACINE / "MANUEL_UTILISATION.md"
pytestmark = pytest.mark.skipif(not SCRIPT.is_file() or not SOURCE.is_file(),
                                reason="fabriquer_manuel.py ou le manuel absent (conteneur, dossier installé)")


def fabrique():
    spec = importlib.util.spec_from_file_location("fabriquer_manuel", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def lire(chemin):
    return chemin.read_text(encoding="utf-8").replace("\r\n", "\n")


@pytest.mark.parametrize("cible", ["MANUEL_UTILISATION.html", "frontend/MANUEL_UTILISATION.html"])
def test_html_fabrique_depuis_le_markdown(cible):
    chemin = RACINE / cible
    if not chemin.is_file():
        pytest.skip(f"{cible} absent")
    attendu = fabrique().fabriquer(lire(SOURCE))
    assert lire(chemin) == attendu, f"{cible} n'est pas à jour : lancer « python fabriquer_manuel.py »"


def test_version_du_manuel_celle_de_colomb():
    version = (RACINE / "backend" / "VERSION").read_text(encoding="utf-8").strip()
    majeure_mineure = ".".join(version.split(".")[:2])
    assert re.search(rf"^Version {re.escape(majeure_mineure)} — ", lire(SOURCE), re.M), majeure_mineure


def test_le_generateur_refuse_une_source_incoherente():
    module = fabrique()
    source = lire(SOURCE)
    erreurs = [
        source.replace('<a id="sante"></a>\n', ""),                     # chapitre sans ancre
        source.replace("(#pigeons)", "(#nexiste-pas)", 1),             # lien vers une ancre absente
        source.replace("7. [Santé](#sante)\n", ""),                    # chapitre absent du sommaire
        source.replace("> [!TIP]", "> [!NOTE]", 1),                    # encadré inconnu
    ]
    for incoherente in erreurs:
        assert incoherente != source
        with pytest.raises(module.ErreurManuel):
            module.fabriquer(incoherente)


def test_markdown_en_ligne():
    module = fabrique()
    assert module.en_ligne("**gras** et *italique* : `a < b`") == \
        "<strong>gras</strong> et <em>italique</em> : <code>a &lt; b</code>"
    assert module.en_ligne('<span class="badge badge-actif">Actif</span> & <script>') == \
        '<span class="badge badge-actif">Actif</span> &amp; &lt;script&gt;'
    assert module.en_ligne("[site](https://exemple.org) [ici](#pigeons)") == \
        '<a href="https://exemple.org" target="_blank" rel="noopener">site</a> <a href="#pigeons">ici</a>'
