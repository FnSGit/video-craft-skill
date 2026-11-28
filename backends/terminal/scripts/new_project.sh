#!/usr/bin/env bash
# 从模板创建 terminal 教学片项目：new_project.sh <目标目录> [slug]
set -euo pipefail
HERE=$(cd "$(dirname "$0")/.." && pwd)          # backends/terminal/
TEMPLATE=$HERE/template
DEST=$1; SLUG=${2:-term-demo}
[ -n "$DEST" ] || { echo "usage: new_project.sh <dest_dir> [slug]"; exit 1; }
[ -f "$TEMPLATE/script/narration.txt" ] || { echo "找不到模板（$TEMPLATE 不像 terminal template/）"; exit 1; }
case "$SLUG" in
  ''|*[!A-Za-z0-9_-]*) echo "slug 只能用字母/数字/-/_，收到：$SLUG"; exit 1;;
esac
mkdir -p "$DEST"
cp -R "$TEMPLATE/." "$DEST/"
rm -f "$DEST/README.md"                        # 模板说明不进项目

mkdir -p "$DEST/scripts"
for s in record.sh render.sh preview.sh still.sh cast2frames.py tts_refit.py; do
  cp "$HERE/scripts/$s" "$DEST/scripts/"
done
# core/ 的中性脚本（不改 core，只是拷进项目方便 cd 后一把跑）
CORE=${VIDEO_CRAFT_CORE:-$(cd "$HERE/../.." && pwd)/core}
if [ -d "$CORE" ]; then
  for s in tts_build.py render_storyboard.py motion_check.py frame_metrics.py sheet.py; do
    [ -f "$CORE/$s" ] && cp "$CORE/$s" "$DEST/scripts/"
  done
else
  echo "⚠ 找不到 core/（$CORE）——中性脚本未复制，请手动拷贝 core/*.py 到 $DEST/scripts/"
fi

mkdir -p "$DEST/script" "$DEST/casts" "$DEST/recordings" \
         "$DEST/research" "$DEST/qc" "$DEST/renders"
cat > "$DEST/config.json" <<EOF
{"slug": "$SLUG", "lang": "zh", "backend": "terminal"}
EOF

# 环境体检（只警告不阻断：缺的项在 README 零节有装法）
MISS=()
command -v asciinema >/dev/null 2>&1 || MISS+=("asciinema(brew install asciinema)")
command -v ffmpeg    >/dev/null 2>&1 || MISS+=("ffmpeg(brew install ffmpeg)")
PY=${PY:-$HOME/.venvs/video-craft/bin/python}
if command -v "$PY" >/dev/null 2>&1; then
  "$PY" -c "import pyte" >/dev/null 2>&1 || MISS+=("pyte(uv pip install --python $PY pyte)")
  [ -f "$HOME/Library/Fonts/FiraCode-Regular.ttf" ] || MISS+=("font-fira-code(brew install --cask font-fira-code)")
  [ -f "$HOME/Library/Fonts/NotoSansSC[wght].ttf" ] || MISS+=("font-noto-sans-sc(brew install --cask font-noto-sans-sc)")
else
  MISS+=("venv ~/.venvs/video-craft(见 README 零节)")
fi
if [ ${#MISS[@]} -gt 0 ]; then
  echo "⚠ 缺依赖：${MISS[*]}"
  echo "  详见 backends/terminal/README.md 零节（安装命令 + 实测坑）"
fi

echo "project ready: $DEST (slug=$SLUG, backend=terminal)"
echo "  写解说词: script/narration.txt → scripts/tts_build.py"
echo "  写命令:   recordings/commands.sh → scripts/record.sh <名>"
echo "  分镜:     script/storyboard_src.md → scripts/render_storyboard.py"
echo "  渲染:     scripts/render.sh"
