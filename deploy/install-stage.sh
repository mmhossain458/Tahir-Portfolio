#!/usr/bin/env bash
# Runs on the VPS. Does not touch the current production site.
set -euo pipefail
cd /srv/tahir-fullstack-stage
echo '=== VPS preflight ==='
cat /etc/os-release | grep -E '^(NAME|VERSION)=' || true
if ! command -v docker >/dev/null || ! docker compose version; then
  echo 'Docker Compose is required. No packages or production settings were changed.'
  exit 1
fi
echo 'Existing web services (read-only check):'
if command -v systemctl >/dev/null; then
  for unit in nginx caddy apache2 docker; do
    printf '%s: ' "$unit"; systemctl is-active "$unit" || true
  done
fi
if ! command -v curl >/dev/null || ! command -v openssl >/dev/null; then
  echo 'curl and openssl are required.'; exit 1
fi
if [ ! -e .env ]; then
  umask 077
  secret=$(openssl rand -hex 32)
  printf 'POSTGRES_PASSWORD=%s\nDATABASE_URL=postgresql://tahir:%s@db:5432/tahir\nCONTACT_TO=muhammadtahirhossain@gmail.com\n' "$secret" "$secret" > .env
  chmod 600 .env
  unset secret
fi
docker compose -p tahir-stage -f compose.stage.yaml up -d --build
echo 'Waiting for the PostgreSQL-backed API...'
healthy=0
for i in $(seq 1 40); do
  if curl -fsS http://127.0.0.1:18480/api/health > /dev/null 2>&1; then healthy=1; break; fi
  sleep 2
done
if [ "$healthy" -ne 1 ]; then
  docker compose -p tahir-stage -f compose.stage.yaml ps
  echo 'Stage is not healthy. Existing website is unchanged.'
  exit 1
fi
curl -fsS http://127.0.0.1:18480/api/health
echo
curl -fsS http://127.0.0.1:18480/api/leaderboard/land-it-or-die
echo
if command -v python3 >/dev/null; then
  python3 deploy/verify-stage.py
else
  echo 'python3 missing on host — database write smoke test skipped.'
fi
echo 'Stage ready on loopback only. Production site was not modified.'
echo 'The public contact form uses FormSubmit. The separate Python contact API is for learning; its SMTP worker is not enabled by this script.'
