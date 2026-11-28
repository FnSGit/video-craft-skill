#!/bin/bash
# 低分辨率快渲单个场景：test_render.sh <场景: OB01> [秒数=5]
# 验证场景能跑、语法没错、动画播得完，几秒完成。
# 用 640×360 + EEVEE preview 采样（16），不改帧率（帧率改了帧预算就失真，manim 端踩过）。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
export PYTHONPATH="$ROOT:$ROOT/scripts:${PYTHONPATH:-}"
source "$ROOT/scripts/env.sh"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

S=$1; SEC=${2:-5}
echo "test render $S（$SEC 秒，640x360 eevee-preview）"
[ -n "$S" ] || { echo "usage: test_render.sh <Scene: OB01> [秒数=5]"; exit 1; }
OUT="renders/test_${S}"
rm -rf "$OUT" && mkdir -p "$OUT"

T0=$(date +%s)
VC_ENGINE=eevee VC_QUALITY=preview VC_RESOLUTION=640x360 \
  VC_FRAMES_OUT="$OUT/f_####" \
  "$BLENDER_BIN" --background --python "scenes/$S.py" || {
  echo "FAILED: $S —— 重跑看详细错误："
  echo "  VC_ROOT=$ROOT $BLENDER_BIN --background --python scenes/$S.py"
  exit 1
}
T1=$(date +%s)
N=$(find "$OUT" -type f | wc -l | tr -d ' ')
[ "$N" -gt 0 ] || { echo "FAILED: 没输出帧"; exit 1; }
echo "OK: $OUT ($N frames, $((T1-T0))s, 640x360 eevee-preview)"
