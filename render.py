#!/usr/bin/env python3
"""Render a short dialogue with Caramel-2.

Caramel-2 is more accurate on short lines, so each line is generated on its
own and then placed on a timeline. A negative "gap" starts the next line
before the previous one has finished, which is how the model page makes one
speaker cut the other off.

The model loads once. Weights live next to the cloned caramel.py, which is
where CaramelEngine looks for them.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
CARAMEL_DIR = ROOT / "vendor" / "caramel-2"
WEIGHTS = CARAMEL_DIR / "weights"
sys.path.insert(0, str(CARAMEL_DIR))

from caramel import SAMPLE_RATE, CaramelEngine  # noqa: E402

VOICES = {
    "female": "caramel-2-female",
    "male": "caramel-2-male",
    "caramel-2-female": "caramel-2-female",
    "caramel-2-male": "caramel-2-male",
}
TONES = ("normal", "thinking", "happy", "excited", "serious", "shout")


def die(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def require_setup() -> None:
    if not (CARAMEL_DIR / "caramel.py").is_file():
        die("Caramel-2 is not cloned yet. Run ./scripts/setup.sh")
    if not (WEIGHTS / "model.safetensors").is_file():
        die("The model weights are missing. Run ./scripts/setup.sh")


def resolve_voice(name: str) -> str:
    try:
        return VOICES[name]
    except KeyError:
        die(f"Unknown voice {name!r}. Use female, male, caramel-2-female, or caramel-2-male.")


def resolve_tone(name: str) -> str:
    if name not in TONES:
        die(f"Unknown tone {name!r}. Use one of: {', '.join(TONES)}.")
    return name


def load_scene(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        die(f"{path} is not valid JSON: {exc}")
    if not isinstance(data, dict) or not data.get("lines"):
        die(f"{path} needs a non-empty \"lines\" list.")
    return data


def mix(clips: list[tuple[np.ndarray, float]]) -> np.ndarray:
    """Place each clip after `gap` seconds. A negative gap overlaps the previous clip."""
    placed: list[tuple[int, np.ndarray]] = []
    cursor = 0
    for audio, gap in clips:
        start = max(0, cursor + int(round(gap * SAMPLE_RATE)))
        placed.append((start, audio))
        cursor = start + len(audio)
    total = max((start + len(audio) for start, audio in placed), default=1)
    mixed = np.zeros(total, dtype=np.float32)
    for start, audio in placed:
        end = start + len(audio)
        mixed[start:end] += audio
    peak = float(np.max(np.abs(mixed))) if total else 0.0
    if peak > 0.98:
        mixed *= 0.98 / peak
    return mixed


def read_wav(path: Path) -> np.ndarray:
    audio, rate = sf.read(str(path), dtype="float32")
    if rate != SAMPLE_RATE:
        die(f"{path} is {rate} Hz, expected {SAMPLE_RATE}.")
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return np.ascontiguousarray(audio, dtype=np.float32)


def render_lines(lines: list[dict], out_dir: Path, seed: int, best_of: int, default_gap: float) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    engine = CaramelEngine()
    clips: list[tuple[np.ndarray, float]] = []
    for index, line in enumerate(lines):
        text = str(line.get("text", "")).strip()
        if not text:
            die(f"Line {index + 1} has no text.")
        voice = resolve_voice(str(line.get("voice", "female")))
        tone = resolve_tone(str(line.get("tone", "normal")))
        line_seed = int(line["seed"]) if "seed" in line else seed + index
        speaker = str(line.get("speaker") or voice.removeprefix("caramel-2-"))
        gap = float(line["gap"]) if "gap" in line else (0.0 if index == 0 else default_gap)
        name = f"{index + 1:02d}_{speaker}.wav"
        path, seconds, took = engine.generate(
            text,
            voice=voice,
            style=tone,
            seed=line_seed,
            best_of=best_of,
            output=(out_dir / name).resolve(),
        )
        print(f"{name}  {seconds:.1f}s audio, {took:.1f}s to make  [{voice} / {tone}]  {text}")
        clips.append((read_wav(Path(path)), gap))

    mixed = mix(clips)
    final = out_dir / "dialogue.wav"
    sf.write(str(final), mixed, SAMPLE_RATE, subtype="PCM_24")
    return final


def play(path: Path) -> None:
    subprocess.run(["afplay", str(path)], check=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a Caramel-2 dialogue scene.")
    parser.add_argument("scene", nargs="?", type=Path, help="JSON scene, for example scenes/it_works.json")
    parser.add_argument("--text", help="Speak one line instead of a scene.")
    parser.add_argument("--voice", default="female", help="female or male (default: female).")
    parser.add_argument("--tone", default="normal", help="normal, thinking, happy, excited, serious, or shout.")
    parser.add_argument("--seed", type=int, default=None, help="Seed for the first line. Later lines add 1, 2, 3...")
    parser.add_argument("--best-of", type=int, default=4, choices=(1, 2, 3, 4),
                        help="Takes to generate per line. 1 is about twice as fast. Default: 4.")
    parser.add_argument("-o", "--output", type=Path, help="Directory for the wav files.")
    parser.add_argument("--play", action="store_true", help="Play the finished wav with afplay.")
    args = parser.parse_args()

    if bool(args.scene) == bool(args.text):
        parser.error("pass a scene file or --text, not both")

    require_setup()
    voice = resolve_voice(args.voice)
    tone = resolve_tone(args.tone)

    if args.text:
        seed = 697 if args.seed is None else args.seed
        out_dir = args.output or (ROOT / "output" / "line")
        final = render_lines(
            [{"speaker": "line", "voice": voice, "tone": tone, "text": args.text, "seed": seed}],
            out_dir,
            seed,
            args.best_of,
            0.0,
        )
    else:
        scene_path = args.scene if args.scene.is_absolute() else ROOT / args.scene
        if not scene_path.is_file():
            die(f"No scene at {scene_path}")
        scene = load_scene(scene_path)
        seed = int(scene.get("seed", 697) if args.seed is None else args.seed)
        out_dir = args.output or (ROOT / "output" / scene_path.stem)
        final = render_lines(scene["lines"], out_dir, seed, args.best_of, float(scene.get("gap", 0.35)))

    duration = sf.info(str(final)).duration
    print(f"Saved {final} ({duration:.1f}s)")
    if args.play:
        play(final)


if __name__ == "__main__":
    main()
