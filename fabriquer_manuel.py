"""Fabrique le manuel HTML de Colomb à partir de sa seule source,
MANUEL_UTILISATION.md.

    python fabriquer_manuel.py             écrit les deux fichiers HTML
    python fabriquer_manuel.py --verifier  vérifie qu'ils sont à jour (code 1 sinon)

Les deux fichiers fabriqués sont identiques : MANUEL_UTILISATION.html (dépôt)
et frontend/MANUEL_UTILISATION.html (ouvert par « Aide » dans Colomb). On ne
les modifie jamais à la main : on modifie le Markdown, puis on relance ce
script. Un test (backend/tests/test_manuel.py) refait le HTML et échoue au
moindre écart.

Markdown accepté (celui que GitHub affiche aussi) :
- titres #, ##, ###, #### ; une ligne <a id="…"></a> juste avant un titre lui
  donne une ancre (data-sommaire="…" : libellé plus court dans le sommaire) ;
  les titres ## ancrés, et les ### ancrés numérotés (8.1, 10.2…), forment le
  sommaire de la colonne de gauche ; <!-- rubrique : … --> ouvre une rubrique
  du sommaire ;
- paragraphes (une ligne finie par \\ force un retour à la ligne), listes - et
  1. (un niveau d'imbrication), tableaux |…|, ligne --- ;
- encadrés > [!TIP], > [!WARNING], > [!CAUTION] (première ligne en gras seule :
  titre de l'encadré) ;
- en ligne : **gras**, *italique*, `code`, [lien](adresse), <adresse>, et les
  balises <span class="badge …">, <sup>, <b>, <br>, <kbd>.
La section « Table des matières » n'est pas reprise (le sommaire la remplace),
mais ses liens sont vérifiés ; la section ancrée « licence » est mise dans
l'encadré de fin. Python seul, sans dépendance.
"""
import html
import re
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent
SOURCE = RACINE / "MANUEL_UTILISATION.md"
CIBLES = (RACINE / "MANUEL_UTILISATION.html", RACINE / "frontend" / "MANUEL_UTILISATION.html")

ENCADRES = {"TIP": "tip", "WARNING": "warn", "CAUTION": "danger"}
BALISES_PERMISES = re.compile(r"</?(?:span|sup|sub|b|i|kbd|br)(?:\s[^<>]*)?/?>")


class ErreurManuel(ValueError):
    pass


# ── En ligne ────────────────────────────────────────────────────────────────

def en_ligne(texte: str) -> str:
    """Markdown en ligne → HTML (texte échappé, balises permises gardées)."""
    reserve = []

    def garder(fragment):
        reserve.append(fragment)
        return f"\x00{len(reserve) - 1}\x00"

    def code(m):
        return garder(f"<code>{html.escape(m.group(1), quote=False)}</code>")

    def lien(m):
        texte_lien, adresse = m.group(1), m.group(2)
        cible = ' target="_blank" rel="noopener"' if re.match(r"https?://", adresse) else ""
        return garder(f'<a href="{html.escape(adresse)}"{cible}>{en_ligne(texte_lien)}</a>')

    def lien_auto(m):
        adresse = m.group(1)
        visible = re.sub(r"^https?://(www\.)?", "", adresse)
        return garder(f'<a href="{html.escape(adresse)}" target="_blank" rel="noopener">'
                      f'{html.escape(visible, quote=False)}</a>')

    if "\x00" in texte:
        raise ErreurManuel("caractère nul dans le manuel")
    texte = re.sub(r"`([^`]+)`", code, texte)
    texte = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lien, texte)
    texte = re.sub(r"<(https?://[^>\s]+)>", lien_auto, texte)
    texte = BALISES_PERMISES.sub(lambda m: garder(m.group(0)), texte)
    texte = html.escape(texte, quote=False)
    texte = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", texte)
    texte = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", texte)
    while re.search(r"\x00\d+\x00", texte):
        texte = re.sub(r"\x00(\d+)\x00", lambda m: reserve[int(m.group(1))], texte)
    return texte


def lignes_en_ligne(lignes) -> str:
    """Lignes d'un même bloc : retour à la ligne forcé par un \\ final."""
    morceaux = []
    for i, ligne in enumerate(lignes):
        ligne = ligne.strip()
        force = ligne.endswith("\\") and i < len(lignes) - 1
        if force:
            ligne = ligne[:-1].rstrip()
        morceaux.append(en_ligne(ligne) + ("<br>" if force else ""))
    resultat = morceaux[0] if morceaux else ""
    for precedent, morceau in zip(morceaux, morceaux[1:]):
        resultat += ("" if precedent.endswith("<br>") else " ") + morceau
    return resultat


# ── Blocs ───────────────────────────────────────────────────────────────────

ANCRE = re.compile(r'^<a id="([a-z0-9-]+)"(?: data-sommaire="([^"]+)")?></a>$')
RUBRIQUE = re.compile(r"^<!-- rubrique : (.+) -->$")
TITRE = re.compile(r"^(#{2,4}) (.+)$")
PUCE = re.compile(r"^( *)(?:[-*]|(\d+)\.) (.*)$")


def est_debut_de_bloc(ligne: str) -> bool:
    return bool(not ligne.strip() or TITRE.match(ligne) or ANCRE.match(ligne) or RUBRIQUE.match(ligne)
                or ligne.startswith(("|", ">", "<!--")) or ligne.strip() == "---" or PUCE.match(ligne))


def liste(lignes, i, retrait=0):
    """Liste à partir de lignes[i] ; renvoie (html, indice suivant)."""
    premiere = PUCE.match(lignes[i])
    balise = "ol" if premiere.group(2) else "ul"
    elements = []
    while i < len(lignes):
        m = PUCE.match(lignes[i])
        if not m or len(m.group(1)) < retrait:
            break
        if len(m.group(1)) > retrait:
            sous_liste, i = liste(lignes, i, len(m.group(1)))
            if not elements:
                raise ErreurManuel(f"liste imbriquée sans élément parent : {lignes[i - 1]!r}")
            elements[-1][1].append(sous_liste)
            continue
        texte = [m.group(3)]
        i += 1
        while i < len(lignes) and lignes[i].startswith("  ") and lignes[i].strip() and not PUCE.match(lignes[i]):
            texte.append(lignes[i])
            i += 1
        elements.append((texte, []))
    morceaux = [f"<{balise}>"]
    for texte, sous in elements:
        morceaux.append(f"  <li>{lignes_en_ligne(texte)}" + "".join("\n" + decaler(s, 4) for s in sous)
                        + ("\n  </li>" if sous else "</li>"))
    morceaux.append(f"</{balise}>")
    return "\n".join(morceaux), i


def decaler(bloc: str, espaces: int) -> str:
    return "\n".join((" " * espaces + ligne) if ligne else ligne for ligne in bloc.split("\n"))


def cellules(ligne: str):
    ligne = ligne.strip()
    if not (ligne.startswith("|") and ligne.endswith("|")):
        raise ErreurManuel(f"ligne de tableau mal formée : {ligne!r}")
    return [c.strip() for c in ligne[1:-1].split("|")]


def tableau(lignes):
    entete, separation, *corps = lignes
    if not all(re.fullmatch(r":?-{3,}:?", c) for c in cellules(separation)):
        raise ErreurManuel(f"séparation de tableau attendue : {separation!r}")
    colonnes = cellules(entete)
    morceaux = ["<table>", "  <thead><tr>" + "".join(f"<th>{en_ligne(c)}</th>" for c in colonnes) + "</tr></thead>",
                "  <tbody>"]
    for ligne in corps:
        valeurs = cellules(ligne)
        if len(valeurs) != len(colonnes):
            raise ErreurManuel(f"{len(valeurs)} colonnes au lieu de {len(colonnes)} : {ligne!r}")
        morceaux.append("    <tr>" + "".join(f"<td>{en_ligne(c)}</td>" for c in valeurs) + "</tr>")
    morceaux += ["  </tbody>", "</table>"]
    return "\n".join(morceaux)


def encadre(lignes):
    contenu = [ligne[1:].strip() if ligne.startswith(">") else ligne for ligne in lignes]
    m = re.fullmatch(r"\[!([A-Z]+)\]", contenu[0])
    if not m or m.group(1) not in ENCADRES:
        raise ErreurManuel(f"encadré attendu (> [!TIP], > [!WARNING] ou > [!CAUTION]) : {lignes[0]!r}")
    contenu = [c for c in contenu[1:] if c]
    titre = ""
    if contenu and re.fullmatch(r"\*\*[^*]+\*\*", contenu[0]):
        titre = f"<strong>{en_ligne(contenu[0][2:-2])}</strong>"
        contenu = contenu[1:]
    return f'<div class="info-box {ENCADRES[m.group(1)]}">{titre}{lignes_en_ligne(contenu)}</div>'


def blocs(lignes):
    """Découpe le corps du manuel ; renvoie une liste de (type, données)."""
    resultat = []
    i = 0
    while i < len(lignes):
        ligne = lignes[i]
        if not ligne.strip():
            i += 1
        elif m := RUBRIQUE.match(ligne):
            resultat.append(("rubrique", m.group(1)))
            i += 1
        elif m := ANCRE.match(ligne):
            if i + 1 >= len(lignes) or not TITRE.match(lignes[i + 1]):
                raise ErreurManuel(f"une ancre doit précéder un titre : {ligne!r}")
            resultat.append(("ancre", (m.group(1), m.group(2))))
            i += 1
        elif m := TITRE.match(ligne):
            resultat.append(("titre", (len(m.group(1)), m.group(2))))
            i += 1
        elif ligne.strip() == "---":
            resultat.append(("hr", None))
            i += 1
        elif ligne.startswith("<!--"):
            while not lignes[i].rstrip().endswith("-->"):
                i += 1
            i += 1
        elif ligne.startswith("|"):
            debut = i
            while i < len(lignes) and lignes[i].startswith("|"):
                i += 1
            resultat.append(("html", tableau(lignes[debut:i])))
        elif ligne.startswith(">"):
            debut = i
            while i < len(lignes) and lignes[i].startswith(">"):
                i += 1
            resultat.append(("html", encadre(lignes[debut:i])))
        elif PUCE.match(ligne):
            if PUCE.match(ligne).group(1):
                raise ErreurManuel(f"liste en retrait sans liste parente : {ligne!r}")
            bloc, i = liste(lignes, i)
            resultat.append(("html", bloc))
        else:
            debut = i
            i += 1
            while i < len(lignes) and not est_debut_de_bloc(lignes[i]):
                i += 1
            resultat.append(("html", f"<p>{lignes_en_ligne(lignes[debut:i])}</p>"))
    return resultat


# ── Document ────────────────────────────────────────────────────────────────

def lire_entete(lignes):
    """Titre, sous-titre, version, date, développeur, adresse : tout ce qui
    précède la première ligne ---."""
    fin = lignes.index("---")
    entete = "\n".join(lignes[:fin])
    motifs = {
        "titre": r"\A# (.+)$",
        "sous_titre": r"^\*\*([^*]+)\*\*\\?$",
        "version": r"^Version (\d+\.\d+) — (.+)$",
        "developpeur": r"^\*\*Développeur :\*\* (.+?) — \[([^\]]+)\]\(mailto:([^)]+)\)$",
    }
    trouve = {}
    for nom, motif in motifs.items():
        m = re.search(motif, entete, re.M)
        if not m:
            raise ErreurManuel(f"en-tête du manuel : {nom} introuvable")
        trouve[nom] = m.groups()
    if trouve["developpeur"][1] != trouve["developpeur"][2]:
        raise ErreurManuel("en-tête du manuel : l'adresse affichée diffère de l'adresse du lien")
    return trouve, lignes[fin + 1:]


def sans_table_des_matieres(lignes):
    """Retire la section « Table des matières » ; renvoie (lignes, liens)."""
    try:
        debut = lignes.index("## Table des matières")
    except ValueError:
        raise ErreurManuel("section « ## Table des matières » introuvable") from None
    fin = debut + 1
    while fin < len(lignes) and not (lignes[fin].startswith("## ") or ANCRE.match(lignes[fin])
                                     or RUBRIQUE.match(lignes[fin])):
        fin += 1
    liens = re.findall(r"\]\(#([^)]+)\)", "\n".join(lignes[debut:fin]))
    return lignes[:debut] + lignes[fin:], liens


def texte_sommaire(titre: str) -> str:
    return re.sub(r"\s*\([^()]*\)$", "", titre)   # sans l'icône finale entre parenthèses


def fabriquer(source: str) -> str:
    """HTML complet du manuel, à partir du texte Markdown."""
    lignes = source.replace("\r\n", "\n").split("\n")
    entete, corps = lire_entete(lignes)
    corps, liens_sommaire = sans_table_des_matieres(corps)
    elements = blocs(corps)

    ancres, ancres_h2 = [], []
    sommaire, contenu = [], []
    rubrique = None
    ancre = None
    dans_licence = False
    for genre, donnees in elements:
        if genre == "rubrique":
            rubrique = donnees
        elif genre == "ancre":
            ancre = donnees
        elif genre == "titre":
            niveau, titre = donnees
            if ancre:
                identifiant, court = ancre
                ancres.append(identifiant)
                if niveau == 2:
                    ancres_h2.append(identifiant)
                if identifiant == "licence":
                    contenu.append(f'<span class="anchor" id="{identifiant}"></span>')
                    contenu.append('<div class="licence-box">')
                    dans_licence = True
                else:
                    contenu.append(f'<span class="anchor" id="{identifiant}"></span>')
                visible = court or texte_sommaire(titre)
                if niveau == 2 or (niveau == 3 and re.match(r"\d+\.\d+ ", titre)):
                    if rubrique:
                        if sommaire:
                            sommaire.append("")
                        sommaire.append(f'<a href="#{identifiant}" class="section-title">{en_ligne(rubrique)}</a>')
                        rubrique = None
                    classe = ' class="sub"' if niveau == 3 else ""
                    sommaire.append(f'<a href="#{identifiant}"{classe}>{en_ligne(visible)}</a>')
                ancre = None
            elif niveau == 2:
                raise ErreurManuel(f"titre ## sans ancre : {titre!r}")
            contenu.append(f"<h{niveau}>{en_ligne(titre)}</h{niveau}>")
        elif genre == "hr":
            contenu.append("<hr>")
        else:
            contenu.append(donnees)
    if dans_licence:
        contenu.append("</div>")
    if "licence" not in ancres:
        raise ErreurManuel("section ancrée « licence » introuvable")

    # Liens internes : tous vers une ancre qui existe ; table des matières
    # complète (chaque titre ## y figure, dans l'ordre).
    for cible in re.findall(r'href="#([^"]*)"', "\n".join(contenu)):
        if cible not in ancres:
            raise ErreurManuel(f"lien vers une ancre absente : #{cible}")
    for cible in liens_sommaire:
        if cible not in ancres:
            raise ErreurManuel(f"table des matières : ancre absente #{cible}")
    attendus = [a for a in ancres_h2 if a != "licence"]
    if [a for a in liens_sommaire if a in attendus] != attendus:
        raise ErreurManuel(f"table des matières : chapitres attendus dans cet ordre : {attendus}")

    titre_page = entete["titre"][0]
    version, date = entete["version"]
    developpeur, adresse, _ = entete["developpeur"]
    titre_court = re.sub(r"^\W+\s*", "", titre_page)
    corps_html = "\n\n".join(decaler(bloc, 2) for bloc in contenu)
    sommaire_html = "\n".join(decaler(lien, 4) if lien else "" for lien in sommaire)
    return MODELE.format(
        titre_court=html.escape(titre_court, quote=False),
        titre=en_ligne(titre_page),
        sous_titre=en_ligne(entete["sous_titre"][0]),
        version=html.escape(version), date=html.escape(date, quote=False),
        developpeur=html.escape(developpeur, quote=False),
        adresse=html.escape(adresse),
        sommaire=sommaire_html,
        contenu=corps_html,
    )


MODELE = """<!DOCTYPE html>
<!-- Fichier fabriqué par fabriquer_manuel.py à partir de MANUEL_UTILISATION.md :
     ne pas le modifier à la main. -->
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{titre_court}</title>
  <style>
    :root {{
      --accent: #2980B9;
      --accent-dark: #1a5276;
      --bg: #f4f6f9;
      --bg-sidebar: #1e2a38;
      --text: #2c3e50;
      --text-light: #7f8c8d;
      --border: #dce1e7;
      --success: #27ae60;
      --warning: #e67e22;
      --danger: #e74c3c;
      --sidebar-width: 270px;
    }}

    * {{ box-sizing: border-box; margin: 0; padding: 0; }}

    body {{
      font-family: 'Segoe UI', Arial, sans-serif;
      font-size: 15px;
      color: var(--text);
      background: var(--bg);
      display: flex;
    }}

    /* ── SIDEBAR ── */
    #sidebar {{
      width: var(--sidebar-width);
      background: var(--bg-sidebar);
      color: #ecf0f1;
      height: 100vh;
      position: fixed;
      top: 0; left: 0;
      overflow-y: auto;
      padding-bottom: 32px;
    }}

    #sidebar-logo {{
      padding: 24px 20px 16px;
      font-size: 1.2rem;
      font-weight: 700;
      border-bottom: 1px solid rgba(255,255,255,0.08);
      display: flex;
      align-items: center;
      gap: 10px;
    }}

    #sidebar-logo .version {{
      font-size: 0.75rem;
      font-weight: 400;
      color: #95a5a6;
      margin-left: auto;
    }}

    #sidebar nav a {{
      display: block;
      padding: 9px 20px;
      color: #bdc3c9;
      text-decoration: none;
      font-size: 0.82rem;
      line-height: 1.4;
      border-left: 3px solid transparent;
      transition: background 0.15s, color 0.15s, border-color 0.15s;
    }}

    #sidebar nav a:hover {{
      background: rgba(255,255,255,0.07);
      color: #fff;
      border-left-color: var(--accent);
    }}

    #sidebar nav a.section-title {{
      font-size: 0.7rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #7f8c8d;
      padding-top: 18px;
      pointer-events: none;
      cursor: default;
    }}

    #sidebar nav a.sub {{
      padding-left: 34px;
      font-size: 0.78rem;
    }}

    /* ── CONTENU ── */
    #main {{
      margin-left: var(--sidebar-width);
      padding: 40px 60px 80px 60px;
      max-width: 960px;
      width: 100%;
    }}

    /* ── HEADER ── */
    .doc-header {{
      background: linear-gradient(135deg, var(--bg-sidebar) 0%, var(--accent-dark) 100%);
      color: #fff;
      border-radius: 14px;
      padding: 36px 40px;
      margin-bottom: 40px;
      box-shadow: 0 4px 20px rgba(0,0,0,0.15);
    }}

    .doc-header h1 {{
      font-size: 2rem;
      font-weight: 700;
      margin-bottom: 6px;
    }}

    .doc-header .subtitle {{
      font-size: 1.05rem;
      opacity: 0.85;
      margin-bottom: 16px;
    }}

    .doc-header .meta {{
      display: flex;
      gap: 24px;
      flex-wrap: wrap;
      font-size: 0.85rem;
      opacity: 0.75;
    }}

    .doc-header .meta span {{ display: flex; align-items: center; gap: 6px; }}

    /* ── TITRES ── */
    h2 {{
      font-size: 1.45rem;
      color: var(--accent-dark);
      border-bottom: 2px solid var(--accent);
      padding-bottom: 8px;
      margin: 48px 0 20px;
    }}

    h3 {{
      font-size: 1.1rem;
      color: var(--text);
      margin: 30px 0 12px;
      padding-left: 10px;
      border-left: 4px solid var(--accent);
    }}

    h4 {{
      font-size: 0.95rem;
      font-weight: 700;
      color: var(--text);
      margin: 22px 0 10px;
      background: var(--bg);
      padding: 8px 12px;
      border-radius: 6px;
      border: 1px solid var(--border);
    }}

    /* ── PARAGRAPHES & LISTES ── */
    p {{ line-height: 1.7; margin-bottom: 12px; }}

    ul, ol {{
      margin: 10px 0 14px 22px;
      line-height: 1.8;
    }}

    ul li::marker {{ color: var(--accent); }}

    /* ── TABLEAUX ── */
    table {{
      width: 100%;
      border-collapse: collapse;
      margin: 14px 0 20px;
      font-size: 0.88rem;
      box-shadow: 0 1px 4px rgba(0,0,0,0.06);
      border-radius: 8px;
      overflow: hidden;
    }}

    thead tr {{ background: var(--accent-dark); color: #fff; }}
    thead th {{ padding: 10px 14px; text-align: left; font-weight: 600; font-size: 0.83rem; }}
    tbody tr:nth-child(even) {{ background: #f0f4f8; }}
    tbody tr:hover {{ background: #e8f0fb; }}
    tbody td {{ padding: 9px 14px; border-bottom: 1px solid var(--border); }}

    /* ── BADGES ── */
    .badge {{
      display: inline-block;
      padding: 2px 10px;
      border-radius: 12px;
      font-size: 0.78rem;
      font-weight: 600;
      color: #fff;
    }}
    .badge-actif       {{ background: #27ae60; }}
    .badge-reproducteur{{ background: #2980b9; }}
    .badge-concours    {{ background: #f39c12; }}
    .badge-retraite    {{ background: #8e44ad; }}
    .badge-perdu       {{ background: #e67e22; }}
    .badge-decede      {{ background: #7f8c8d; }}
    .badge-ancetre     {{ background: #6c3483; }}
    .badge-faible      {{ background: #27ae60; }}
    .badge-moderee     {{ background: #f1c40f; color: #4d3b00; }}
    .badge-elevee      {{ background: #e67e22; }}
    .badge-tres-elevee {{ background: #c0392b; }}
    .badge-ok          {{ background: #27ae60; }}
    .badge-warn        {{ background: #e67e22; }}
    .badge-err         {{ background: #e74c3c; }}

    /* ── BOÎTES INFO ── */
    .info-box {{
      border-radius: 8px;
      padding: 14px 18px;
      margin: 16px 0;
      font-size: 0.88rem;
      line-height: 1.6;
      border-left: 4px solid;
    }}
    .info-box.tip    {{ background: #eafaf1; border-color: var(--success); }}
    .info-box.warn   {{ background: #fef9e7; border-color: var(--warning); }}
    .info-box.danger {{ background: #fdedec; border-color: var(--danger); }}
    .info-box strong:first-child {{ display: block; margin-bottom: 4px; }}

    /* ── CODE INLINE ── */
    code {{
      background: #eaf0fb;
      color: var(--accent-dark);
      padding: 1px 6px;
      border-radius: 4px;
      font-size: 0.87em;
      font-family: 'Courier New', monospace;
    }}

    kbd {{
      border: 1px solid var(--border);
      border-bottom-width: 2px;
      border-radius: 4px;
      padding: 0 5px;
      font-size: 0.85em;
      font-family: inherit;
      background: #fff;
    }}

    /* ── HR ── */
    hr {{ border: none; border-top: 1px solid var(--border); margin: 36px 0; }}

    /* ── LICENCE ── */
    .licence-box {{
      background: var(--bg-sidebar);
      color: #ecf0f1;
      border-radius: 10px;
      padding: 24px 28px;
      margin-top: 48px;
      font-size: 0.85rem;
      line-height: 1.7;
    }}
    .licence-box h2 {{ color: #ecf0f1; border-bottom-color: rgba(255,255,255,0.2); margin-top: 0; }}
    .licence-box a  {{ color: #85c1e9; }}
    .licence-box code {{ background: rgba(255,255,255,0.1); color: #ecf0f1; }}

    /* ── ANCRES INVISIBLES ── */
    .anchor {{ display: block; height: 72px; margin-top: -72px; pointer-events: none; }}

    /* ── RESPONSIVE ── */
    @media print {{
      #sidebar {{ display: none; }}
      #main {{ margin-left: 0; padding: 20px 30px; }}
      h2 {{ page-break-before: always; }}
    }}
  </style>
</head>
<body>

<!-- ════════════════════ SIDEBAR ════════════════════ -->
<aside id="sidebar">
  <div id="sidebar-logo">
    🕊️ Colomb
    <span class="version">v{version}</span>
  </div>
  <nav>
{sommaire}
  </nav>
</aside>

<!-- ════════════════════ CONTENU ════════════════════ -->
<main id="main">

  <div class="doc-header">
    <h1>{titre}</h1>
    <div class="subtitle">{sous_titre}</div>
    <div class="meta">
      <span>📅 Version {version} — {date}</span>
      <span>👨‍💻 Développeur : {developpeur}</span>
      <span>✉️ <a href="mailto:{adresse}" style="color:#85c1e9;">{adresse}</a></span>
    </div>
  </div>

{contenu}

</main>

<script>
  // Surligne le lien actif dans la sidebar au scroll
  const anchors = document.querySelectorAll('.anchor');
  const links = document.querySelectorAll('#sidebar nav a[href^="#"]');

  function setActive() {{
    let current = '';
    anchors.forEach(a => {{
      if (window.scrollY >= a.offsetTop - 100) current = a.id;
    }});
    links.forEach(l => {{
      const href = l.getAttribute('href').replace('#', '');
      l.style.color = href === current ? '#fff' : '';
      l.style.borderLeftColor = href === current ? 'var(--accent)' : '';
      l.style.background = href === current ? 'rgba(255,255,255,0.1)' : '';
    }});
  }}

  window.addEventListener('scroll', setActive, {{ passive: true }});
  setActive();
</script>

</body>
</html>
"""


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    verifier = argv == ["--verifier"]
    if argv and not verifier:
        print(__doc__)
        return 2
    try:
        attendu = fabriquer(SOURCE.read_text(encoding="utf-8"))
    except ErreurManuel as erreur:
        print(f"{SOURCE.name} : {erreur}", file=sys.stderr)
        return 1
    ecarts = []
    for cible in CIBLES:
        actuel = cible.read_text(encoding="utf-8").replace("\r\n", "\n") if cible.is_file() else None
        if actuel == attendu:
            continue
        if verifier:
            ecarts.append(cible)
        else:
            cible.write_bytes(attendu.encode("utf-8"))
            print(f"Écrit : {cible.relative_to(RACINE)}")
    for cible in ecarts:
        print(f"Pas à jour : {cible.relative_to(RACINE)} (lancer : python fabriquer_manuel.py)", file=sys.stderr)
    return 1 if ecarts else 0


if __name__ == "__main__":
    sys.exit(main())
