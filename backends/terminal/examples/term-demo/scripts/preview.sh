#!/usr/bin/env bash
# 前 N 秒样片（确认点 4 用）：preview.sh [秒数=30] [起始秒=0]
# 直接从成片按帧裁（terminal 没有「低画质快渲」概念——帧是逐张画的，
# 裁片段比重渲便宜得多）。成片不存在时自动先 render.sh。
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"

PY=${PY:-$HOME/.venvs/video-craft/bin/python}
command -v "$PY" >/dev/null 2>&1 || PY=python3
command -v ffmpeg >/dev/null 2>&1 || { echo "缺 ffmpeg：brew install ffmpeg"; exit 1; }

SEC=${1:-30}; FROM=${2:-0}
SLUG=$($PY -c "import json;print(json.load(open('config.json'))['slug'])")
V=${VER:-v1}
A=$((FROM * 30)); B=$((A + SEC * 30 - 1))
mkdir -p renders
OUTF="renders/${SLUG}_preview_${FROM}-$((FROM + SEC))s.mp4"
SRC="renders/${SLUG}_${V}.mp4"

if [ ! -s "$SRC" ]; then
  echo "$SRC 不存在，先整片渲染…"
  VER="$V" bash scripts/render.sh
fi
[ -s "$SRC" ] || { echo "PREVIEW FAILED: 没有 $SRC"; exit 1; }

ffmpeg -v error -y -i "$SRC" -vf "select='between(n\,$A\,$B)',setpts=N/30/TB" \
  -frames:v $((B - A + 1)) -c:v libx264 -pix_fmt yuv420p "$OUTF"
[ -s "$OUTF" ] || { echo "PREVIEW FAILED"; exit 1; }
echo "$OUTF"
