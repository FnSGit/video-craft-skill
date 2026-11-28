#!/usr/bin/env bash
# 要演示的命令序列（record.sh 用 asciinema 跑它，产出 casts/*.cast）
#
# 铁律：每条命令必须真能跑，输出不得造假（reference/agent-build-rules.md）。
# record.sh 建隔离环境（临时 HOME + 钉死 PATH），所以：
#   - 提示符统一 '$ '，用户 student
#   - 不要 cd 到个人目录，不要依赖本机 shell 历史
# 每打一条命令前 sleep——观众要看清你敲了什么。

set -u
say() { printf '%s\n' "$*"; }

# ---- SC01：确认这台机器上已有什么 ----
sleep 1.0
say '$ python3 --version'
sleep 1.0
python3 --version

# ---- SC02：用 uv 建一个干净环境 ----
sleep 1.5
say '$ uv venv --python /opt/homebrew/bin/python3 /tmp/vc-demo'
sleep 1.0
# 幂等：先删掉旧的，否则 uv 会问「已存在，覆盖吗」并卡住等输入（录制事故）
rm -rf /tmp/vc-demo
uv venv --python /opt/homebrew/bin/python3 /tmp/vc-demo

# ---- SC03：装依赖并验证 ----
sleep 1.5
say '$ uv pip install --python /tmp/vc-demo/bin/python rich'
sleep 1.0
uv pip install --python /tmp/vc-demo/bin/python rich 2>&1 | tail -4

sleep 1.0
say '$ /tmp/vc-demo/bin/python -c "from rich import print; print('rich OK')"'
sleep 1.0
/tmp/vc-demo/bin/python -c "from rich import print; print('rich 装好了，可以用')"

say ''
say '$ exit'
sleep 0.5
