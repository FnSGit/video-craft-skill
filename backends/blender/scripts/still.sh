#!/bin/bash
# 单帧静图（视觉检查闭环的第一环）：still.sh <场景: OB01> [全片帧号] [输出路径]
#
# blender 的优势就在这：EEVEE 出静图 0.7s/张，agent 可以「渲 still → 看图 → 改」快速迭代。
# 帧号是**全片绝对帧号**（与 timeline.json 同源），内部换算成场景内帧号。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
source "$ROOT/scripts/env.sh"
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

S=$1; F=${2:-1}; OUT=${3:-stills/f_${F}.png}
[ -n "$S" ] || { echo "usage: still.sh <Scene: OB01> [全片帧号] [输出路径.png]"; exit 1; }
mkdir -p "$(dirname "$OUT")"

ENGINE=${VC_ENGINE:-eevee}
QUALITY=${VC_QUALITY:-final}
VC_STILL="$F" VC_STILL_OUT="$OUT" VC_ENGINE="$ENGINE" VC_QUALITY="$QUALITY" \
  "$BLENDER_BIN" --background --python "scenes/$S.py" || {
  echo "STILL FAILED: $S f$F"
  exit 1
}
[ -s "$OUT" ] || { echo "STILL FAILED: 没输出 $OUT"; exit 1; }
echo "$OUT"
