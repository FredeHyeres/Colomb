"""messages_bureau.py — Messages du lanceur (mode bureau), en français,
néerlandais et anglais, et boîte de dialogue Windows.

Avec Colomb.bat, ils s'affichent dans la fenêtre. Sans fenêtre (pythonw.exe,
Colomb installé), les erreurs s'affichent dans une boîte de dialogue Windows,
avec le chemin du journal ; tout est aussi noté dans le journal (journal.py).

Langue : celle choisie dans Colomb (config.json), sinon celle choisie pendant
l'installation (langue-installation.txt, écrit par l'installateur à côté du
dossier backend), sinon celle de Windows (fr, nl, sinon en). La variable
COLOMB_LANGUE (fr, nl ou en) l'impose (tests).
COLOMB_SANS_DIALOGUE=1 supprime les boîtes de dialogue (tests automatiques :
personne pour cliquer « OK ») ; les messages restent dans le journal.

Le français est celui des messages d'origine. Pour les erreurs de base de
données, le texte français est celui de l'exception (version_base.py) ; le
néerlandais et l'anglais sont construits ici à partir de ses paramètres.
"""
import json
import os
import sys
from pathlib import Path
from typing import Optional

LANGUES = ("fr", "nl", "en")
# Écrit par l'installateur dans le dossier du programme (absent sous Docker et
# dans le dépôt) : langue des premiers messages et de l'assistant de premier
# lancement, tant que l'utilisateur n'en a pas choisi une dans Colomb.
FICHIER_LANGUE_INSTALLATION = Path(__file__).resolve().parents[1] / "langue-installation.txt"

TEXTES = {
    "fr": {
        "impossible": "Impossible d'ouvrir Colomb.",
        "deja_ouvert": (
            "Colomb est déjà ouvert : {adresse}\n{navigateur}Colomb continue de tourner dans sa "
            "première fenêtre.\nPour arrêter Colomb : choisissez « Quitter Colomb » dans le menu de "
            "Colomb, ou fermez la fenêtre où il tourne.\nCette fenêtre se ferme dans {delai} secondes…"),
        "deja_ouvert_navigateur": "Le navigateur va l'afficher. ",
        "port_pris": (
            "Impossible de démarrer Colomb : le port {port} est déjà utilisé par un autre programme "
            "(ce n'est pas Colomb qui répond à l'adresse {adresse}).\nFermez ce programme puis relancez "
            "Colomb, ou choisissez un autre port :\n    Colomb.bat --port {port_suivant}"),
        "port_pris_installe": (
            "Impossible de démarrer Colomb : le port {port} est déjà utilisé par un autre programme "
            "(ce n'est pas Colomb qui répond à l'adresse {adresse}).\nFermez ce programme puis relancez "
            "Colomb."),
        "dossier_inaccessible": (
            "Le dossier de données de Colomb n'est pas accessible en écriture :\n    {dossier}\n"
            "(détail : {detail}).\nColomb y enregistre la base, les photos et les réglages. Vérifiez que "
            "ce dossier n'est pas en lecture seule et que le disque n'est pas plein, ou choisissez un "
            "autre dossier avec la variable COLOMB_DATA_DIR."),
        "base_non_modifiable": (
            "La base de données de Colomb ne peut pas être modifiée :\n    {fichier}\n(détail : {detail}).\n"
            "Le fichier est peut-être en lecture seule (Propriétés du fichier) ou bloqué par un autre "
            "programme. Corrigez cela puis relancez Colomb ; la base n'a pas été modifiée."),
        "recuperation_impossible": (
            "Une restauration de sauvegarde a été interrompue, et Colomb n'a pas pu remettre les données "
            "d'avant :\n    {detail}\nRien d'autre n'a été modifié. Vérifiez qu'aucun autre programme "
            "n'utilise le dossier de Colomb, puis relancez Colomb."),
        "base_imprevue": ("Impossible d'ouvrir Colomb : la base de données n'a pas pu être préparée.\n"
                          "(détail : {detail})"),
        "recuperation_faite": (
            "Une restauration de sauvegarde a été interrompue (Colomb arrêté brutalement ou coupure de "
            "courant).\nColomb a remis les données d'avant la restauration : base, photos et réglages."),
        "demarre": "Colomb démarre… (données : {dossier})",
        "ne_repond_pas": "⚠️  Colomb a démarré mais ne répond pas à l'adresse {adresse}.",
        "non_demarre": "Colomb n'a pas pu démarrer (voir le message ci-dessus).",
        "non_demarre_installe": "Colomb n'a pas pu démarrer.",
        "autre_colomb_muet": ("Colomb est déjà en train de démarrer, mais ne répond pas encore. "
                              "Attendez un moment, puis relancez Colomb."),
        "ferme": "Colomb est fermé.",
        "pret": (
            "\nColomb est ouvert dans votre navigateur : {adresse}\nSi la page ne s'ouvre pas, copiez "
            "cette adresse dans votre navigateur.\nPour fermer Colomb : fermez cette fenêtre (ou appuyez "
            "sur Ctrl+C),\nou choisissez « Quitter Colomb » dans le menu de Colomb.\nFermer seulement "
            "l'onglet du navigateur ne ferme pas Colomb.\n"),
        "copie_conservee": "(copie de sécurité conservée : {copie})",
        "journal": "Détails dans le journal :\n{fichier}",
        "icone_infobulle": "Colomb est ouvert",
        "icone_ouvrir": "Ouvrir Colomb",
        "icone_journaux": "Dossier des journaux",
        "icone_quitter": "Quitter Colomb",
    },
    "nl": {
        "impossible": "Colomb kan niet worden geopend.",
        "deja_ouvert": (
            "Colomb is al geopend: {adresse}\n{navigateur}Colomb blijft draaien in zijn eerste venster.\n"
            "Om Colomb te stoppen: kies « Colomb afsluiten » in het menu van Colomb, of sluit het venster "
            "waarin het draait.\nDit venster sluit over {delai} seconden…"),
        "deja_ouvert_navigateur": "De browser toont het. ",
        "port_pris": (
            "Colomb kan niet starten: poort {port} wordt al gebruikt door een ander programma (het is niet "
            "Colomb dat antwoordt op {adresse}).\nSluit dat programma en start Colomb opnieuw, of kies een "
            "andere poort:\n    Colomb.bat --port {port_suivant}"),
        "port_pris_installe": (
            "Colomb kan niet starten: poort {port} wordt al gebruikt door een ander programma (het is niet "
            "Colomb dat antwoordt op {adresse}).\nSluit dat programma en start Colomb opnieuw."),
        "dossier_inaccessible": (
            "Er kan niet worden geschreven in de gegevensmap van Colomb:\n    {dossier}\n(detail: {detail}).\n"
            "Colomb bewaart daar de database, de foto's en de instellingen. Controleer of de map niet "
            "alleen-lezen is en of de schijf niet vol is, of kies een andere map met de variabele "
            "COLOMB_DATA_DIR."),
        "base_non_modifiable": (
            "De database van Colomb kan niet worden gewijzigd:\n    {fichier}\n(detail: {detail}).\n"
            "Het bestand is misschien alleen-lezen (Eigenschappen van het bestand) of geblokkeerd door een "
            "ander programma. Los dat op en start Colomb opnieuw; de database is niet gewijzigd."),
        "recuperation_impossible": (
            "Het terugzetten van een back-up werd onderbroken, en Colomb kon de vorige gegevens niet "
            "terugzetten:\n    {detail}\nVerder is er niets gewijzigd. Controleer of geen ander programma "
            "de map van Colomb gebruikt en start Colomb opnieuw."),
        "base_plus_recente": (
            "De database van Colomb heeft versie {version_base}, maar deze versie van Colomb kan alleen "
            "databases tot versie {version_app} openen. Ze werd waarschijnlijk gebruikt met een nieuwere "
            "versie van Colomb: installeer de nieuwste versie. De database is niet gewijzigd ({fichier})."),
        "base_illisible": (
            "De database van Colomb kan niet worden gelezen: {fichier}\n(detail: {detail}).\n"
            "Colomb heeft ze niet gewijzigd en maakt er geen nieuwe in de plaats.\n"
            "- Als een ander programma ze gebruikt (back-up- of synchronisatiesoftware, SQLite-editor…), "
            "sluit het en start Colomb opnieuw.\n"
            "- Anders is het bestand waarschijnlijk beschadigd: vervang, terwijl Colomb gesloten is, "
            "colomb.db door de recentste kopie uit de map « {sauvegardes} » (naast colomb.db) en start "
            "Colomb opnieuw."),
        "migration_introuvable": "Ontbrekende database-update(s): {manquantes}. Er is niets gewijzigd.",
        "migration_copie": (
            "Colomb moet de database bijwerken (versie {depart} naar {arrivee}), maar kon er eerst geen "
            "back-upkopie van maken:\n{detail}\nOm niets te riskeren is de database niet gewijzigd "
            "({fichier}).\nControleer of er nog ruimte op de schijf is en of de map {dossier} kan worden "
            "aangemaakt en gewijzigd, en start Colomb opnieuw."),
        "migration_echec": (
            "Het bijwerken van de database is mislukt (versie {depart} naar {arrivee}): {detail}. "
            "De database is niet gewijzigd; back-upkopie: {copie}"),
        "base_imprevue": ("Colomb kan niet worden geopend: de database kon niet worden voorbereid.\n"
                          "(detail: {detail})"),
        "recuperation_faite": (
            "Het terugzetten van een back-up werd onderbroken (Colomb abrupt gestopt of stroomonderbreking).\n"
            "Colomb heeft de gegevens van vóór het terugzetten teruggezet: database, foto's en instellingen."),
        "demarre": "Colomb start… (gegevens: {dossier})",
        "ne_repond_pas": "⚠️  Colomb is gestart maar antwoordt niet op {adresse}.",
        "non_demarre": "Colomb kon niet starten (zie het bericht hierboven).",
        "non_demarre_installe": "Colomb kon niet starten.",
        "autre_colomb_muet": ("Colomb is al aan het starten, maar antwoordt nog niet. "
                              "Wacht even en start Colomb dan opnieuw."),
        "ferme": "Colomb is gesloten.",
        "pret": (
            "\nColomb is geopend in je browser: {adresse}\nAls de pagina niet opent, kopieer dit adres "
            "in je browser.\nOm Colomb te sluiten: sluit dit venster (of druk op Ctrl+C),\nof kies "
            "« Colomb afsluiten » in het menu van Colomb.\nAlleen het browsertabblad sluiten sluit "
            "Colomb niet.\n"),
        "copie_conservee": "(veiligheidskopie bewaard: {copie})",
        "journal": "Details in het logboek:\n{fichier}",
        "icone_infobulle": "Colomb is geopend",
        "icone_ouvrir": "Colomb openen",
        "icone_journaux": "Map met logboeken",
        "icone_quitter": "Colomb afsluiten",
    },
    "en": {
        "impossible": "Colomb cannot be opened.",
        "deja_ouvert": (
            "Colomb is already open: {adresse}\n{navigateur}Colomb keeps running in its first window.\n"
            "To stop Colomb: choose « Quit Colomb » in Colomb's menu, or close the window it is running in.\n"
            "This window closes in {delai} seconds…"),
        "deja_ouvert_navigateur": "The browser will show it. ",
        "port_pris": (
            "Colomb cannot start: port {port} is already used by another program (it is not Colomb that "
            "answers at {adresse}).\nClose that program and start Colomb again, or choose another port:\n"
            "    Colomb.bat --port {port_suivant}"),
        "port_pris_installe": (
            "Colomb cannot start: port {port} is already used by another program (it is not Colomb that "
            "answers at {adresse}).\nClose that program and start Colomb again."),
        "dossier_inaccessible": (
            "Colomb's data folder cannot be written to:\n    {dossier}\n(detail: {detail}).\n"
            "Colomb keeps its database, photos and settings there. Check that the folder is not read-only "
            "and that the disk is not full, or choose another folder with the COLOMB_DATA_DIR variable."),
        "base_non_modifiable": (
            "Colomb's database cannot be modified:\n    {fichier}\n(detail: {detail}).\n"
            "The file may be read-only (file Properties) or locked by another program. Fix this and start "
            "Colomb again; the database has not been modified."),
        "recuperation_impossible": (
            "A backup restore was interrupted, and Colomb could not put the previous data back:\n"
            "    {detail}\nNothing else has been modified. Check that no other program is using Colomb's "
            "folder, then start Colomb again."),
        "base_plus_recente": (
            "Colomb's database is at version {version_base}, but this version of Colomb can only open "
            "databases up to version {version_app}. It was probably used with a newer version of Colomb: "
            "install the latest version. The database has not been modified ({fichier})."),
        "base_illisible": (
            "Colomb's database cannot be read: {fichier}\n(detail: {detail}).\n"
            "Colomb has not modified it and does not create a new one in its place.\n"
            "- If another program is using it (backup or sync software, SQLite editor…), close it and "
            "start Colomb again.\n"
            "- Otherwise the file is probably damaged: with Colomb closed, replace colomb.db with the most "
            "recent copy from the « {sauvegardes} » folder (next to colomb.db), then start Colomb again."),
        "migration_introuvable": "Missing database update(s): {manquantes}. Nothing has been modified.",
        "migration_copie": (
            "Colomb needs to update its database (version {depart} to {arrivee}), but could not make a "
            "backup copy first:\n{detail}\nTo be safe, the database has not been modified ({fichier}).\n"
            "Check that there is space left on the disk and that the folder {dossier} can be created and "
            "modified, then start Colomb again."),
        "migration_echec": (
            "The database update failed (version {depart} to {arrivee}): {detail}. "
            "The database has not been modified; backup copy: {copie}"),
        "base_imprevue": ("Colomb cannot be opened: the database could not be prepared.\n"
                          "(detail: {detail})"),
        "recuperation_faite": (
            "A backup restore was interrupted (Colomb stopped abruptly or power cut).\n"
            "Colomb has put back the data from before the restore: database, photos and settings."),
        "demarre": "Colomb is starting… (data: {dossier})",
        "ne_repond_pas": "⚠️  Colomb has started but does not answer at {adresse}.",
        "non_demarre": "Colomb could not start (see the message above).",
        "non_demarre_installe": "Colomb could not start.",
        "autre_colomb_muet": ("Colomb is already starting, but is not answering yet. "
                              "Wait a moment, then start Colomb again."),
        "ferme": "Colomb is closed.",
        "pret": (
            "\nColomb is open in your browser: {adresse}\nIf the page does not open, copy this address "
            "into your browser.\nTo close Colomb: close this window (or press Ctrl+C),\nor choose "
            "« Quit Colomb » in Colomb's menu.\nClosing only the browser tab does not close Colomb.\n"),
        "copie_conservee": "(safety copy kept: {copie})",
        "journal": "Details in the log:\n{fichier}",
        "icone_infobulle": "Colomb is open",
        "icone_ouvrir": "Open Colomb",
        "icone_journaux": "Log folder",
        "icone_quitter": "Quit Colomb",
    },
}


def langue_windows() -> str:
    """Langue de l'interface de Windows : fr, nl, sinon en."""
    if sys.platform == "win32":
        import ctypes
        primaire = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        return {0x0C: "fr", 0x13: "nl"}.get(primaire, "en")
    code = (os.environ.get("LC_ALL") or os.environ.get("LC_MESSAGES") or os.environ.get("LANG") or "")[:2]
    return code.lower() if code.lower() in LANGUES else "en"


def langue_installation() -> Optional[str]:
    """Langue choisie pendant l'installation de Colomb, ou None."""
    try:
        code = FICHIER_LANGUE_INSTALLATION.read_text(encoding="utf-8-sig").strip().lower()
    except (OSError, ValueError):
        return None
    return code if code in LANGUES else None


def langue(fichier_config: Optional[Path]) -> str:
    impose = os.environ.get("COLOMB_LANGUE", "").strip().lower()
    if impose in LANGUES:
        return impose
    try:
        choisie = json.loads(Path(fichier_config).read_text(encoding="utf-8")).get("lang")
    except (OSError, ValueError, TypeError, AttributeError):
        choisie = None
    return choisie if choisie in LANGUES else (langue_installation() or langue_windows())


def texte(langue_: str, cle: str, **params) -> str:
    modele = TEXTES.get(langue_, TEXTES["fr"]).get(cle) or TEXTES["fr"][cle]
    return modele.format(**params)


def erreur_de_base(langue_: str, erreur: Exception) -> str:
    """Texte d'une erreur de version_base : français de l'exception, ou
    traduction construite à partir de ses paramètres."""
    import version_base
    if langue_ == "fr":
        return str(erreur)
    if isinstance(erreur, version_base.BasePlusRecente):
        return texte(langue_, "base_plus_recente", version_base=erreur.version_base,
                     version_app=erreur.version_app, fichier=erreur.fichier)
    if isinstance(erreur, version_base.BaseIllisible):
        return texte(langue_, "base_illisible", fichier=erreur.fichier, detail=erreur.detail,
                     sauvegardes=version_base.DOSSIER_SAUVEGARDES)
    if isinstance(erreur, version_base.MigrationImpossible) and erreur.code:
        return texte(langue_, f"migration_{erreur.code}", **erreur.params)
    return str(erreur)


def boite(message: str, erreur: bool = True) -> None:
    """Boîte de dialogue Windows (bloque jusqu'au clic sur OK). Rien hors de
    Windows ni avec COLOMB_SANS_DIALOGUE=1."""
    if sys.platform != "win32" or os.environ.get("COLOMB_SANS_DIALOGUE") == "1":
        return
    import ctypes
    MB_ICONERROR, MB_ICONINFORMATION, MB_SETFOREGROUND, MB_TOPMOST = 0x10, 0x40, 0x10000, 0x40000
    style = (MB_ICONERROR if erreur else MB_ICONINFORMATION) | MB_SETFOREGROUND | MB_TOPMOST
    ctypes.windll.user32.MessageBoxW(None, message, "Colomb", style)
