#!/usr/bin/env bash
# brouillon.sh — Version GitHub de Colomb en BROUILLON, par GitHub Actions
# (.github/workflows/colomb.yml). Ne publie rien : c'est le mainteneur qui
# relit et publie le brouillon. Ne crée, ne déplace et ne supprime aucune
# étiquette ; ne modifie aucune version existante.
#
#   brouillon.sh verifier vX.Y.Z
#       refuse si l'étiquette n'a pas la forme vX.Y.Z, si elle ne correspond
#       pas à backend/VERSION, si son commit n'est pas dans main (historique
#       complet exigé) ou si une version GitHub existe déjà pour elle ;
#   brouillon.sh creer vX.Y.Z <dossier>
#       mêmes contrôles, empreinte de l'installateur revérifiée, puis version
#       GitHub en brouillon avec Colomb-Setup-X.Y.Z.exe et son .sha256 ;
#   brouillon.sh a-blanc <dossier>
#       (pull requests) les mêmes étapes sans rien envoyer : contrôles
#       affichés, notes préparées, commande montrée.
#
# Notes de la version : notes-de-version/X.Y.Z.md, écrites à la main
# (obligatoires, aussi à blanc) ; le brouillon les reprend, sans leur titre,
# suivies du bloc technique (installateur, empreinte, provenance, SmartScreen).
set -euo pipefail
cd "$(git rev-parse --show-toplevel)"

refuser() {
    echo "::error::$*" >&2
    exit 1
}

version() {
    tr -d ' \r\n' < backend/VERSION
}

depot() {
    echo "${GITHUB_REPOSITORY:-FredeHyeres/Colomb}"
}

# Contrôles. Mode « reel » : refus au premier problème. Mode « a-blanc » :
# la forme et la version sont exigées, le reste est seulement affiché (avant
# la fusion, le commit d'une pull request n'est pas encore dans main).
verifier() {
    local etiquette=$1 mode=${2:-reel}
    [[ $etiquette =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]] \
        || refuser "Étiquette « $etiquette » : la forme attendue est vX.Y.Z."
    [[ $etiquette == "v$(version)" ]] \
        || refuser "Étiquette $etiquette, mais backend/VERSION indique $(version)."
    echo "✓ étiquette $etiquette conforme à backend/VERSION"

    [[ $(git rev-parse --is-shallow-repository) == false ]] \
        || refuser "Historique incomplet (extraction superficielle) : impossible de vérifier que le commit est dans main."
    git rev-parse --verify --quiet refs/remotes/origin/main > /dev/null \
        || refuser "Branche main introuvable (refs/remotes/origin/main)."
    local commit
    commit=$(git rev-parse HEAD)
    if git merge-base --is-ancestor "$commit" refs/remotes/origin/main; then
        echo "✓ commit ${commit:0:12} dans main"
    elif [[ $mode == reel ]]; then
        refuser "Le commit ${commit:0:12} de $etiquette n'est pas dans main : publication refusée."
    else
        echo "(à blanc) commit ${commit:0:12} pas encore dans main : une étiquette sur ce commit serait refusée"
    fi

    local existantes
    existantes=$(gh release list --repo "$(depot)" --limit 1000 --json tagName --jq '.[].tagName') \
        || refuser "Liste des versions GitHub illisible."
    if grep -Fxq -- "$etiquette" <<< "$existantes"; then
        [[ $mode == reel ]] && refuser "Une version GitHub existe déjà pour $etiquette (publiée ou brouillon) : rien n'est modifié."
        echo "(à blanc) une version GitHub existe déjà pour $etiquette : une nouvelle étiquette serait refusée"
    else
        echo "✓ aucune version GitHub pour $etiquette"
    fi
}

# Installateur du dossier et son empreinte, revérifiée.
installateur() {
    local dossier=$1 motif=$2 trouves
    shopt -s nullglob
    trouves=("$dossier"/$motif)
    shopt -u nullglob
    [[ ${#trouves[@]} -eq 1 ]] || refuser "Un installateur $motif attendu dans $dossier, trouvé : ${#trouves[@]}."
    [[ -f ${trouves[0]}.sha256 ]] || refuser "Empreinte absente : ${trouves[0]}.sha256"
    (cd "$dossier" && sha256sum --check --strict "$(basename "${trouves[0]}").sha256" > /dev/null) \
        || refuser "Empreinte de ${trouves[0]} incorrecte."
    echo "${trouves[0]}"
}

# Notes écrites à la main pour cette version : obligatoires.
fichier_notes() {
    local fichier
    fichier="notes-de-version/$(version).md"
    [[ -s $fichier ]] || refuser "Notes de version absentes ou vides : $fichier (à écrire avant l'étiquette)."
    echo "$fichier"
}

notes() {
    local exe=$1 fichier=$2 nom empreinte
    nom=$(basename "$exe")
    empreinte=$(cut -d' ' -f1 < "$exe.sha256")
    # Le titre « # … » du fichier : la version GitHub a déjà le sien.
    sed -e '1{/^# /d;}' -e 's/\r$//' "$fichier" | sed -e '/./,$!d'
    cat << NOTES

---

## 💻 Installateur Windows

- **$nom** : Windows 10 ou 11, 64 bits, sans droits administrateur. Les données restent dans \`%LOCALAPPDATA%\\Colomb\` (conservées à la désinstallation).
- **Empreinte SHA-256** : \`$empreinte\`
  Vérifier dans l'invite de commandes : \`certutil -hashfile $nom SHA256\`
- **Provenance** : fabriqué par GitHub Actions à partir du commit $(git rev-parse HEAD) de ce dépôt. Vérifier avec GitHub CLI : \`gh attestation verify $nom -R $(depot)\`
- **Non signé** : Windows SmartScreen peut afficher « Windows a protégé votre ordinateur ». Cliquer sur « Informations complémentaires », puis « Exécuter quand même ».
NOTES
}

case ${1:-} in
    verifier)
        verifier "${2:?étiquette attendue}"
        ;;
    creer)
        etiquette=${2:?étiquette attendue}
        dossier=${3:?dossier attendu}
        verifier "$etiquette"
        source_notes=$(fichier_notes)
        exe=$(installateur "$dossier" "Colomb-Setup-$(version).exe")
        notes_brouillon=$(mktemp)
        notes "$exe" "$source_notes" > "$notes_brouillon"
        gh release create "$etiquette" --repo "$(depot)" --draft --verify-tag \
            --title "Version $(version)" --notes-file "$notes_brouillon" "$exe" "$exe.sha256"
        echo "✓ brouillon de la version $etiquette créé : à relire et publier sur GitHub"
        ;;
    a-blanc)
        dossier=${2:?dossier attendu}
        etiquette="v$(version)"
        verifier "$etiquette" a-blanc
        source_notes=$(fichier_notes)
        echo "✓ notes de version : $source_notes"
        exe=$(installateur "$dossier" "Colomb-Setup-$(version)*.exe")
        echo "✓ installateur et empreinte : $(basename "$exe")"
        echo "--- notes qui seraient préparées ---"
        notes "$exe" "$source_notes"
        echo "--- (à blanc) rien n'est envoyé ; pour une étiquette, la commande serait :"
        echo "gh release create $etiquette --repo $(depot) --draft --verify-tag --title \"Version $(version)\"" \
             "--notes-file <notes> Colomb-Setup-$(version).exe Colomb-Setup-$(version).exe.sha256"
        ;;
    *)
        refuser "usage : brouillon.sh verifier vX.Y.Z | creer vX.Y.Z <dossier> | a-blanc <dossier>"
        ;;
esac
