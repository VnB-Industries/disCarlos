#!/usr/bin/env python3
"""disCarlos — mot d'activation « Dis Carlos » pour Claude desktop (Ubuntu / X11).

Écoute le micro en continu (reconnaissance vocale locale Vosk, rien n'est
envoyé sur Internet). Quand « dis Carlos » est entendu :
  1. lance Claude desktop (ou le met au premier plan) sur une nouvelle conversation ;
  2. clique sur l'icône mode vocal (retrouvée par image, voir --calibrate).
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
from pathlib import Path

from vosk import KaldiRecognizer, Model, SetLogLevel

HERE = Path(__file__).resolve().parent
SAMPLE_RATE = 16000
WINDOW_CLASS = "com.anthropic.Claude"
CLI_WINDOW = ""  # fenêtre terminal de la dernière session CLI ouverte

DEFAULTS = {
    # Cible : "desktop" (Claude desktop) ou "cli" (Claude Code en terminal, /voice tap).
    "target": "desktop",
    # Cible CLI : commande lancée dans gnome-terminal, dossier, délai de démarrage,
    # touche qui démarre la dictée (mode /voice tap = Espace).
    # Vide = shell de l'utilisateur ($SHELL -ic), pour trouver claude via son PATH.
    "cli_cmd": [],
    "cli_cwd": "~",
    "cli_start_delay": 5.0,
    "cli_voice_key": "space",
    "terminal_class": "gnome-terminal",
    # Phrases acceptées (toutes en minuscules, mots du vocabulaire Vosk).
    "phrases": ["dis carlos", "dit carlos", "dis carlo"],
    # Confiance minimale moyenne (0-1) des mots reconnus.
    "min_confidence": 0.60,
    # Pause de détection après un déclenchement (secondes).
    "cooldown": 8.0,
    # URL ouverte dans Claude desktop au déclenchement ("" = juste focus).
    "open_url": "claude://claude.ai/new",
    # Délai entre l'ouverture de Claude et l'envoi du raccourci micro.
    "focus_delay": 1.5,
    # Clic automatique sur l'icône « onde sonore » (mode vocal) de Claude desktop,
    # retrouvée par image. Calibrer une fois : disclaude.py --calibrate
    "voice_click": True,
    "voice_button_image": str(Path.home() / ".config" / "disclaude" / "voice_button.png"),
    # Score minimal de ressemblance (0-1) et temps max de recherche (s).
    "voice_match_threshold": 0.8,
    "voice_find_timeout": 8.0,
    # Raccourci xdotool qui active le micro dans Claude ("" = aucun).
    # Exemples : "ctrl+shift+v", "super+v", "F9".
    "mic_shortcut": "",
    # Réponse vocale à la détection ("" = aucune).
    "reply": "",
    # Commande de synthèse vocale ; {text} est remplacé par la réponse.
    # La commande doit bloquer jusqu'à la fin de la phrase.
    "tts_cmd": ["spd-say", "-l", "fr", "-w", "{text}"],
    # Son joué à la détection si pas de réponse vocale ("" = aucun).
    "sound": "/usr/share/sounds/freedesktop/stereo/message-new-instant.oga",
    "notify": True,
    "model_dir": str(HERE / "model"),
    # Périphérique ALSA de capture ("default" = PipeWire/Pulse par défaut).
    "device": "default",
}


def log(msg: str) -> None:
    print(f"[disClaude {time.strftime('%H:%M:%S')}] {msg}", flush=True)


def load_config(path: Path) -> dict:
    cfg = dict(DEFAULTS)
    if path.exists():
        with path.open("rb") as f:
            cfg.update(tomllib.load(f))
    return cfg


def claude_window_ids() -> list[str]:
    out = subprocess.run(
        ["xdotool", "search", "--onlyvisible", "--class", WINDOW_CLASS],
        capture_output=True, text=True,
    ).stdout
    return out.split()


def run_quiet(cmd: list[str]) -> None:
    subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)


def speak(cfg: dict) -> None:
    """Réponse vocale, bloquante : le micro de Claude ne doit pas l'entendre."""
    if cfg["reply"] and cfg["tts_cmd"] and shutil.which(cfg["tts_cmd"][0]):
        subprocess.run([a.replace("{text}", cfg["reply"]) for a in cfg["tts_cmd"]],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    elif cfg["sound"] and shutil.which("pw-play") and Path(cfg["sound"]).exists():
        run_quiet(["pw-play", cfg["sound"]])


def window_exists(wid: str) -> bool:
    return subprocess.run(["xdotool", "getwindowname", wid],
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def terminal_window_ids(cfg: dict) -> set[str]:
    out = subprocess.run(["xdotool", "search", "--onlyvisible", "--class", cfg["terminal_class"]],
                         capture_output=True, text=True).stdout
    return set(out.split())


def trigger_cli(cfg: dict) -> None:
    """Ouvre (ou réutilise) un terminal avec la CLI claude et lance la dictée /voice tap."""
    global CLI_WINDOW
    if CLI_WINDOW and window_exists(CLI_WINDOW):
        speak(cfg)
        subprocess.run(["xdotool", "windowactivate", "--sync", CLI_WINDOW],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.3)
    else:
        before = terminal_window_ids(cfg)
        cwd = os.path.expanduser(cfg["cli_cwd"])
        cli_cmd = cfg["cli_cmd"] or [
            os.environ.get("SHELL", "/bin/bash"), "-ic",
            'claude || { echo; echo "claude a échoué — Entrée pour fermer"; read; }']
        run_quiet(["gnome-terminal", f"--working-directory={cwd}", "--"] + cli_cmd)
        t0 = time.time()
        speak(cfg)
        new: set[str] = set()
        while time.time() - t0 < 10:
            new = terminal_window_ids(cfg) - before
            if new:
                break
            time.sleep(0.3)
        if not new:
            log("terminal Claude introuvable")
            return
        CLI_WINDOW = sorted(new)[-1]
        # Laisser la CLI démarrer avant d'appuyer sur Espace.
        remaining = cfg["cli_start_delay"] - (time.time() - t0)
        if remaining > 0:
            time.sleep(remaining)
        subprocess.run(["xdotool", "windowactivate", "--sync", CLI_WINDOW],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.3)
    if not window_exists(CLI_WINDOW):
        log("la CLI claude s'est fermée (vérifiez cli_cmd)")
        CLI_WINDOW = ""
        return
    subprocess.run(["xdotool", "key", "--clearmodifiers",
                    cfg["cli_voice_key"]])
    log(f"dictée CLI lancée ({cfg['cli_voice_key']})")


def window_geometry(wid: str) -> tuple[int, int, int, int]:
    out = subprocess.run(["xdotool", "getwindowgeometry", "--shell", wid],
                         capture_output=True, text=True).stdout
    g = dict(line.split("=", 1) for line in out.split() if "=" in line)
    return int(g["X"]), int(g["Y"]), int(g["WIDTH"]), int(g["HEIGHT"])


def mouse_location() -> tuple[int, int]:
    out = subprocess.run(["xdotool", "getmouselocation", "--shell"],
                         capture_output=True, text=True).stdout
    g = dict(line.split("=", 1) for line in out.split() if "=" in line)
    return int(g["X"]), int(g["Y"])


_SCREEN = None


def grab_bgr(bbox: tuple[int, int, int, int]):
    """Capture d'une zone de l'écran (x1, y1, x2, y2) en image BGR."""
    global _SCREEN
    import mss
    import numpy as np
    if _SCREEN is None:
        _SCREEN = mss.MSS()
    x1, y1, x2, y2 = bbox
    shot = _SCREEN.grab({"left": x1, "top": y1, "width": x2 - x1, "height": y2 - y1})
    return np.ascontiguousarray(np.array(shot)[:, :, :3])


def voice_pos_path(cfg: dict) -> Path:
    return Path(cfg["voice_button_image"]).with_suffix(".json")


def load_voice_pos(cfg: dict) -> dict | None:
    try:
        return json.loads(voice_pos_path(cfg).read_text())
    except (OSError, ValueError):
        return None


def save_voice_pos(cfg: dict, dx: int, dy: int, w: int, h: int) -> None:
    voice_pos_path(cfg).write_text(json.dumps({"dx": dx, "dy": dy, "w": w, "h": h}))


def click_voice_button(cfg: dict, wid: str, t_open: float, cold: bool) -> bool:
    """Retrouve l'icône mode vocal dans la fenêtre Claude (par image) et clique dessus.

    Position connue (même taille de fenêtre) : on ne cherche que dans une petite zone
    autour d'elle, dès 0,3 s. L'icône d'une ancienne conversation est ailleurs, donc
    elle n'est pas cliquée par erreur. Sinon : recherche dans toute la fenêtre.
    """
    import cv2
    tmpl = cv2.imread(cfg["voice_button_image"])
    if tmpl is None:
        log("icône mode vocal non calibrée (lancez : disclaude.py --calibrate)")
        return False
    th, tw = tmpl.shape[:2]
    pos = load_voice_pos(cfg)
    x, y, w, h = window_geometry(wid)
    known = bool(pos) and (pos["w"], pos["h"]) == (w, h)
    # Laisser la nouvelle conversation remplacer l'ancienne page.
    wait = t_open + (0.3 if known else 1.2) - time.time()
    if wait > 0:
        time.sleep(wait)
    deadline = time.time() + cfg["voice_find_timeout"] + (15 if cold else 0)
    best = 0.0
    while time.time() < deadline:
        x, y, w, h = window_geometry(wid)
        if known:
            m = 60  # marge autour de la position connue
            rx, ry = x + pos["dx"] - tw // 2 - m, y + pos["dy"] - th // 2 - m
            roi = (rx, ry, rx + tw + 2 * m, ry + th + 2 * m)
        else:
            roi = (x, y, x + w, y + h)
        res = cv2.matchTemplate(grab_bgr(roi), tmpl, cv2.TM_CCOEFF_NORMED)
        _, best, _, (mx, my) = cv2.minMaxLoc(res)
        if best >= cfg["voice_match_threshold"]:
            cx, cy = roi[0] + mx + tw // 2, roi[1] + my + th // 2
            ox, oy = mouse_location()
            subprocess.run(["xdotool", "mousemove", str(cx), str(cy), "click", "1",
                            "mousemove", str(ox), str(oy)])
            save_voice_pos(cfg, cx - x, cy - y, w, h)
            log(f"mode vocal activé en {time.time() - t_open:.2f} s "
                f"(clic {cx},{cy}, score {best:.2f})")
            return True
        time.sleep(0.03)
    log(f"icône mode vocal introuvable (meilleur score {best:.2f})")
    return False


def calibrate(cfg: dict, radius: int = 16) -> int:
    """Mémorise l'image de l'icône mode vocal sous la souris."""
    print("Ouvrez une nouvelle conversation dans Claude desktop et posez la souris\n"
          "au centre de l'icône « onde sonore » (en bas à droite de la zone de saisie).")
    for i in range(5, 0, -1):
        print(f"  capture dans {i} s…", flush=True)
        time.sleep(1)
    mx, my = mouse_location()
    # Éloigner la souris pour capturer l'icône sans l'effet de survol.
    subprocess.run(["xdotool", "mousemove", str(mx), str(max(0, my - 250))])
    time.sleep(0.6)
    import cv2
    img = grab_bgr((mx - radius, my - radius, mx + radius, my + radius))
    subprocess.run(["xdotool", "mousemove", str(mx), str(my)])
    out = Path(cfg["voice_button_image"])
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), img)
    print(f"Icône enregistrée : {out}")
    # Vérification : l'icône doit être retrouvée dans la fenêtre Claude.
    wids = claude_window_ids()
    if wids:
        x, y, w, h = window_geometry(wids[-1])
        res = cv2.matchTemplate(grab_bgr((x, y, x + w, y + h)), img, cv2.TM_CCOEFF_NORMED)
        _, best, _, (bx, by) = cv2.minMaxLoc(res)
        print(f"Vérification : retrouvée à {x + bx + radius},{y + by + radius} (score {best:.2f})")
        if best >= cfg["voice_match_threshold"]:
            save_voice_pos(cfg, bx + radius, by + radius, w, h)
    return 0


def trigger_desktop(cfg: dict) -> None:
    # Ouvrir Claude pendant que la voix parle (gain de temps).
    was_running = bool(claude_window_ids())
    cmd = ["claude-desktop"] + ([cfg["open_url"]] if cfg["open_url"] else [])
    t_open = time.time()
    run_quiet(cmd)
    speak(cfg)

    # Attendre la fenêtre (démarrage à froid : jusqu'à 20 s).
    deadline = time.time() + (20 if not was_running else 5)
    wids: list[str] = []
    while time.time() < deadline:
        wids = claude_window_ids()
        if wids:
            break
        time.sleep(0.3)
    if not wids:
        log("fenêtre Claude introuvable")
        return

    subprocess.run(["xdotool", "windowactivate", "--sync", wids[-1]],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    if cfg["voice_click"]:
        click_voice_button(cfg, wids[-1], t_open, cold=not was_running)
    if cfg["mic_shortcut"]:
        time.sleep(cfg["focus_delay"] if was_running else cfg["focus_delay"] + 2)
        subprocess.run(["xdotool", "key", "--clearmodifiers", cfg["mic_shortcut"]])
        log(f"raccourci micro envoyé : {cfg['mic_shortcut']}")


def trigger(cfg: dict) -> None:
    log(f"wake word détecté → activation ({cfg['target']})")
    if cfg["notify"] and shutil.which("notify-send"):
        run_quiet(["notify-send", "-a", "disClaude", "-t", "2000",
                   "Claude", cfg["reply"] or "Je vous écoute…"])
    if cfg["target"] == "cli":
        trigger_cli(cfg)
    else:
        trigger_desktop(cfg)


def match(result: dict, cfg: dict) -> bool:
    text = result.get("text", "").strip()
    if not text:
        return False
    words = result.get("result", [])
    conf = sum(w.get("conf", 0) for w in words) / len(words) if words else 0
    hit = any(p in text for p in cfg["phrases"])
    if hit:
        log(f"entendu « {text} » (confiance {conf:.2f})")
    return hit and conf >= cfg["min_confidence"]


def build_recognizer(model: Model, cfg: dict) -> KaldiRecognizer:
    # Grammaire restreinte : seulement les phrases cibles + « bruit ».
    grammar = json.dumps(cfg["phrases"] + ["[unk]"], ensure_ascii=False)
    rec = KaldiRecognizer(model, SAMPLE_RATE, grammar)
    rec.SetWords(True)
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("-c", "--config", type=Path,
                    default=Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
                    / "disclaude" / "config.toml")
    ap.add_argument("--test-trigger", action="store_true",
                    help="déclenche l'action une fois, sans écouter le micro")
    ap.add_argument("--calibrate", action="store_true",
                    help="mémorise l'icône mode vocal de Claude desktop (souris dessus)")
    ap.add_argument("--dry-run", action="store_true",
                    help="écoute et affiche les détections sans lancer Claude")
    args = ap.parse_args()

    cfg = load_config(args.config)
    if args.calibrate:
        return calibrate(cfg)
    if args.test_trigger:
        trigger(cfg)
        return 0

    SetLogLevel(-1)
    model_dir = Path(cfg["model_dir"])
    if not model_dir.exists():
        log(f"modèle Vosk absent : {model_dir} (lancez install.sh)")
        return 1
    model = Model(str(model_dir))
    rec = build_recognizer(model, cfg)

    arecord = subprocess.Popen(
        ["arecord", "-q", "-D", cfg["device"], "-f", "S16_LE", "-r", str(SAMPLE_RATE),
         "-c", "1", "-t", "raw"],
        stdout=subprocess.PIPE,
    )
    log("à l'écoute… dites « Dis Carlos »")
    mute_until = 0.0
    try:
        while True:
            data = arecord.stdout.read(4000)  # 125 ms
            if not data:
                log("flux micro interrompu")
                return 1
            if time.time() < mute_until:
                continue
            if rec.AcceptWaveform(data):
                result = json.loads(rec.Result())
                if args.dry_run and result.get("text"):
                    log(f"son capté : « {result['text']} »")
                if match(result, cfg):
                    if args.dry_run:
                        log("DÉTECTION (dry-run)")
                    else:
                        trigger(cfg)
                    mute_until = time.time() + cfg["cooldown"]
                    rec = build_recognizer(model, cfg)
    except KeyboardInterrupt:
        return 0
    finally:
        arecord.terminate()


if __name__ == "__main__":
    sys.exit(main())
