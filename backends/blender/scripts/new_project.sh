#!/bin/bash
# 从模板创建 blender 后端项目：new_project.sh <目标目录> <slug>
#
# 与 manim 后端的 new_project.sh 同构（同一套骨架哲学：common/ + scenes/ + scripts/），
# 差异：渲染器是 blender 的 bpy，不是 manim；不需要 uv venv（bpy 用 blender 自带 Python）。
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)      # backends/blender/
TEMPLATE=$HERE/template
DEST=$1; SLUG=${2:-video}
[ -n "$DEST" ] || { echo "usage: new_project.sh <dest_dir> <slug>"; exit 1; }
[ -d "$TEMPLATE/common" ] || { echo "找不到模板（$TEMPLATE 不像 blender template/）"; exit 1; }
case "$SLUG" in
  ''|*[!A-Za-z0-9_-]*) echo "slug 只能用字母/数字/-/_，收到：$SLUG"; exit 1;;
esac

source "$HERE/scripts/env.sh"

mkdir -p "$DEST"
rsync -a --exclude '__pycache__' --exclude fin_frames --exclude media --exclude renders \
      --exclude '.frame_offsets.json' "$TEMPLATE/" "$DEST/"

# 后端脚本复制进项目（它们用 dirname($0)/.. 定位项目根）
mkdir -p "$DEST/scripts"
for s in render.sh preview.sh still.sh test_render.sh env.sh gen_frame_offsets.py \
         assemble_frames.py preview_blend.sh preview_blend_build.py \
         _preview_export_one.py preview_open.sh _preview_view.py; do
  cp "$HERE/scripts/$s" "$DEST/scripts/"
done
# core/ 的中性脚本（tts_build / motion_check / frame_metrics / sheet）
CORE=${VIDEO_CRAFT_CORE:-$(cd "$HERE/../.." && pwd)/core}
if [ -d "$CORE" ]; then
  for s in tts_build.py render_storyboard.py motion_check.py frame_metrics.py \
           sheet.py spot_qc.py probe_flatness.py; do
    [ -f "$CORE/$s" ] && cp "$CORE/$s" "$DEST/scripts/"
  done
else
  echo "⚠ 找不到 core/（$CORE）——中性脚本未复制，请手动拷贝 core/*.py 到 $DEST/scripts/"
fi

mkdir -p "$DEST/script" "$DEST/research" "$DEST/qc" "$DEST/renders"
cat > "$DEST/config.json" <<EOF
{"slug": "$SLUG", "lang": "zh", "backend": "blender"}
EOF

# 环境自检（不阻断： blender 装没装都能建项目，只是渲不了）
if [ -z "${BLENDER_BIN:-}" ] || [ ! -x "$BLENDER_BIN" ]; then
  echo "⚠ 未检测到 blender —— 项目已建好，但渲染前需：brew install --cask blender"
  echo "   详见 backends/blender/README.md 零节。"
else
  echo "blender: $BLENDER_BIN"
  "$BLENDER_BIN" --background --python-expr "import bpy; print('  bpy', bpy.app.version_string)" 2>&1 | grep -E "bpy|Error" || true
fi
# 中文字体提示（不阻断）：blender 文本对象靠系统字体，缺 Noto Sans SC 中文会成方框
if ! ls /Library/Fonts/NotoSansSC* >/dev/null 2>&1 && \
   ! ls "$HOME/Library/Fonts/"*NotoSansSC* >/dev/null 2>&1; then
  echo "  ⚠ 未找到 Noto Sans SC 字体——中文文本会渲染成方框。修：brew install --cask font-noto-sans-sc"
fi

echo "project ready: $DEST (slug=$SLUG, backend=blender)"
echo "  bpy 用 blender 自带 Python（不是 venv）；场景: scenes/OBxx.py；渲染: scripts/render.sh"
