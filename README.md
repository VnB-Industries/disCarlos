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
Il télécharge le modèle vocal (~41 Mo), vous demande votre **phrase de détection**
(« dis carlos » par défaut) et active le service.

La phrase doit faire au moins deux mots du vocabulaire français ; le script
refuse les mots inconnus du modèle. Pour la changer plus tard : `./configure.sh`.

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

Menu interactif (phrase de détection, seuil de confiance, bip, cible, calibrage…) :

```bash
./configure.sh
```

Pour le seuil de confiance, le menu affiche vos derniers scores lus dans le log :
réglez le seuil un peu en dessous. Le service redémarre tout seul à la sortie.

Ou en une ligne :

```bash
./configure.sh min_confidence=0.55 sound=non "phrase=dis marcel"
```

| Réglage | Valeurs | Effet |
|---|---|---|
| `phrase` | ≥ 2 mots français | phrase de détection |
| `min_confidence` | 0-1 | plus bas = réagit plus facilement, plus haut = moins de faux déclenchements |
| `cooldown` | secondes | pause d'écoute après un déclenchement |
| `target` | `desktop` / `cli` | Claude desktop, ou Claude Code dans un terminal (lancer une fois `/voice tap` dans `claude`) |
| `voice_click` | oui / non | clic auto sur l'icône du mode vocal |
| `voice_match_threshold` | 0-1 | ressemblance exigée pour l'icône |
| `sound` | oui / non | bip à la détection |
| `notify` | oui / non | notification de bureau |
| `reply` | texte / `aucune` | phrase prononcée après la détection (synthèse vocale `spd-say`), ex. `"reply=Je t'écoute"` |

Tout est aussi dans `~/.config/disclaude/config.toml` (modifiable à la main,
puis `systemctl --user restart disclaude`).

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
