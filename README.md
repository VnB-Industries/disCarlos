# disCarlos

Dites **« Dis Carlos »** : Claude desktop s'ouvre sur une nouvelle conversation
et passe directement en **mode vocal**. Comme « Dis Siri », mais pour Claude.

- Reconnaissance vocale **100 % locale** (Vosk, modèle français) : le micro
  n'est envoyé nulle part, seul le mot d'activation est cherché.
- Le bouton du mode vocal est retrouvé par image sur l'écran, puis cliqué.
- Tourne en arrière-plan comme service utilisateur, démarre avec la session.

## Prérequis

- **Ubuntu en session X11** (« Ubuntu sur Xorg »). Wayland n'est pas pris en
  charge : changez de session avec la roue dentée de l'écran de connexion.
  Vérifier : `echo $XDG_SESSION_TYPE` doit afficher `x11`.
- **Claude desktop** installé et connecté.
- Un micro.

## Installation

Placez le dossier où vous voulez (chemin **sans espaces**), puis :

```bash
cd disCarlos
./install.sh
```

Si des paquets manquent, le script affiche la commande `sudo apt install …` à lancer.
Il télécharge le modèle vocal (~41 Mo) et active le service.

### Calibrage (une fois)

1. Ouvrez une nouvelle conversation dans Claude desktop.
2. Lancez :
   ```bash
   .venv/bin/python disclaude.py --calibrate
   ```
3. Pendant le compte à rebours de 5 s, posez la souris au centre de l'icône
   **onde sonore** (en bas à droite de la zone de saisie) et ne bougez plus.

Le score affiché doit dépasser 0.8. À refaire si vous changez le thème
(clair/sombre) ou le zoom de Claude.

## Utilisation

Dites « Dis Carlos ». Un bip confirme la détection, puis Claude passe en mode vocal.

Suivre ce qui se passe :

```bash
tail -f ~/.cache/disclaude.log
```

| Ligne de log | Signification |
|---|---|
| `entendu « dis carlos » (confiance 0.65)` | phrase reconnue, avec son score |
| `wake word détecté → activation` | score au-dessus du seuil : déclenchement |
| `mode vocal activé en 1.50 s` | clic réussi |
| `icône mode vocal introuvable` | refaire le calibrage |

## Réglages

Fichier : `~/.config/disclaude/config.toml`, puis `systemctl --user restart disclaude`.

- `min_confidence` : baisser (ex. 0.50) si Carlos ne réagit pas, monter s'il se
  déclenche tout seul. Les scores de votre voix sont dans le log.
- `phrases` : changer le mot d'activation (mots du vocabulaire français).
- `sound = ""` : supprimer le bip.
- `target = "cli"` : ouvrir Claude Code dans un terminal au lieu de Claude
  desktop (lancer une fois `/voice tap` dans `claude`).

## Tester sans rien déclencher

```bash
systemctl --user stop disclaude
.venv/bin/python disclaude.py --dry-run
systemctl --user start disclaude
```

## Désinstaller

```bash
./uninstall.sh
```
