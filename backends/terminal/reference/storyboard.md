# Terminal 后端分镜规范

> 与 remotion / manim 的根本差异：**分镜单元是「一条命令及其输出」，画面来自真实录制**。
> remotion：一句解说 = 一个镜头（代码画出来）。
> manim：一步推导 = 一个 Scene 内的一段（代码画出来）。
> terminal：一条命令及其输出 = 一个 SCxx（asciinema 录出来）。

---

## 一、为什么不能用 remotion / manim 的分镜格式

| 前两个后端的假设 | terminal 教学片的现实 |
|---|---|
| 画面由代码生成，想要什么画什么 | 画面是真实录制的，**只能选「录哪段」**，不能改内容 |
| 一句解说 = 一个镜头，时长由 TTS 语速定 | 镜头时长 = 命令真实跑多久，TTS 只是配音 |
| 元素入场/离场可控 | 终端输出是命令自己刷的，只能靠选时间段控制 |
| 静止 >3s 是缺陷 | 等命令输出时静止 8–10s 是**正常教学节奏** |
| 每镜头一个主角 ≥170px | 没有主角，画面是整屏字符网格 |

所以 terminal 的分镜要声明三件事：**解说（哪几句）+ 源（哪段 cast）+ 落点（怎么铺）**。

---

## 二、分镜文件格式

`script/storyboard_src.md`：

```markdown
# 《片名》分镜（terminal 后端）

## 全局约束
- 分镜单元：一条命令及其输出（SCxx）
- 画幅：1280×720 @ 30fps，黑底白字
- 终端：100×30 字符（record.sh 的 REC_COLS×REC_ROWS）
- 字幕：44px 白字黑边，y637–690
- 每条命令必须真能跑、输出不得造假
- 事实清单：<画面出现的每个版本号/路径/输出的来源>

## SC01  确认版本
- 解说：这台机器上已经有 Python 了|我们先确认它的版本
- 帧区间：{S01.from}-{S02.to}
- 源：casts/session.cast 0.0-4.0

## SC02  建环境
- 解说：uv 是 Python 的包管理器|一条命令就能把项目环境建好
- 帧区间：{S03.from}-{S04.to}
- 源：casts/session.cast 4.0-12.0 --speed 1.5
```

`core/render_storyboard.py` 把 `{Sxx.from}` / `{Sxx.to}` 换成帧号，输出 `分镜表.md`，
`scripts/cast2frames.py` 只读 `分镜表.md`。

### 三个字段的语义

| 字段 | 必填 | 说明 |
|---|---|---|
| `帧区间` | ✅ | `A-B`（1 起含端点）。来自 `timeline.json` 的句子帧号，**必须连续无缝覆盖全片** |
| `源` | ✅ | `<cast 文件名> <起秒>-<止秒>`，可加 `--speed N` / `--nostretch` |
| `解说` | 建议 | 人看的备注；真正驱动字幕的是 `timeline.json` |

### 源段的三种铺法

| 写法 | 行为 | 什么时候用 |
|---|---|---|
| `源：session.cast 4.0-12.0` | cast 段原速铺进帧区间；短了尾部保持末帧，长了截断并警告 | 默认 |
| `源：session.cast 4.0-12.0 --speed 1.5` | 源段按 1.5× 播放后铺进帧区间 | 命令跑得慢但解说短（`pip install` 的等待） |
| `源：session.cast 4.0-12.0 --nostretch` | 严格只播源段时长，剩余帧留给下一段 | 调试 |

> ⚠ `--nostretch` 会让该镜头的帧数与帧区间脱钩，**成片不要用**（会导致后续镜头整体错位）。
> 正确做法是让帧区间连续无缝，靠 `--speed` 或改解说词长度调节奏。

---

## 三、镜头切分原则

**切 SCxx**（一条命令及其输出）：
- 一条完整命令（敲入 → 执行 → 输出落定）
- 一个操作目标达成（「环境建好了」「依赖装完了」）
- 解说词里有一个自然停顿（`narration.txt` 的空行分段）

**不切**（同一 SCxx 内）：
- 一条命令的输出分多批刷出来（进度条）——观众要看完整过程
- 连续的小命令属于同一目标（`cd x && ls && cat y`）

经验值：一条 3–5 分钟教学片，**10–25 个 SCxx**。少于 8 个说明切太粗
（单段太长、观众等输出等到无聊），多于 30 个说明切太碎（节奏跳、丢失操作上下文）。

### 一条 SCxx 的时长预算

| 内容 | 帧数 | 秒 |
|---|---|---|
| 短命令（`ls` / `pwd` / `--version`） | 60–120 | 2–4 |
| 中命令（`uv venv` / `git clone`） | 120–300 | 4–10 |
| 长命令（`npm install` / 编译） | 300–600 | 10–20 |

> 上限参考：`core/motion_check.py --still-max 8.0`（教学片阈值，见 SKILL.md §QC）。
> 单段超过 20s 就要考虑拆成「命令开始」+「输出落定」两段，中间插一句解说。

---

## 四、录制与配音的对齐（terminal 的核心设计）

两个时长天然不同长：

```text
timeline.json 的帧区间  ← TTS 按解说词语速算出来（先跑）
casts/*.cast 的时长     ← 命令真实跑多久（后录）
```

**总原则：录制时长是基准，配音按录制结果回填。**

```text
① core/tts_build.py          → script/timeline.json（帧区间）+ audio.wav
② 写分镜（帧区间来自①）       → 分镜表.md
③ record.sh                  → casts/*.cast（真实时长）
④ scripts/render.sh          → cast 铺进帧区间 + 旧配音 → mp4
⑤ scripts/tts_refit.py       → 按帧区间重合成配音，帧号不动
⑥ scripts/render.sh          → 最终成片
```

为什么不是反过来（让 cast 服从 TTS）：
- 真实操作的节奏是教学内容的一部分（`npm install` 到底等多久，观众需要真实预期）
- 让 cast 拉伸/压缩 = 造假操作速度，违背「真终端」的初衷

为什么不是重跑 `tts_build.py`（改帧区间）：
- 帧号一动，分镜表、`.cast_map.json`、已渲的帧全部作废
- `tts_refit.py` 只重写 `script/audio.wav`，其他零改动（core/lessons.md 311–313 行的先例）

### 什么时候该重跑 tts_build.py 而不是 refit

| 情况 | 做法 |
|---|---|
| 某句配音比时长隙长/短一点 | `tts_refit.py`（语速自动升） |
| 解说词本身要改 | 改 `narration.txt` → 重跑 `tts_build.py` → 分镜帧区间全变 |
| cast 段与帧区间差 >2× | 改分镜的帧区间（`--speed` 或挪句子边界） |

---

## 五、安全区与画面构成

1280×720 内：

| 区 | y 范围 | 内容 |
|---|---|---|
| 顶部边距 | 0–32 | 空（终端第一行从 y=32 开始） |
| 终端画面 | 32–662 | 100×30 字符网格，1200×630，水平居中 |
| 字幕带 | 637–690 | 44px 白字黑边（**会覆盖终端最后 1 行**） |
| 角标 | 694–720 | 镜头名 `SC01`（14px 暗灰） |

> ⚠ 字幕带压住终端最末一行。写命令时让最后一行留空（`echo` 一个空行），
> 否则提示符会被字幕盖住。`reference/style-guide.md` 有完整的截断与换行策略。

---

## 六、QC 检查点

### 构建期（每个 SC 至少）

```bash
scripts/record.sh demo                # 录完先看 cast 事件清单
scripts/cast2frames.py --shots SC01:1-120   # 只渲这个镜头，快
scripts/still.sh 60 /tmp              # 出静帧目检
```

### 成片

```bash
# 节奏（教学片阈值：等输出的静止是正常的）
~/.venvs/video-craft/bin/python scripts/motion_check.py --frames fin_frames \
  --shots SC01:1-120,SC02:121-300 --still-max 8.0 --no-hold

# 构图（terminal 没有「主角」概念，只用来确认没有异常空场）
~/.venvs/video-craft/bin/python scripts/frame_metrics.py --frames fin_frames \
  --shots SC01:1-120 --bg flat

# 通读
~/.venvs/video-craft/bin/python scripts/sheet.py fin_frames qc/sheet_v1.html 60
```

### terminal 特有的 QC（人工，脚本查不出来）

1. **命令真能跑**：每条命令在干净环境里重放一遍，输出与 cast 一致
2. **无个人信息泄漏**：cast 里不出现 `/Users/<你>/`、真实主机名、token
3. **输出完整性**：该看到的输出没被截断（cast 段止秒不要切在输出中间）
4. **字幕不压关键行**：最后一行别放提示符/关键输出
5. **术语一致**：同一个命令全片用同一种写法（`python3` 不要一会儿 `python`）

---

## 七、与 core/render_storyboard.py 的配合

```markdown
## SC01  确认版本
- 帧区间：{S01.from}-{S02.to}
- 源：casts/session.cast 0.0-4.0
```

支持 `{S12.from}` `{S12.to}` `{S12.c3}`（第 3 个字幕块起始帧）`{C2}` `{TOTAL}`，均可带 `±整数`。

> terminal 端**不需要** `{S12.from-8}` 这类「提前 8 帧入场」的令牌——
> 画面是录制的，没有入场动画。但保留兼容。
