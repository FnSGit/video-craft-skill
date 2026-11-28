#!/bin/bash
# blender 后端的环境注入——被 render.sh / preview.sh / still.sh / test_render.sh source。
# 独立成一个文件是因为 blender 有两处必须设对的环境坑（详见 backends/blender/README.md 零节）：
#
#   1. BLENDER_BIN —— Blender 不在默认 PATH（brew cask 装的是 /Applications/Blender.app），
#     但 brew 会链一个 /opt/homebrew/bin/blender。用显式查找兜底，两处都试。
#   2. PYTHONPATH —— bpy 脚本要 import common/（timeline.py / timed_scene.py）。
#     注意 bpy **不能**用 ~/.venvs/video-craft 那个 venv 跑（blender 自带 Python 3.13），
#     core/ 的 QC 脚本才用那个 venv。两个解释器别混。
#
# 可调：BLENDER_BIN / VC_FONT_DIR 指向别处。

export PATH="/opt/homebrew/bin:$PATH"

# --- Blender 可执行文件 ---
if [ -n "${BLENDER_BIN:-}" ] && [ -x "$BLENDER_BIN" ]; then
  : # 用户显式指定，优先
elif command -v blender >/dev/null 2>&1; then
  BLENDER_BIN=$(command -v blender)
elif [ -x "/Applications/Blender.app/Contents/MacOS/Blender" ]; then
  BLENDER_BIN="/Applications/Blender.app/Contents/MacOS/Blender"
else
  echo "⚠ 找不到 blender —— 先装：brew install --cask blender（约 1.5G）" >&2
  echo "  详见 backends/blender/README.md 零节" >&2
fi
export BLENDER_BIN

# --- 中文字体（blender 的文本对象靠系统字体；缺了中文渲染成方框/空白）---
# 与 manim 后端同一组：font-noto-sans-sc + font-fira-code
if [ "${VC_ENV_VERBOSE:-1}" = 1 ] && [ -t 2 ]; then
  _miss=()
  [ -x "$BLENDER_BIN" ] || _miss+=(blender)
  if [ ${#_miss[@]} -gt 0 ]; then
    echo "⚠ blender 环境缺: ${_miss[*]} —— 详见 backends/blender/README.md 零节" >&2
  fi
fi
