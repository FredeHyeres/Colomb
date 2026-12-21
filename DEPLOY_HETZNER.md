# Déploiement démo — VPS Hetzner

La démo publique de Colomb tourne sur un VPS Hetzner, à côté d'autres
applications, derrière le **Caddy** du serveur qui gère le HTTPS. Elle utilise
la même image que la démo Railway ([`Dockerfile.railway`](Dockerfile.railway),
[`start.sh`](start.sh), [`backend/demo_init.py`](backend/demo_init.py)) : trois
schémas PostgreSQL `demo_fr` / `demo_nl` / `demo_en`, langue choisie par le
visiteur. Le principe du mode démo est décrit dans
[`DEPLOY_RAILWAY.md`](DEPLOY_RAILWAY.md).

- Adresse : https://colomb.178-105-81-125.sslip.io (nom gratuit
  [sslip.io](https://sslip.io), qui pointe vers l'IP du serveur ; certificat
  Let's Encrypt obtenu par Caddy)
- Code : `/root/colomb-demo`, clone de la branche `demo`
- Fichiers : [`docker-compose.hetzner.yml`](docker-compose.hetzner.yml),
  [`.env.hetzner.example`](.env.hetzner.example)

---

## 1. Architecture

| Conteneur | Rôle | Réseaux |
|---|---|---|
| `colomb_demo_app` | API FastAPI + frontend (même origine) | `colomb_demo_internal`, `hetzner_shared` |
| `colomb_demo_db` | PostgreSQL 16, volume `colomb_demo_pgdata` | `colomb_demo_internal` seulement |

- Aucun port n'est publié sur l'hôte : seul Caddy, relié au réseau partagé
  `hetzner_shared`, joint la démo par `colomb_demo_app:8000`.
- Les noms de service (`colomb-demo`, `colomb-demo-db`) sont volontairement
  spécifiques : sur `hetzner_shared`, un nom générique comme `app` pourrait
  capter le trafic d'une autre application du serveur.
- Limites mémoire : 512 Mo pour l'application, 384 Mo pour la base.
- Les photos envoyées par les visiteurs sont gardées dans le volume
  `colomb_demo_uploads`.

---

## 2. Première installation

```bash
git clone -b demo https://github.com/FredeHyeres/Colomb.git /root/colomb-demo
cd /root/colomb-demo
cp .env.hetzner.example .env.hetzner
# Renseigner COLOMB_DEMO_HOST, puis générer les secrets :
sed -i "s/^COLOMB_DB_PASSWORD=.*/COLOMB_DB_PASSWORD=$(openssl rand -hex 24)/" .env.hetzner
sed -i "s/^COLOMB_SECRET_KEY=.*/COLOMB_SECRET_KEY=$(openssl rand -hex 32)/" .env.hetzner
chmod 600 .env.hetzner

docker compose -f docker-compose.hetzner.yml --env-file .env.hetzner up -d --build
docker logs -f colomb_demo_app     # demo_init : schémas, seeds, puis uvicorn
```

Puis ajouter le site au Caddyfile du serveur (projet
`/root/BD_Mouches_de_peche/mouches_peche`) et recharger Caddy :

```caddyfile
# Démo publique de Colomb (/root/colomb-demo)
colomb.178-105-81-125.sslip.io {
    encode gzip
    reverse_proxy colomb_demo_app:8000
}
```

```bash
docker exec mouches_caddy caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile
docker exec mouches_caddy caddy reload --config /etc/caddy/Caddyfile --adapter caddyfile
```

> Le Caddyfile est monté comme un fichier unique : le modifier en ajoutant
> à la fin (`cat >> Caddyfile`) ou avec un éditeur qui réécrit le même
> fichier ; un outil qui le remplace (nouveau fichier) n'est pas vu par le
> conteneur sans redémarrage.

---

## 3. Mise à jour

```bash
cd /root/colomb-demo
git pull
docker compose -f docker-compose.hetzner.yml --env-file .env.hetzner up -d --build
```

Au démarrage, `demo_init.py` crée ce qui manque (tables, valeurs d'enum)
sans re-seeder les schémas déjà remplis.

## 4. Remettre les données de démo à zéro

Les visiteurs d'une même langue partagent les mêmes données. Pour repartir
de l'élevage de démonstration d'origine :

```bash
cd /root/colomb-demo
docker exec colomb_demo_db psql -U colomb -d colomb_demo \
  -c 'DROP SCHEMA demo_fr CASCADE; DROP SCHEMA demo_nl CASCADE; DROP SCHEMA demo_en CASCADE;'
docker restart colomb_demo_app      # demo_init recrée et re-seede les 3 schémas
```

## 5. Arrêter ou retirer la démo

```bash
cd /root/colomb-demo
docker compose -f docker-compose.hetzner.yml --env-file .env.hetzner down        # arrêt
docker compose -f docker-compose.hetzner.yml --env-file .env.hetzner down -v     # + suppression des données
```

Retirer ensuite le bloc `colomb.…sslip.io` du Caddyfile et recharger Caddy.
