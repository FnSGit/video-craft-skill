#!/bin/bash
# 生成「可交互预览」的 Blender 工程：renders/<slug>_preview.blend
# 用法：bash scripts/preview_blend.sh [镜头名=OB03]
#
# 打开方式：Blender 双击 renders/<slug>_preview.blend —— 视口直接是成片画面
# （RENDERED 着色 + 相机视角），空格键播放当前镜头；「渲染 → 播放动画」播整片。
#
# ⚠ 本脚本把 14 个镜头各导出一个 .blend 再 append 到一个工程：
#   `TimedScene.setup()` 的 clear_scene() 是全局 bpy.data 删除，同进程建多个
#   镜头会把前面的删光（实测只剩最后一个有物体、其余无相机）。详见
#   scripts/preview_blend_build.py 文件头。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
source "$ROOT/scripts/env.sh"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

export VC_PREVIEW_SCENE="${1:-${VC_PREVIEW_SCENE:-}}"
"$BLENDER_BIN" --background --factory-startup --python scripts/preview_blend_build.py
