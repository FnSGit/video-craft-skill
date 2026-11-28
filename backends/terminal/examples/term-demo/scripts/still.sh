#!/usr/bin/env bash
# 单帧静图：still.sh <帧号> [输出目录]
# 直接从 fin_frames/ 拷（terminal 的帧就是逐张存的，没有「重渲一帧」的概念）。
# 帧号 1 起，与 core/timeline.json 一致。
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"

N=${1:-}
OUT=${2:-stills}
[ -n "$N" ] || { echo "usage: still.sh <frame_no> [out_dir]"; exit 1; }
case "$N" in ''|*[!0-9]*) echo "帧号必须是正整数，收到：$N"; exit 1;; esac

SRC="fin_frames/f_$(printf %04d "$N").jpg"
if [ ! -f "$SRC" ]; then
  # fin_frames 被 --no-frames 删过 → 从成片抽
  PY=${PY:-$HOME/.venvs/video-craft/bin/python}
  command -v "$PY" >/dev/null 2>&1 || PY=python3
  SLUG=$($PY -c "import json;print(json.load(open('config.json'))['slug'])")
  MP4="renders/${SLUG}_${VER:-v1}.mp4"
  [ -s "$MP4" ] || { echo "找不到 $SRC，也没有 $MP4——先 scripts/render.sh"; exit 1; }
  mkdir -p "$OUT"
  ffmpeg -v error -y -i "$MP4" -vf "select='eq(n\,$((N - 1)))'" -frames:v 1 "$OUT/f_$(printf %04d "$N").jpg"
  echo "$OUT/f_$(printf %04d "$N").jpg"
  exit 0
fi
mkdir -p "$OUT"
cp "$SRC" "$OUT/f_$(printf %04d "$N").jpg"
echo "$OUT/f_$(printf %04d "$N").jpg"
