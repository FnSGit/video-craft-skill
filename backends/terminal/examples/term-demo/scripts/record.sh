#!/usr/bin/env bash
# 录制辅助：record.sh <SC 名或输出名> [命令文件]
#
# 做三件事：
#   1. 建隔离环境（临时 HOME + 干净 PATH + TERM=xterm-256color），
#      避免录进个人路径、已装包、shell 历史
#   2. asciinema rec 跑 recordings/commands.sh，产出 casts/<名>.cast
#   3. 打印 cast 的事件区间，供写分镜的「源：cast A-B」用
#
# 用法：
#   scripts/record.sh demo                 # 用 recordings/commands.sh
#   scripts/record.sh demo recordings/x.sh # 指定别的命令文件
#   REC_CLEAN=0 scripts/record.sh demo     # 不隔离环境（调试用，会录进个人路径）
#
# ⚠ 录制的命令必须真能跑（见 reference/agent-build-rules.md）——
#   cast 是教学片的生命线，造假输出 = 教学失信。
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd); cd "$ROOT"

NAME=${1:-demo}
CMD=${2:-recordings/commands.sh}
[ -n "$NAME" ] || { echo "usage: record.sh <name> [commands.sh]"; exit 1; }
[ -f "$CMD" ] || { echo "找不到命令文件：$CMD"; exit 1; }
command -v asciinema >/dev/null 2>&1 || { echo "缺 asciinema：brew install asciinema"; exit 1; }

mkdir -p casts recordings
OUT="casts/$NAME.cast"

# ---- 隔离环境 ----
# 目标：cast 里出现的路径、提示符、PATH 都可复现，不泄漏本机个人信息。
# 做法不是容器（本机无 docker），而是「临时 HOME + 钉死 PATH + 无历史」。
CLEAN=${REC_CLEAN:-1}
if [ "$CLEAN" = 1 ]; then
  # 临时 HOME + 钉死 PATH。⚠ $HOME 必须先存成 REAL_HOME 再覆盖——
  # 顺序反了的话下面 PATH 里的 $HOME/.local/bin 会指向临时目录，
  # uv / pipx 装的工具（本机 uv 就在 ~/.local/bin/uv）全部找不到，
  # 录出来的就是「uv: command not found」。
  REAL_HOME=${HOME:-/Users/$(id -un)}
  REC_HOME=$(mktemp -d "${TMPDIR:-/tmp}/vc-rec-XXXXXX")
  export HOME="$REC_HOME"
  export PATH="$REAL_HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
  export SHELL=/bin/bash
  export TERM=xterm-256color
  export PS1='$ '
  unset BASH_ENV ENV ZDOTDIR || true
  # 录进 cast 的提示符不要带用户名/主机名（用固定串，观众不该看到你的账号）
  export USER=student
  export LOGNAME=student
  echo "隔离环境：HOME=$REC_HOME"
else
  export TERM=${TERM:-xterm-256color}
  echo "⚠ REC_CLEAN=0：未隔离环境，cast 可能含本机路径/已装包"
fi

COLS=${REC_COLS:-100}; ROWS=${REC_ROWS:-30}

echo "录制：$CMD → $OUT（${COLS}×${ROWS}）"
# --overwrite 允许重录；-q 只留错误。headless 由 asciinema 自动判定（无 TTY 时）。
asciinema rec --overwrite -q --window-size "${COLS}x${ROWS}" \
  --command "bash '$PWD/$CMD'" "$OUT"
[ -s "$OUT" ] || { echo "RECORD FAILED: $OUT 为空"; exit 1; }

echo
echo "=== cast 事件（写分镜的「源：cast A-B」用） ==="
python3 - "$OUT" <<'PY'
import json, sys
path = sys.argv[1]
t = 0.0
for line in open(path, encoding='utf-8'):
    if line.startswith('{'):
        continue
    try:
        dt, kind, data = json.loads(line)
    except Exception:
        continue
    if kind == 'x':
        break
    t += dt
print(f"cast 时长 {t:.2f}s；事件：")
t = 0.0
for line in open(path, encoding='utf-8'):
    if line.startswith('{'):
        continue
    try:
        dt, kind, data = json.loads(line)
    except Exception:
        continue
    if kind == 'x':
        break
    t += dt
    txt = data.replace('\r', '⏎').replace('\n', '⏎').replace('\x1b', '^[')
    if len(txt) > 60:
        txt = txt[:57] + '...'
    print(f"  {t:7.2f}s  {txt}")
PY

[ -n "${REC_HOME:-}" ] && rm -rf "$REC_HOME"
echo
echo "next: 在 script/storyboard_src.md 里写「源：$NAME.cast A-B」，然后 scripts/render.sh"
