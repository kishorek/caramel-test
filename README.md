# Caramel sample

A small dialogue renderer for [Caramel-2](https://cloudy.so/caramel), the offline text-to-speech model from [Cloudy](https://cloudy.so). Two English voices, six tones, and pauses you write into the line. It runs on a Mac with Apple Silicon. No API key and no network once the weights are downloaded.

The model code stays in the upstream repo (`vendor/caramel-2`). This project loads `CaramelEngine` once and asks it to say each line.

## Setup

You need `git`, `uv`, and `ffmpeg` (`brew install uv ffmpeg` if either is missing), about 4 GB of disk, and an Apple Silicon Mac.

```bash
./scripts/setup.sh
```

That clones [naklecha/caramel-2](https://github.com/naklecha/caramel-2), syncs the uv project (Python 3.12), and downloads the weights (about 2.4 GB) into `vendor/caramel-2/weights`.

Dependencies live in `pyproject.toml`. They match Caramel-2's pins except SciPy, which is 1.18.1. The 1.15.3 wheel fails to load on this macOS.

## Render the sample

`scenes/it_works.json` is a five-line phone call. It uses both voices, a hesitation, a `<p:500>` pause, and one line that starts a quarter-second early so Lea cuts Sam off.

```bash
uv run render.py scenes/it_works.json --play
```

Wav files land in `output/it_works/`: one file per line, plus `dialogue.wav`.

`--best-of 1` makes a single take and is about twice as fast. The default makes four takes and keeps the cleanest, which is what Caramel-2 does on its own.

One line, no scene file:

```bash
uv run render.py --text "Hey, um... I'm Caramel. This is actually my voice." --tone happy --play
```

## Write your own scene

Copy `scenes/it_works.json`. Keep each line to one or two sentences. Write numbers out as words. Caramel only speaks English.

| Field | Meaning |
| --- | --- |
| `voice` | `female` or `male` |
| `tone` | `normal`, `thinking`, `happy`, `excited`, `serious`, `shout` |
| `text` | What they say. `um`, `...`, and repeated words are spoken as written. |
| pause | `<p:200>`, `<p:500>`, or `<p:900>` inside `text`. These are hints, so the length changes from take to take. |
| `gap` | Seconds of silence before this line. A negative value overlaps the line before it. |
| `seed` | Optional. Another number gives a different take. |

Laughs and breaths show up on their own when the line calls for them. There is no tag for them.

## Call the engine yourself

```python
import sys
from pathlib import Path

sys.path.insert(0, "vendor/caramel-2")
from caramel import CaramelEngine

engine = CaramelEngine()
path, seconds, took = engine.generate(
    "Honestly, you can make me say anything.",
    voice="caramel-2-female",
    style="happy",
    output=Path("output/line.wav").resolve(),  # relative paths are saved inside vendor/caramel-2/generations
)
```

`engine.stream(text, voice)` yields 48 kHz mono chunks while the line is still being made. Streaming always uses the normal tone and a single take.

Upstream also ships a local page. Run `uv run python vendor/caramel-2/web.py` and open http://127.0.0.1:7860.

## Credit

Caramel-2 is Apache 2.0. Built by Naklecha on [Cloudy](https://cloudy.so). Model: [huggingface.co/naklecha/caramel-2](https://huggingface.co/naklecha/caramel-2). Code: [github.com/naklecha/caramel-2](https://github.com/naklecha/caramel-2).
