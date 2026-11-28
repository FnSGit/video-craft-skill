#!/usr/bin/env bash
# 要演示的命令序列（record.sh 用 asciinema 跑它，产出 casts/*.cast）
#
# ⚠ 铁律：这里的命令必须真能跑，输出不得造假。
#   教学片失信一次就完了——观众照着你敲，输出不一样就是事故。
#   见 reference/agent-build-rules.md。
#
# ⚠ record.sh 会建隔离环境（临时 HOME + 钉死 PATH），所以：
#   - 不要依赖本机已装的东西（venv 要自己建）
#   - 不要 cd 到个人目录，不要用绝对路径写死 ~/...
#   - 提示符统一是 '$ '（record.sh 钉死的 PS1）
#
# 每打一条命令前 sleep 一下，观众才看得清你敲了什么。
# 教学片的节奏感来自「打字有停顿」，不是来自命令跑得快。

set -u
say() { printf '%s\n' "$*"; }

# ---- 场景 1：确认这台机器上已有什么 ----
sleep 1
say '$ python3 --version'
sleep 0.8
python3 --version 2>&1 || say 'python3: not found'

# ---- 场景 2：用 uv 建一个干净环境 ----
sleep 1.5
say '$ uv venv /tmp/vc-demo'
sleep 0.8
# 幂等：先删旧的。⚠ 否则 uv 对已存在目录会打印
# 「? A virtual environment already exists ... replace it?」并卡住等输入——
# asciinema 在无 TTY 下不会回答，整个录制挂死（实测 300s 超时）。
rm -rf /tmp/vc-demo
if command -v uv >/dev/null 2>&1; then
  # ⚠ --python 显式指定解释器：uv 默认会打印
  # 「interpreter at: /Users/<你>/.local/bin/python3.14」——个人路径泄漏，
  # 违反 agent-qc-rules.md 的「无泄漏」判据。
  uv venv --python "$(command -v python3)" /tmp/vc-demo 2>&1
else
  say 'uv: not found（先 brew install uv，见 reference/agent-build-rules.md）'
fi

# ---- 场景 3：装依赖并验证 ----
sleep 1.5
say '$ uv pip install --python /tmp/vc-demo/bin/python rich'
sleep 0.8
if [ -x /tmp/vc-demo/bin/python ]; then
  uv pip install --python /tmp/vc-demo/bin/python rich 2>&1 | tail -5
  # ⚠ rich 没有 __version__ 属性（实测 AttributeError）；用 importlib.metadata
  #    命令文本里的单引号用 '\'' 转义，否则 bash 解析不了
  say '$ /tmp/vc-demo/bin/python -c "from importlib import metadata; print(metadata.version('\''rich'\''))"'
  /tmp/vc-demo/bin/python -c "from importlib import metadata; print(metadata.version('rich'))" 2>&1
else
  say '（跳过：上一步没建成环境）'
fi

say ''
say '$ exit'
sleep 0.5
