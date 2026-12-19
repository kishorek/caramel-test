#!/usr/bin/env bash
# Clone Caramel-2, install its Python deps, and download the weights.
set -euo pipefail

cd "$(dirname "$0")/.."

if [[ "$(uname -s)" != "Darwin" || "$(uname -m)" != "arm64" ]]; then
  echo "Caramel-2 is built for Macs with Apple Silicon." >&2
  exit 1
fi

for tool in git uv ffmpeg; do
  if ! command -v "$tool" >/dev/null 2>&1; then
    echo "Missing $tool. Install it with Homebrew, then run this again." >&2
    exit 1
  fi
done

if [[ ! -f vendor/caramel-2/caramel.py ]]; then
  mkdir -p vendor
  git clone --depth 1 https://github.com/naklecha/caramel-2.git vendor/caramel-2
fi

uv sync

if [[ ! -f vendor/caramel-2/weights/model.safetensors ]]; then
  uv run hf download naklecha/caramel-2 \
    config.json tokenizer.json model.safetensors vocoder.safetensors voices.safetensors \
    --local-dir vendor/caramel-2/weights
fi

echo "Ready. Render the sample with:"
echo "  uv run render.py scenes/it_works.json --best-of 1 --play"
