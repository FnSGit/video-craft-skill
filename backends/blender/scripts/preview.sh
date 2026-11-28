#!/bin/bash
# 前 N 秒样片（确认点 4 用）：preview.sh [秒数=30] [起始秒=0]
# 强制 EEVEE + preview 采样 + 640×360：样片阶段要的是「几秒内看到节奏」，
# 不是画质。用户确认风格后再用 render.sh 出 1280×720 终片。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
source "$ROOT/scripts/env.sh"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

SEC=${1:-30}; FROM=${2:-0}
A=$((FROM * 30)); B=$((A + SEC * 30 - 1))
SLUG=$(python3 -c "import json;print(json.load(open('config.json'))['slug'])" 2>/dev/null || echo video)
OUTF="renders/${SLUG}_preview_${FROM}-$((FROM + SEC))s.mp4"
mkdir -p renders

SCENES=$(find scenes -maxdepth 1 -name 'OB*.py' 2>/dev/null | sed 's|scenes/||; s|\.py$||' | sort || true)
[ -n "$SCENES" ] || { echo "scenes/ 下没有 OB*.py"; exit 1; }

rm -rf renders/prev && mkdir -p renders/prev
for S in $SCENES; do
  VC_ENGINE=eevee VC_QUALITY=preview VC_RESOLUTION=640x360 \
    VC_FRAMES_OUT="renders/prev/$S/f_####" \
    "$BLENDER_BIN" --background --python "scenes/$S.py" || {
    echo "PREVIEW FAILED: $S"
    exit 1
  }
done

# 裁出前 N 秒（按帧号）
LIST=renders/prev/list.txt
: > "$LIST"
for S in $SCENES; do
  for f in "renders/prev/$S"/f_*.jpg; do
    [ -f "$f" ] && echo "file '$ROOT/$f'" >> "$LIST"
  done
done
ffmpeg -v error -y -f concat -safe 0 -i "$LIST" -r 30 -c:v libx264 -pix_fmt yuv420p -crf 20 renders/_all_prev.mp4
ffmpeg -v error -y -i renders/_all_prev.mp4 -vf "select='between(n\,$A\,$B)',setpts=N/30/TB" \
  -frames:v $((B - A + 1)) -c:v libx264 -pix_fmt yuv420p "$OUTF"
[ -s "$OUTF" ] || { echo "PREVIEW FAILED"; exit 1; }
echo "$OUTF"
