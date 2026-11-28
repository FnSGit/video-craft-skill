#!/usr/bin/env bash
# 整片渲染：VER=v1 scripts/render.sh
#   → renders/<slug>_v1.mp4 + fin_frames/（core/motion_check.py、frame_metrics.py 读这里）
# 与 manim 后端的差异：没有「逐场景渲染再拼接」，画面来自 casts/ 的真实录制，
# 时间重映射 + 逐帧渲染 + 字幕叠加全在 scripts/cast2frames.py 里。
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"

PY=${PY:-}
if [ -z "$PY" ]; then
  for c in "$HOME/.venvs/video-craft/bin/python" python3; do
    command -v "$c" >/dev/null 2>&1 && { PY=$c; break; }
  done
  command -v "$PY" >/dev/null 2>&1 || { echo "缺 Python（带 pyte/pillow/numpy）——见 backends/terminal/README.md 零节"; exit 1; }
fi
command -v ffmpeg >/dev/null 2>&1 || { echo "缺 ffmpeg：brew install ffmpeg"; exit 1; }

V=${VER:-v1}
SLUG=$($PY -c "import json;print(json.load(open('config.json'))['slug'])")
mkdir -p renders

echo "渲染 $SLUG（$V）…"
"$PY" scripts/cast2frames.py --ver "$V"

# 缩略图网格（QC 通读）。⚠ 输出必须在项目内——sheet.py 用相对路径拼图片 src
"$PY" scripts/sheet.py fin_frames "renders/sheet_${V}.html" 60 || true
echo "done: renders/${SLUG}_${V}.mp4 + fin_frames/ ($(ls fin_frames | wc -l) 帧)"
