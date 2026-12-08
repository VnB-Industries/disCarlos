#!/usr/bin/env bash
# Menu de réglage disCarlos : phrase de détection, seuil de confiance, bip, cible…
# Sans argument : menu interactif. Avec arguments : ./configure.sh min_confidence=0.6 sound=non
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ $# -eq 0 ]; then
  exec "$DIR/.venv/bin/python" "$DIR/disclaude.py" --configure
fi
args=()
for a in "$@"; do args+=(--set "$a"); done
exec "$DIR/.venv/bin/python" "$DIR/disclaude.py" "${args[@]}"
