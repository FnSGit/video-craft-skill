#!/bin/bash
# 在 Blender GUI 里打开可交互预览工程（**带窗口启动**，不是 batch 渲图）。
#
# 用法：
#   bash scripts/preview_open.sh                # 打开首个镜头的相机视角
#   bash scripts/preview_open.sh OB03 448       # 指定镜头 + 帧号（场景内帧）
#   bash scripts/preview_open.sh VIDEO_EDIT 1283   # 整片剪辑台（VSE 场景）
#
# 前提：先跑 `bash scripts/preview_blend.sh` 生成 renders/<slug>_preview.blend。
#
# ⚠ 为什么必须带窗口：视口 shading=RENDERED 与 SpaceSequenceEditor 的 View2D
#   都只在 GUI 会话里能设对 —— headless 下设了存盘重开是 SOLID / 黑网格。
#   所以工程本身保证「打开 = 相机视角能看见画面」，本脚本再把着色调到
#   RENDERED（会话内生效，看得见成片级别的画面）。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
source "$ROOT/scripts/env.sh"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

SLUG=$(python3 -c "import json;print(json.load(open('config.json'))['slug'])" 2>/dev/null || echo video)
BLEND="renders/${SLUG}_preview.blend"
[ -f "$BLEND" ] || { echo "缺 $BLEND —— 先跑 bash scripts/preview_blend.sh"; exit 1; }

# 首个镜头名（.frame_offsets.json 的第一项）
FIRST=$(python3 -c "import json;print(sorted(json.load(open('.frame_offsets.json')))[0])" 2>/dev/null || echo "")
SCENE=${1:-$FIRST}
FRAME=${2:-}

if [ -n "$FRAME" ]; then ARGS=(-- "$SCENE" "$FRAME"); else ARGS=(-- "$SCENE"); fi
"$BLENDER_BIN" "$BLEND" --python scripts/_preview_view.py "${ARGS[@]}"
