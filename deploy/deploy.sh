#!/usr/bin/env bash
# Copies the repo to the server and rebuilds the stack. Run from your Mac:
#   DEPLOY_HOST=ubuntu@<server-ip> deploy/deploy.sh
set -euo pipefail

HOST="${DEPLOY_HOST:?Set DEPLOY_HOST, e.g. DEPLOY_HOST=ubuntu@1.2.3.4}"
APP_DIR=/srv/fake-sportsbook
cd "$(dirname "$0")/.."

# deploy/.env.prod is excluded, so --delete never removes the server's copy.
rsync -az --delete \
  --exclude .git --exclude .DS_Store --exclude deploy/.env.prod \
  --exclude node_modules --exclude dist --exclude .venv --exclude .env \
  --exclude __pycache__ --exclude .pytest_cache --exclude .mypy_cache --exclude .ruff_cache \
  ./ "$HOST:$APP_DIR/"

rsync -az deploy/caddy/ "$HOST:/srv/caddy/"

ssh "$HOST" bash -s <<REMOTE
set -euo pipefail
test -f $APP_DIR/deploy/.env.prod || { echo "Missing $APP_DIR/deploy/.env.prod (see .env.prod.example)"; exit 1; }
cd $APP_DIR
docker compose -f deploy/docker-compose.prod.yml --env-file deploy/.env.prod up -d --build --remove-orphans
cd /srv/caddy
docker compose up -d
# Right after Caddy is recreated its admin API takes a moment to answer, so retry instead of failing the deploy.
# The Caddyfile is fed on stdin, not read from the bind mount: rsync replaces the file with a new one, and a
# single-file bind mount keeps pointing at the old copy, so reloading from /etc/caddy/Caddyfile silently loads
# stale config until the container is recreated.
for i in \$(seq 1 10); do
  docker compose exec -T caddy caddy reload --config /dev/stdin --adapter caddyfile < Caddyfile && break
  [ "\$i" = 10 ] && { echo "caddy reload kept failing"; exit 1; }
  sleep 3
done
docker image prune -f >/dev/null
REMOTE

echo "Deployed."
