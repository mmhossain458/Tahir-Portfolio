#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
HOST="root@23.26.207.4"
echo 'Tahir Portfolio — VPS staging deployment'
echo 'This uploads the full-stack project to /srv/tahir-fullstack-stage.'
echo 'It will start isolated Docker containers, not replace your live portfolio.'
echo 'Enter your VPS password only at the secure SSH prompt if requested.'
printf 'Continue? [y/N] '
read -r answer
case "$answer" in y|Y|yes|YES) ;; *) exit 0;; esac
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
tar -czf "$work/stage.tar.gz" backend site compose.stage.yaml deploy README.md
# Never disable SSH host-key checks. Verify an unfamiliar host fingerprint.
ssh "$HOST" 'umask 077; mkdir -p /srv/tahir-fullstack-stage'
scp "$work/stage.tar.gz" "$HOST:/srv/tahir-fullstack-stage/stage.tar.gz"
ssh -t "$HOST" 'cd /srv/tahir-fullstack-stage && tar -xzf stage.tar.gz && rm stage.tar.gz && bash deploy/install-stage.sh'
echo
echo 'Keep this Terminal open. Open http://localhost:18480 in your Mac browser.'
echo 'Press Control+C in Terminal when finished viewing staging.'
ssh -N -L 18480:127.0.0.1:18480 "$HOST"
