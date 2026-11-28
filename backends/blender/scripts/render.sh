#!/bin/bash
# 整片渲染：VC_ENGINE=eevee|cycles VER=v1 scripts/render.sh
#   → renders/<slug>_v1.mp4 + fin_frames/（供 core/motion_check.py、core/frame_metrics.py 读）
#
# 引擎选择（这是 blender 后端与 manim/remotion 最大的差异）：
#   eevee（默认）  实时光栅，秒级/帧 → 预览、QC 迭代、确认点 4 样片
#   cycles          CPU 路径追踪，分钟/帧 → 仅终片（README 有实测耗时）
# 默认 eevee 是**设计决策**：blender 的 Cycles 在 1280×720@64samples 上
# 单帧就要 ~5s，一条 30 秒片 = 900 帧 = 75 分钟起步。用 EEVEE 迭代，终片再上 Cycles。
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"
source "$ROOT/scripts/env.sh"          # BLENDER_BIN 等（见该文件注释）
export PYTHONPATH="$ROOT:${PYTHONPATH:-}"
export VC_ROOT="$ROOT"

[ -x "${BLENDER_BIN:-}" ] || { echo "找不到 blender——先 brew install --cask blender"; exit 1; }

ENGINE=${VC_ENGINE:-eevee}
QUALITY=${VC_QUALITY:-final}
V=${VER:-v1}
SLUG=$(${PY:-python3} -c "import json;print(json.load(open('config.json'))['slug'])" 2>/dev/null || echo video)
mkdir -p renders

# 场景清单（scenes/OB*.py）
# VC_SCENES="OB03 OB05" 只渲染指定场景；配合 VC_KEEP_FRAMES=1 保留其他场景
# 已渲的帧。改了一个场景后整套重渲要 50 分钟，这两条能把它降到几分钟。
ALL_SCENES=$(find scenes -maxdepth 1 -name 'OB*.py' 2>/dev/null | sed 's|scenes/||; s|\.py$||' | sort || true)
[ -n "$ALL_SCENES" ] || { echo "scenes/ 下没有 OB*.py"; exit 1; }
SCENES=${VC_SCENES:-$ALL_SCENES}
KEEP=${VC_KEEP_FRAMES:-0}

# ---- frame_offset 注入：多场景拼接时字幕对齐的关键（同 manim 后端）----
# 每个场景的关键帧是「场景内帧号」，拼接后要按全片绝对帧号查 timeline.json。
# render.sh 从分镜表.md 读每个 OBxx 的帧区间生成 .frame_offsets.json，
# 由 common/timed_scene.py 在渲染时读取。
${PY:-python3} scripts/gen_frame_offsets.py 2>/dev/null || true

rm -rf "renders/parts_$V" && mkdir -p "renders/parts_$V"
FRAMES_DIR="renders/frames_$V"
if [ "$KEEP" = "1" ]; then
  mkdir -p "$FRAMES_DIR"
else
  rm -rf "$FRAMES_DIR" && mkdir -p "$FRAMES_DIR"
fi

T0=$(date +%s)
for S in $SCENES; do
  echo "render $S (engine=$ENGINE quality=$QUALITY) ..."
  # 输出到场景自己的帧目录，最后统一抽成 fin_frames/（与 core 的 f_%04d.jpg 契约一致）
  OUT="$FRAMES_DIR/$S"
  mkdir -p "$OUT"
  # 不吞输出：blender 的 traceback 要能看到
  VC_ENGINE="$ENGINE" VC_QUALITY="$QUALITY" VC_FRAMES_OUT="$OUT/f_####" \
    "$BLENDER_BIN" --background --python "scenes/$S.py" || {
    echo "RENDER FAILED: $S —— 重跑一次看详细错误："
    echo "  VC_ENGINE=$ENGINE $BLENDER_BIN --background --python scenes/$S.py"
    exit 1
  }
  N=$(find "$OUT" -type f | wc -l | tr -d ' ')
  echo "  $S: $N frames"
  [ "$N" -gt 0 ] || { echo "RENDER FAILED: $S 没输出帧"; exit 1; }
done
T1=$(date +%s)
echo "frames rendered in $((T1-T0))s ($ENGINE)"

# 按**全片绝对帧号**装配（补场景之间的空白帧），再叠音频。
# ⚠ 两处实测缺陷（2026-11-29）：
# 1. 场景帧文件是 f_0001..f_NNNN（**场景内相对帧号**）。直接顺序 concat 会把
#    场景间的空白帧（章间隔/段间隔/片头/片尾）全部压掉——本片 15 段间隙共
#    630 帧 = 21.0 s，画面只有 215.4 s 而音频 236.4 s，末镜累计错位 14.8 s。
# 2. 没有音频步骤 → 成片是哑片（remotion 用 <Audio> 合成，这里没有对应物）。
# assemble_frames.py 逐帧按 timeline 决定用场景帧还是黑帧，帧号即全片帧号。
MP4="renders/${SLUG}_${V}.mp4"
SEQ="renders/parts_$V/seq"
BLACK="renders/parts_$V/black.jpg"
${PY:-python3} scripts/assemble_frames.py "$FRAMES_DIR" "$SEQ" "$BLACK" || {
  echo "RENDER FAILED: 帧装配失败"; exit 1; }

# ⚠ 用 -framerate 30 读序号序列，不用 concat demuxer：后者对重复引用的
#   黑帧会累积错误时间戳（实测 7093 帧应 236.43 s，concat 出 283.73 s）。
VIDEO="renders/parts_$V/video_only.mp4"
ffmpeg -v error -y -framerate "${FPS:-30}" -i "$SEQ/f_%04d.jpg" \
  -c:v libx264 -pix_fmt yuv420p -crf 18 -preset medium "$VIDEO"

# 叠音频（script/audio.wav 由 core/tts_build.py 产出，48k 立体声）
AUDIO="script/audio.wav"
if [ -s "$AUDIO" ]; then
  ffmpeg -v error -y -i "$VIDEO" -i "$AUDIO" \
    -c:v copy -c:a aac -b:a 192k -shortest "$MP4"
  echo "  audio: $AUDIO 已合成"
else
  echo "  ⚠ 没有 $AUDIO —— 成片将无声（先跑 core/tts_build.py）"
  cp "$VIDEO" "$MP4"
fi
[ -s "$MP4" ] || { echo "RENDER FAILED: ffmpeg 没产出 $MP4"; exit 1; }

# fin_frames/：core 的 motion_check/frame_metrics/sheet 都消费 f_%04d.jpg
rm -rf fin_frames && mkdir -p fin_frames
ffmpeg -v error -y -i "$MP4" -q:v 4 fin_frames/f_%04d.jpg
NFR=$(find fin_frames -type f | wc -l | tr -d ' ')
[ "$NFR" -gt 0 ] || { echo "RENDER FAILED: fin_frames 空"; exit 1; }
echo "$NFR" > fin_count.txt
# sheet.py 输出必须在项目内（core/lessons.md：输出到 /tmp 会得到 ../Users/… 相对路径，图片全裂）
${PY:-python3} scripts/sheet.py fin_frames "renders/sheet_${V}.html" 60 || true
T2=$(date +%s)
echo "done: $MP4 ($NFR frames, $((T2-T0))s total, engine=$ENGINE)"
