# Terminal 后端

> 状态：✅ V2 已实现（最小闭环实测）· 2026-11-28
> 定位：**真终端操作教学**（安装 / 配置 / 部署 / 命令执行）
> 与其它后端的分工见 `../../routing/router.md` R3
> 最小闭环样片：`examples/term-demo/`（19.3s / 3 个 SC / 578 帧）

---

## 零、本地环境实测结论（2026-11-28，macOS arm64）

**这些是实测出来的，不是文档抄的。在新机器上搭环境前先读这节。**

### 安装（本机实际用的命令）

```bash
# 1. 录制器
brew install asciinema                       # → 3.2.1（bottle，7.1MB，秒装）

# 2. 字体（不装 → 画面空白 / 字幕不显示）
brew install --cask font-fira-code font-noto-sans-sc

# 3. pyte——读 .cast 的终端模拟器（core venv 里补，不新建 venv）
uv pip install --python ~/.venvs/video-craft/bin/python pyte    # → 0.8.2 + wcwidth

# 4. ffmpeg 已有（/opt/homebrew/bin/ffmpeg），无需重装
```

`~/.venvs/video-craft`（Python 3.13 + numpy/pillow/scipy/edge-tts）是 core 的 venv，
**terminal 后端不需要自己的 venv**——pyte 装进去就行。这与 manim 后端
（每个项目一个 uv venv + manim + cairo）不同。

### ⚠ 实测坑 1：`record.sh` 的 PATH 必须含 `~/.local/bin`

第一次录制出来是这样：

```text
4.54s  /tmp/term-demo/recordings/commands.sh: line 23: uv: comma...
```

根因：隔离环境里我先把 `HOME` 指到临时目录，再用 `$HOME/.local/bin` 拼 PATH——
于是 PATH 指向了**临时目录下的** `.local/bin`，uv 找不到。

**修法**：先把真实 HOME 存成 `REAL_HOME`，再覆盖 `HOME`：

```bash
REAL_HOME=${HOME:-/Users/$(id -un)}
REC_HOME=$(mktemp -d "${TMPDIR:-/tmp}/vc-rec-XXXXXX")
export HOME="$REC_HOME"
export PATH="$REAL_HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
```

> 本机 `uv` 在 `~/.local/bin/uv`（uv 自装位置），不在 `/opt/homebrew/bin`。
> 只钉 `/usr/bin:/bin` 会让 `python3` 变成系统的 3.9.6 而不是 Homebrew 的 3.14.7。

### ⚠ 实测坑 2：`uv venv` 默认解释器会把个人路径录进 cast

`uv venv /tmp/x` 输出：

```text
Using CPython 3.14.7 interpreter at: /Users/fengshuai/.local/bin/python3.14
```

这违反 `agent-qc-rules.md` 的「无泄漏」判据。

**修法**：显式指定解释器：

```bash
uv venv --python /opt/homebrew/bin/python3 /tmp/x
# → interpreter at: /opt/homebrew/opt/python@3.14/bin/python3.14
```

### ⚠ 实测坑 3：`uv venv` 对已存在目录会交互确认，录制卡死

第二次录制 300s 超时，cast 停在一行：

```text
? A virtual environment already exists at `/tmp/vc-demo`. Do you want to replace it?
```

asciinema 在无 TTY 下不会回答，整个录制挂住。

**修法**：命令序列里先 `rm -rf` 再建（幂等）：

```bash
rm -rf /tmp/vc-demo
uv venv --python /opt/homebrew/bin/python3 /tmp/vc-demo
```

### ⚠ 实测坑 4：`rich.__version__` 不存在（rich 15）

演示「验证装好了」时用了 `print(rich.__version__)`，录出来是：

```text
AttributeError: module 'rich' has no attribute '__version__'
```

**修法**：用能跑的方式验证：

```bash
python -c "from rich import print; print('rich 装好了，可以用')"
# 或 importlib.metadata.version('rich')
```

> 这是通用教训：**演示命令先在本机跑通再录**。教学片里的报错必须是你要教的报错，
> 不能是自己写错的报错。

### ⚠ 实测坑 5：字幕带压住终端最后两行

字幕在 y637–690，终端画面到 y662 → **第 29、30 行被压住**。
本片靠「命令序列末尾 `echo` 空行」规避，没有自动检测。
完整策略见 `reference/style-guide.md` §四。

### 已解决

| 项 | 状态 | 说明 |
|---|---|---|
| asciinema | ✅ 3.2.1 | `brew install asciinema` |
| pyte | ✅ 0.8.2 | 装进 core venv；解析 ANSI/256 色/真彩/反显/OSC 均正常 |
| Fira Code | ✅ 已装 | 20px advance = 12px，正好等于 CELL_W |
| Noto Sans SC | ✅ 已装 | 字幕 44px 可读（注意：`getname()` 报 `Thin`，实际按 44px 渲染正常） |
| ffmpeg | ✅ 已有 | 合成 mp4 + 抽帧 |
| edge-tts | ✅ 可用 | 云端合成，本机实测 2.7s 出 16KB mp3 |

### 没验证的

| 项 | 状态 |
|---|---|
| `agg`（cast → gif） | 未装未测。本后端不需要它——`cast2frames.py` 直接出帧序列 |
| Docker 环境隔离 | 本机无 docker，用的是「临时 HOME + 钉死 PATH」，不是容器 |
| 全屏 TUI 录制（vim / less / htop） | **未验证**。光标序列可能让画面乱跳，建议第一阶段避开 |
| 多 agent 并行录制 | 未实测。冲突隔离策略是按 manim/remotion 的事故经验推的 |
| Windows / Linux | 未测（`record.sh` 用了 `mktemp`、`id -un`，POSIX 兼容但未实证） |

---

## 一、与其它后端的本质差异

前两个后端都是「**代码生成画面**」：写 TSX / Python，渲染器出帧。
terminal 是「**真实录制成画面**」：

```text
remotion  narration.txt → 写 TSX  → npx remotion render  → 帧
manim     narration.txt → 写 .py  → manim render          → 帧
terminal  narration.txt → 录 cast → cast2frames.py       → 帧   ← 画面不是画出来的
```

所以 terminal 必须解决前两个不需要面对的问题：

| 问题 | terminal 的解法 |
|---|---|
| 录制时长 ≠ TTS 帧区间 | **录制时长是基准，配音按录制结果回填**（`tts_refit.py`，帧号不动） |
| 帧序列产出格式 | `cast2frames.py` 直接出 `fin_frames/f_%04d.jpg`，core QC 零改动用 |
| 画幅对齐 | 1280×720@30fps，与 manim 一致 |
| 终端内容安全区 | 100×30 字符网格 + 明确字号/边距/截断策略（`reference/style-guide.md`） |
| 画面真实性 | cast 是唯一画面来源，**禁止手写 .cast / 禁止改 cast 输出** |

---

## 二、工程骨架

```text
backends/terminal/
├── README.md                    本文件（环境实测 + 设计 + 验证记录）
├── template/                    新项目模板（new_project.sh 拷贝它）
│   ├── config.json              {"slug","lang","backend":"terminal"}
│   ├── narration.txt            解说词（core 格式，# BACKEND terminal）
│   ├── README.md                模板用法
│   ├── script/
│   │   └── storyboard_src.md    分镜源（帧区间 + cast 源段声明）
│   └── recordings/
│       └── commands.sh          要演示的命令序列（可复现，入库）
├── scripts/
│   ├── new_project.sh           建项目 + 环境体检
│   ├── record.sh                asciinema 包装 + 隔离环境 + 事件清单
│   ├── cast2frames.py           ★核心：cast 时间重映射 + 逐帧渲染 + 字幕叠加
│   ├── render.sh                整片 → mp4 + fin_frames/
│   ├── preview.sh               前 N 秒（从成片裁）
│   ├── still.sh                 单帧静图（从 fin_frames 拷）
│   └── tts_refit.py             配音整句回填（帧号不动）
├── reference/
│   ├── storyboard.md            分镜规范（SC 格式 + 源段切法）
│   ├── style-guide.md           配色/字号/安全区/截断策略
│   ├── agent-build-rules.md     录制铁律（命令必须真能跑）
│   └── agent-qc-rules.md        QC 判据（含 core 脚本的 terminal 阈值）
└── examples/
    └── term-demo/               最小闭环样片（19.3s / 3 SC / 578 帧）
```

项目建出来后的目录：

```text
<项目>/
├── config.json  narration.txt
├── casts/*.cast                  # 录制产物（入库——它是源资产）
├── recordings/commands.sh        # 命令序列（入库）
├── script/
│   ├── timeline.json             # core/tts_build.py 产出
│   ├── timeline.md
│   ├── audio.wav                 # 中立配音产物
│   ├── storyboard_src.md
│   └── narration.txt
├── 分镜表.md                      # core/render_storyboard.py 产出
├── renders/<slug>_v1.mp4
├── fin_frames/f_%04d.jpg         # core QC 脚本读这里
└── scripts/                       # 后端脚本 + core 中性脚本副本
```

---

## 三、时间对齐（本后端唯一有技术难度的部分）

`.cast` 的时间戳是真实的（命令跑多快就多快），配音是 TTS 生成的，两者必然不同长。

**总原则：录制时长是基准，配音按录制结果回填。**

```text
① core/tts_build.py        → script/timeline.json（帧区间）+ audio.wav
② 写分镜                   → 分镜表.md（帧区间来自 ①，源段来自 cast 事件清单）
③ record.sh                → casts/*.cast（真实时长）
④ scripts/render.sh        → cast 铺进帧区间 + 旧配音 → mp4
⑤ scripts/tts_refit.py     → 按帧区间重合成配音，帧号不动
⑥ scripts/render.sh        → 最终成片
```

### 为什么不反过来（让 cast 服从 TTS）

- 真实操作的节奏是教学内容的一部分（`npm install` 到底等多久，观众需要真实预期）
- 让 cast 拉伸/压缩 = 造假操作速度，违背「真终端」的初衷

### 为什么不重跑 tts_build.py（改帧区间）

- 帧号一动，分镜表、`.cast_map.json`、已渲的帧全部作废
- `tts_refit.py` 只重写 `script/audio.wav`，其他零改动
  （`core/lessons.md` 311–313 行记录的 linear-function 先例：整句回填、帧号不动）

### cast 段与帧区间的三种关系

| 关系 | `cast2frames.py` 的行为 |
|---|---|
| cast 段 < 帧区间 | 尾部保持最后一帧（配音还在说、画面等输出——教学片的正常节奏） |
| cast 段 = 帧区间 | 原速铺满 |
| cast 段 > 帧区间 | 打警告并截断；修正：改帧区间，或加分镜 `--speed N` |

实测样片里 SC03（装依赖）就是第三种：cast 段 7.85s vs 帧区间 6.53s，
加 `--speed 1.20` 后无损铺满。

---

## 四、渲染实现（cast2frames.py）

```
.cast 事件流 ──► pyte.Screen(100×30) ──► PIL 逐帧画 ──► fin_frames/f_%04d.jpg
                                              │
timeline.json ──► 当前帧字幕 ──────────────────┤
                                              ▼
                                    ffmpeg + audio.wav ──► mp4
```

关键技术点：

| 点 | 实现 |
|---|---|
| 时间重映射 | 每帧算 cast 内时刻 `t = a + i/FPS`，喂给 pyte 重放（`Playback.at(t)`） |
| 颜色 | pyte 已把 ANSI 解析成 `'red'` / `'ff8700'` / `'default'`，`resolve_color()` 映射到 RGB |
| 反显 | pyte 的 `ch.reverse` 单独处理（前景当背景画矩形）——终端里最常见的「块」 |
| 光标 | `--cursor auto`（默认）：cast 里 DECTCEM 可见才画，紫色矩形 |
| 字号 | Fira Code 20px → advance 12px = CELL_W，栅格才对齐 |
| 字幕 | 44px 白字 3px 黑边，超宽自动缩到 28px（与 remotion `Subtitle.tsx` 同策略） |
| 缺失帧 | 帧区间没覆盖到的帧用黑帧补齐（QC 脚本读缺帧会崩） |

### 为什么不用 `agg`（asciinema 官方 gif 生成器）

`agg` 出的是 gif，且帧控制能力弱（只能整段播）。本后端要的是「按 timeline.json
的帧号逐张出 jpg」，`cast2frames.py` 直接做更可控，也省一个依赖。

---

## 五、脚本用法

```bash
# 建项目
bash backends/terminal/scripts/new_project.sh /tmp/term-demo

# 录制（打印 cast 事件清单，写分镜靠它）
cd /tmp/term-demo && bash scripts/record.sh session

# 解说词 → 时间轴 + 配音
~/.venvs/video-craft/bin/python scripts/tts_build.py

# 分镜令牌 → 帧号
~/.venvs/video-craft/bin/python scripts/render_storyboard.py

# 渲染（mp4 + fin_frames/）
bash scripts/render.sh

# 配音回填（按帧区间重合成，帧号不动）→ 再渲一次
~/.venvs/video-craft/bin/python scripts/tts_refit.py
bash scripts/render.sh

# 前 N 秒样片（确认点 4）
bash scripts/preview.sh 30

# 单帧静图
bash scripts/still.sh 300 /tmp/stills

# 只渲一个镜头（调机）
~/.venvs/video-craft/bin/python scripts/cast2frames.py --shots SC01:41-192

# 只看映射表不出帧（检查 cast 段选得对不对）
~/.venvs/video-craft/bin/python scripts/cast2frames.py --dry-run
```

---

## 六、QC 判据适配

core 的三个读帧脚本**直接可用**（只读像素）。但阈值要按教学片调：

```bash
# 节奏（可整片跑）
~/.venvs/video-craft/bin/python core/motion_check.py --frames fin_frames \
  --shots SC01:41-192,SC02:193-382,SC03:383-578 --still-max 8.0 --no-hold

# 构图（必须按镜头跑，否则超时）
~/.venvs/video-craft/bin/python core/frame_metrics.py --frames fin_frames \
  --shots SC01:41-192 --bg flat

# 通读（输出必须在项目内）
~/.venvs/video-craft/bin/python core/sheet.py fin_frames qc/sheet_v1.html 60
```

| 判据 | remotion | manim | **terminal** |
|---|---|---|---|
| 最长静止 | 3.0s | 5.0s | **8.0s**（等命令输出是正常节奏） |
| 末拍稳定期 | ≥30f | 不适用 | **不适用**（`--no-hold`，无离场概念） |
| 主角 ≥170px 带光 | 判 | 不判 | **不判**（没有主角） |
| 紫色碎片 ≥8 | 判 | 不判 | **不判**（紫只来自光标，1 处） |
| 空场 >45 帧 | 判 | 判 | **要判**（信号是 cast 段选错/录崩） |
| 命令真能跑 | — | — | **要判**（隔离环境重放比对） |
| 无个人信息泄漏 | — | — | **要判**（`rg '/Users/'`） |

完整判据见 `reference/agent-qc-rules.md`。

### ⚠ terminal 特有的读数陷阱：`still%` 会虚高

终端画面「内容刷完就停」，`still%` 实测 97–100%，但 `longest`（最长连续静止）
只有 4–5s。**看 `longest`，不要看 `still%`。**

另一个陷阱：**光标闪烁**（1 个单元格变化）在静止段里每帧都变，
会把 `still%` 拉低。同样只看 `longest`。

---

## 七、实测记录（本机，2026-11-28）

全部命令在 `/tmp/term-demo` 实跑，输出原文如下。

### 1. `new_project.sh` 建骨架

```text
$ bash backends/terminal/scripts/new_project.sh /tmp/term-demo
project ready: /tmp/term-demo (slug=term-demo, backend=terminal)
```

产出 15 个文件：`config.json` / `narration.txt` / `recordings/commands.sh` /
`script/storyboard_src.md` + 11 个脚本（5 个后端 + 5 个 core 副本 + cast2frames）。
环境体检零警告（依赖齐全）。

### 2. 录制真实 cast

```text
$ bash scripts/record.sh session
隔离环境：HOME=/var/folders/.../T/vc-rec-Vf1mZ3
录制：recordings/commands.sh → casts/session.cast（100×30）

=== cast 事件（写分镜的「源：session.cast A-B」用） ===
cast 时长 9.47s；事件：
     1.01s  $ python3 --version⏎⏎
     1.84s  Python 3.14.7⏎⏎
     3.35s  $ uv venv /tmp/vc-demo⏎⏎
     4.20s  Using CPython 3.14.7 interpreter at: /opt/homebrew/opt/py...
     4.20s  Creating virtual environment at: /tmp/vc-demo⏎⏎
     4.20s  Activate with: source /tmp/vc-demo/bin/activate⏎⏎
     5.71s  $ uv pip install --python /tmp/vc-demo/bin/python rich⏎⏎
     9.41s  Installed 4 packages in 5ms⏎⏎ + markdown-it-py==4.3.0⏎⏎ +...
     9.41s  $ /tmp/vc-demo/bin/python -c "from importlib import metad...
     9.47s  15.0.0⏎⏎
     9.47s  ⏎⏎$ exit⏎⏎
```

泄漏检查：

```text
$ rg -c '/Users/' casts/session.cast
（零命中）
```

### 3. `tts_build.py` 出时间轴

```text
$ ~/.venvs/video-craft/bin/python scripts/tts_build.py
解说词语言 zh → TTS_ENGINE=edge（有偏好请显式传 TTS_ENGINE=…）
⚠ 1/3 个段末句的末块 <45 帧（末拍元素落位后停不满 30 帧）：S02(40)
    → 在这些句后加 `## gap 15–30` 重跑（不改词、缓存命中），或分镜时把末拍元素前挂到上一块
6 句分成 3 段（空行分段 → 每段一个镜头；段末停 30 帧，段内 10 帧）
成片 19.3s，其中纯语音 11.6s（段末与章前留白是停留预算，成片比语音长 66% 属正常）
lang=zh engine=edge voice=zh-CN-YunxiNeural total_frames=578 (19.3s) sentences=6 chars=66 speech=11.6s rate=5.69 字/s
```

> 「末块 <45 帧」是 remotion 的判据（末拍元素落位停留），terminal 没有离场概念，
> 与 manim 一样**不需要处理**。

```text
$ bash scripts/render.sh
渲染 term-demo（v1）…
项目 /private/tmp/term-demo
镜头 3 个  总帧 578 = 19.3s
  SC01  f41-192 (152f 5.1s)  ← casts/session.cast 0.00-2.20s [原速]  尾部保持末帧 86f
  SC02  f193-382 (190f 6.3s)  ← casts/session.cast 2.20-5.00s [原速]  尾部保持末帧 106f
  SC03  f383-578 (196f 6.5s)  ← casts/session.cast 5.00-10.16s [倍速 ×1.2]  尾部保持末帧 67f
  SC01: 152 帧已写（cast 播到 2.20s）
  SC02: 190 帧已写（cast 播到 5.00s）
  SC03: 196 帧已写（cast 播到 10.16s）
⚠ 40 帧未覆盖（f1…f40），用黑帧补齐
done: renders/term-demo_v1.mp4 + fin_frames/ (578 帧)
sheet renders/sheet_v1.html 10 cells
```
成片规格：

```text
$ ffprobe -v error -show_entries stream=width,height,nb_frames,r_frame_rate,codec_name \
    -show_entries format=duration -of default=nw=1 renders/term-demo_v1.mp4
codec_name=h264
width=1280
height=720
r_frame_rate=30/1
nb_frames=578
codec_name=aac
duration=19.266667
```

### 5. core QC 脚本读帧（未改 core）

```text
$ ~/.venvs/video-craft/bin/python core/motion_check.py --frames fin_frames \
    --shots SC01:41-192,SC02:193-382,SC03:383-578 --still-max 8.0 --no-hold
shot     len  still%  longest   hold  verdict   longest-run  fullres-changed-px  class
SC01    5.1s    100%     4.9s  147f~  OK
SC02    6.3s     98%     4.0s  189f~  OK
SC03    6.5s     97%     4.4s  192f~  OK
shots failing: 0
```

```text
$ ~/.venvs/video-craft/bin/python core/frame_metrics.py --frames fin_frames \
    --shots SC01:41-192,SC03:383-578 --bg flat
| 镜头 | 帧 | 主体尺度 中位/最小 px | 空场最长连续帧 | 柔光 主角区/全区 中位 px² | 紫色碎片 中位 | 最长静止帧 | 标记 |
| SC01 | 41–192 | 0 / 0 | 0 | 0 / 666880 | 0 | 40 | 低:主角<170px；低:主角无光 |
| SC03 | 383–578 | 168 / 134 | 0 | 102236 / 639777 | 0 | 76 | 低:主角<170px |
```

`motion_check` 全过；`frame_metrics` 的两个「低」标记是**预期的**——
terminal 没有主角概念，该判据是 remotion MG 片的。真正要看的是**空场 = 0**。

```text
$ ~/.venvs/video-craft/bin/python core/sheet.py fin_frames qc/sheet_v1.html 60
sheet qc/sheet_v1.html 10 cells
```

### 6. 配音回填（帧号不动）

```text
$ ~/.venvs/video-craft/bin/python scripts/tts_refit.py --report
时间轴: 6 句 / 578 帧 / 19.3s（engine=edge voice=zh-CN-YunxiNeural）
回填音色: zh-CN-YunxiNeural @ 1.05（上限 1.35）

整句回填完成：6 句（缓存命中 6）
语速升级：0 句 ｜ 仍溢出时隙：0 句

句         时隙s     实际s     语速  溢出
S01      2.40    2.13   1.05
S02      1.33    1.15   1.05
S03      2.47    2.17   1.05
S04      2.53    2.28   1.05
S05      1.00    0.79   1.05
S06      1.87    1.64   1.05

已写 /private/tmp/term-demo/script/audio.wav（3.7 MB，48k 立体声，峰值 0.89）
timeline.json / 分镜表.md / 帧号：未改动 ✓
```

零溢出。实际写出的 `script/audio.wav` 时长 19.27s，与成片 19.27s 一致。

### 7. 其它脚本

```text
$ bash scripts/preview.sh 10
renders/term-demo_preview_0-10s.mp4

$ bash scripts/still.sh 300 /tmp/stills-check
/tmp/stills-check/f_0300.jpg
```

### 8. 目检（关键——脚本查不出画面问题）

抽 f100 / f300 / f480 / f570 四帧并排看：终端字符清晰、栅格对齐、
字幕在底部不压关键行、光标是紫色小矩形、角标 `SC01`/`SC03` 在右下。
**中文字幕渲染正常**（Noto Sans SC 44px）。

---

## 八、V2 已做 / 未做

### 已做

- 工程骨架（template + scripts + reference + examples）
- `record.sh`：隔离环境录制 + cast 事件清单
- `cast2frames.py`：时间重映射 + 逐帧终端渲染 + 字幕/光标叠加
- `render.sh` / `preview.sh` / `still.sh` / `tts_refit.py` / `new_project.sh`
- 4 个 reference 文档（分镜 / 视觉 / 构建 / QC）
- 最小闭环样片（19.3s / 3 SC / 578 帧）+ 交付说明
- `SKILL.md` 与 `routing/router.md` 的 R3 状态更新（terminal 从「未实现回退」→「已实现」）

### V2 剩余待办（按优先级）

1. **完整标尺样片**：现在只有 19.3s 最小闭环，没有 3–5 分钟的质量标尺。
   需要一部真片子才能校准 `--still-max 8.0`、字幕节奏、SC 切分粒度。
2. **覆盖层**（片头章节卡 / 片尾 / 进度条）：与 remotion、manim 一样未实现（V3）。
   现在片头 40 帧是纯黑。
3. **全屏 TUI 录制**（vim / less / htop）：光标序列未验证，建议先避开。
4. **多 agent 并行录制**：冲突隔离策略未实证（`agent-build-rules.md` §六是按经验推的）。
5. **`--still-max 8.0` 交叉验证**：本片最长静止 4.9s，离阈值还远，
   需要一部有长编译/下载的片子才能确认这个值。
6. **`frame_metrics.py` 的 terminal 读数语义**：只用了「空场」一列，
   主体尺度/柔光/碎屑三列的数值分布没统计过。
7. **字幕压行的自动检测**：现在靠人工目检 + 「命令末尾 echo 空行」的约定。

### 设计但未验证的部分（明确声明）

- **Docker 环境隔离**：`README`（V1 版）提过用容器，本机无 docker，
  改成了「临时 HOME + 钉死 PATH」。这个方案对「依赖本机全局包」的场景不够干净
  （例如已装过的包会让「安装」演示变成「已安装」的假输出）——**这是已知局限**。
- **`agg` 路线**：完全没用，无法评价。
- **多 agent 并行**：未跑过。

---

## 九、与 V1 README 的差异（原「V2 预留」文档的承诺 vs 实际）

| V1 README 承诺 | V2 实际 |
|---|---|
| `cast2frames.py` 做时间重映射 | ✅ 做了（`Playback.at(t)` 按帧取 cast 时刻） |
| `compose.sh` 合成 mp4 | 合进 `render.sh`（少一个脚本，KISS） |
| `scenes/SCxx.json` 场景描述 | 改为 `script/storyboard_src.md` 的 SC 段（与 manim 的 `storyboard_src.md` 同构，复用 `render_storyboard.py`） |
| `recordings/setup.sh` 环境准备 | 合进 `record.sh` 的隔离环境 + `commands.sh` 里的 `rm -rf` 幂等 |
| 「唯一有技术难度：时间重映射」 | 实际难点是**录制环境隔离**（4 个实测坑里有 3 个在这） |
