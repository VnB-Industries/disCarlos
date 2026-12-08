#!/usr/bin/env bash
# Installe disCarlos : venv Python, modèle Vosk FR, config, service systemd utilisateur.
set -euo pipefail

DIR="$(cd "$(dirname "$0")" && pwd)"
MODEL_NAME="vosk-model-small-fr-0.22"
MODEL_URL="https://alphacephei.com/vosk/models/${MODEL_NAME}.zip"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/disclaude"
UNIT_DIR="${XDG_CONFIG_HOME:-$HOME/.config}/systemd/user"

# Session graphique : xdotool et la capture d'écran ne marchent que sous X11.
if [ "${XDG_SESSION_TYPE:-}" != "x11" ]; then
  echo "⚠ Session « ${XDG_SESSION_TYPE:-inconnue} » détectée : disCarlos a besoin d'une session X11."
  echo "  Déconnectez-vous, cliquez sur la roue dentée de l'écran de connexion"
  echo "  et choisissez « Ubuntu sur Xorg », puis relancez install.sh."
  exit 1
fi

# Dépendances système (paquets Ubuntu).
missing=()
for pair in python3:python3 arecord:alsa-utils xdotool:xdotool unzip:unzip curl:curl \
            notify-send:libnotify-bin pw-play:pipewire-bin gnome-terminal:gnome-terminal; do
  command -v "${pair%%:*}" >/dev/null || missing+=("${pair#*:}")
done
python3 -c "import venv, ensurepip" 2>/dev/null || missing+=(python3-venv)
if [ ${#missing[@]} -gt 0 ]; then
  echo "Paquets manquants. Installez-les puis relancez install.sh :"
  echo "  sudo apt install ${missing[*]}"
  exit 1
fi
command -v claude-desktop >/dev/null || echo "⚠ claude-desktop introuvable : installez Claude desktop pour la cible « desktop »."

echo "→ environnement Python (.venv)"
[ -d "$DIR/.venv" ] || python3 -m venv "$DIR/.venv"
"$DIR/.venv/bin/pip" install -q --upgrade pip
"$DIR/.venv/bin/pip" install -q vosk opencv-python-headless numpy mss

if [ ! -d "$DIR/model" ]; then
  echo "→ modèle de reconnaissance vocale ($MODEL_NAME, ~41 Mo)"
  tmp="$(mktemp -d)"
  curl -fL --progress-bar -o "$tmp/model.zip" "$MODEL_URL"
  unzip -q "$tmp/model.zip" -d "$tmp"
  mv "$tmp/$MODEL_NAME" "$DIR/model"
  rm -rf "$tmp"
  # Détection plus réactive : fin de phrase après 0,3-0,5 s de silence (au lieu de 0,5-1 s).
  cp "$DIR/model/conf/model.conf" "$DIR/model/conf/model.conf.orig"
  sed -i 's/rule2.min-trailing-silence=0.5/rule2.min-trailing-silence=0.3/;
          s/rule3.min-trailing-silence=1.0/rule3.min-trailing-silence=0.5/' "$DIR/model/conf/model.conf"
fi

mkdir -p "$CONF_DIR"
if [ -f "$CONF_DIR/config.toml" ]; then
  echo "→ config existante conservée : $CONF_DIR/config.toml"
else
  cp "$DIR/config.example.toml" "$CONF_DIR/config.toml"
fi

# Phrase de détection, choisie par l'utilisateur (Entrée = garder l'actuelle).
PY="$DIR/.venv/bin/python"
if [ -t 0 ]; then
  current="$("$PY" "$DIR/disclaude.py" --get-phrase)"
  echo
  echo "Phrase qui réveille Claude : au moins deux mots français, ex. « dis carlos »."
  while true; do
    read -rp "Phrase de détection [$current] : " phrase
    "$PY" "$DIR/disclaude.py" --set-phrase "${phrase:-$current}" && break
  done
fi
PHRASE="$("$PY" "$DIR/disclaude.py" --get-phrase)"

echo "→ service systemd utilisateur (démarre avec la session)"
mkdir -p "$UNIT_DIR" "$HOME/.cache"
sed "s|@DIR@|$DIR|g" "$DIR/disclaude.service" > "$UNIT_DIR/disclaude.service"
systemctl --user daemon-reload
systemctl --user enable disclaude.service >/dev/null
systemctl --user restart disclaude.service

cat <<EOF

Installé. Il reste à calibrer l'icône du mode vocal de Claude desktop :
  1. Ouvrez une nouvelle conversation dans Claude desktop.
  2. Lancez : $DIR/.venv/bin/python $DIR/disclaude.py --calibrate
  3. Pendant le compte à rebours, posez la souris sur l'icône « onde sonore »
     (en bas à droite de la zone de saisie) sans bouger.

Ensuite, dites « $PHRASE ».
  Réglages : $DIR/configure.sh (phrase, seuil de confiance, bip…)
  Config   : $CONF_DIR/config.toml
  Logs     : tail -f ~/.cache/disclaude.log
EOF
