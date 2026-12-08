#!/usr/bin/env bash
# Désinstalle le service disCarlos. Le dossier du programme et la config restent :
# supprimez-les à la main si besoin (rm -rf <dossier> ~/.config/disclaude).
set -euo pipefail
UNIT="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user/disclaude.service"
systemctl --user disable --now disclaude.service 2>/dev/null || true
rm -f "$UNIT"
systemctl --user daemon-reload
echo "Service disCarlos arrêté et retiré."
