#!/bin/sh
# Remet les données de la démo Colomb (VPS Hetzner) dans leur état d'origine.
#
# Installé dans /usr/local/sbin/colomb-demo-reset et lancé chaque nuit par
# /etc/cron.d/colomb-demo-reset (voir DEPLOY_HETZNER.md, section 4).
#
#   1. supprime les photos envoyées par les visiteurs ;
#   2. arrête l'application et supprime les schémas demo_fr, demo_nl et demo_en ;
#   3. relance l'application : demo_init.py recrée et re-remplit les 3 schémas.
set -u

APP=${COLOMB_DEMO_APP:-colomb_demo_app}
DB=${COLOMB_DEMO_DB:-colomb_demo_db}

log() { echo "$(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

log "Remise à zéro de la démo"

docker exec "$APP" find /app/uploads -mindepth 1 -type f -delete \
  || log "Photos des visiteurs non supprimées (on continue)"

docker stop "$APP" >/dev/null || { log "ÉCHEC : impossible d'arrêter $APP"; exit 1; }

rc=0
if docker exec -e PGOPTIONS=--client-min-messages=warning "$DB" \
     psql -U colomb -d colomb_demo -v ON_ERROR_STOP=1 -q \
     -c 'DROP SCHEMA IF EXISTS demo_fr, demo_nl, demo_en CASCADE'; then
  log "Schémas demo_fr, demo_nl et demo_en supprimés"
else
  log "ÉCHEC : schémas non supprimés, la démo repart avec ses données actuelles"
  rc=1
fi

# L'application est relancée dans tous les cas.
docker start "$APP" >/dev/null || { log "ÉCHEC : impossible de relancer $APP"; exit 1; }

# demo_init.py re-remplit les schémas avant que /health réponde.
i=0
status=starting
while [ $i -lt 60 ]; do
  sleep 5
  status=$(docker inspect -f '{{.State.Health.Status}}' "$APP" 2>/dev/null)
  if [ "$status" = healthy ]; then
    log "Démo relancée et opérationnelle"
    exit $rc
  fi
  i=$((i + 1))
done

log "ÉCHEC : la démo n'est pas opérationnelle après 5 minutes (état : $status)"
exit 1
