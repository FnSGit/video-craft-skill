# Terminal 后端 QC 判据

> 来源：V2 实现期实测（2026-11-28）+ core/lessons.md 的跨后端经验
> 判据分三层：core 脚本自动跑 → 全分辨率确认 → 人工目检

---

## 一、core 三个读帧脚本怎么用（终端片专用阈值）

terminal 的「运动」来自命令输出自己刷屏，节奏语言与 remotion / manim 都不同：
**等输出时长时间静止是正常的，不是缺陷。**

### 1. `motion_check.py`（节奏，可整片跑）

```bash
~/.venvs/video-craft/bin/python scripts/motion_check.py --frames fin_frames \
  --shots SC01:1-120,SC02:121-300,... \
  --still-max 8.0 --no-hold
```

| 参数 | 值 | 理由 |
|---|---|---|
| `--still-max` | **8.0** | 教学片等命令输出 8–10s 正常（SKILL.md 已写明 terminal 预计 8–10s） |
| `--no-hold` | 必加 | 镜头没有「末拍离场」概念——上一条命令的输出是下一条的上下文 |
| `--shots` | 必带 | 全片跑也要带：terminal 的帧号与 SC 段严格对应，按段看才知哪段有问题 |

> ⚠ `--still-max 8.0` 是**设计推断值**，V2 只有一条样片（20s 级）验证过。
> 下一部 terminal 片应根据实际节奏重新校准（见文末「遗留」）。

**降采样口径对 terminal 的适用性**：比 manim 好得多。
终端输出是「大面积字符同时出现/消失」，320×180 降采样能看见。
但仍要防一种误报：**光标闪烁**（1 个单元格变化）在静止段里每帧都变，
会让 `still%` 虚低。看 `longest`（最长连续静止）而不是 `still%`。

### 2. `frame_metrics.py`（构图，必须按镜头跑）

```bash
~/.venvs/video-craft/bin/python scripts/frame_metrics.py --frames fin_frames \
  --shots SC01:1-120 --bg flat
```

| 判据 | terminal 的处置 |
|---|---|
| 主角 ≥170px 带光 | **不判**——没有主角概念。用 `--no-protagonist` 类思路：只读「空场」和「静止」两列 |
| 紫色碎片 ≥8 | **不判**——紫色只来自光标（1 处），远不到 8 |
| 背景碎屑 ≥10 | **只报不判**——终端的字符块会被数成碎屑，这是内容不是缺陷 |
| 空场 >45 帧 | **要判**——连续 1.5s 全黑/全空 = 录制断了或 cast 段选错 |
| 静止 >90 帧 | **不判**——等输出时正常（由 motion_check 的 8s 管） |

> ⚠ **`frame_metrics.py` 必须带 `--shots`**。core/lessons.md 320–324 行实测：
> 无参数全量扫 300s 超时零输出，`--shots SC01:1-200` 27.5s 正常。
> `--step` 不是解药。

**terminal 特有的读法**：`主体尺度` 列其实是「终端内容区的亮像素块高度」。
空场时它接近 0——这正是「cast 段选错/录崩了」的信号。

### 3. `sheet.py`（通读）

```bash
~/.venvs/video-craft/bin/python scripts/sheet.py fin_frames qc/sheet_v1.html 60
```

> ⚠ 输出必须在项目内（core/lessons.md 325–327 行）：它用相对路径拼图片 src，
> 写到 `/tmp` 会得到 `../Users/fengshuai/…`，HTML 里图片全裂。

---

## 二、terminal 特有的 QC（脚本查不出来，必须人工/脚本单独验）

### 1. 命令真能跑（最重要）

```bash
# 隔离环境重放，比对内容（忽略时间戳与耗时）
REC_CLEAN=1 scripts/record.sh verify
diff <(asciinema cat casts/session.cast | rg -v '^\[' ) \
     <(asciinema cat casts/verify.cast | rg -v '^\[' ) \
  && echo "内容一致" || echo "⚠ 有不一致——逐段看"
```

判据：**版本号、路径、错误信息、退出码必须一致**。
耗时不同正常（机器负载），顺序不同要查（是否依赖了本机状态）。

### 2. 无泄漏

```bash
rg -n '/Users/|fengshuai|@[a-z0-9.-]+\.local|sk-|token' casts/ script/ recordings/ \
  && echo "⚠ 有泄漏" || echo "干净"
```

判据：**零命中**。`record.sh` 的隔离环境（`HOME=mktemp -d`、`USER=student`、
`PS1='$ '`）就是为这条设计的，但命令自己的输出可能带路径（如 `pip install`
的 cache 路径）——那就要在 `setup.sh` 里把 cache 指到临时目录。

### 3. 字幕不压关键行

字幕带 y637–690 压住终端第 29–30 行。逐段看静帧：

```bash
for f in 60 150 240; do scripts/still.sh $f /tmp/qc; done
```

判据：提示符、命令的最后一行输出、进度条最终态**不在末两行**。

### 4. 帧区间覆盖

`cast2frames.py` 渲染时会打警告：

```text
⚠ 帧区间未覆盖全片：SC03 起于 f301（上一段结束于 f298）；末段结束于 f402，timeline 总帧 450
```

判据：**零警告**。有警告就会有黑帧/重复帧，QC 脚本会把它们当「异常空场」。

### 5. 配音与画面对齐

```bash
~/.venvs/video-craft/bin/python scripts/tts_refit.py --report
```

判据：**「仍溢出时隙」句数为 0**，或溢出 <0.2s（被句前留白吸收）。
有大额溢出 → 该段解说太长，改词或改分镜帧区间，不要靠加语速硬压。

---

## 三、判据汇总

| 项 | 判据 | 命令/方法 |
|---|---|---|
| 最长静止 | ≤8.0s（`motion_check`，`--no-hold`） | 自动 |
| 空场 | `frame_metrics` 空场列 = 0 | 自动 |
| 帧区间覆盖 | 零缝隙 | `cast2frames.py` 自动警告 |
| 命令真能跑 | 隔离环境重放内容一致 | 人工 + diff |
| 无泄漏 | `rg` 零命中 | 自动 |
| 字幕不压关键行 | 末两行无关键内容 | 人工目检静帧 |
| 配音对齐 | refit 溢出句 = 0 | 自动 |
| 主角/光/紫碎片 | **不判** | — |

---

## 四、与 remotion / manim 的阈值对照

| 判据 | remotion | manim | terminal |
|---|---|---|---|
| 最长静止 | 3.0s | 5.0s | **8.0s** |
| 末拍稳定期 | ≥30f | 不适用 | **不适用**（`--no-hold`） |
| 主角 ≥170px 带光 | 判 | 不判 | **不判** |
| 紫色碎片 | 判 | 不判 | **不判** |
| 空场 | 判 | 判 | **判**（信号是 cast 选错） |
| 事实核对 | 判 | 判 | **判**（版本号/路径必须真） |

---

## 五、遗留（V2 未验证）

1. **`--still-max 8.0` 是设计推断**：只在 20s 级样片上用过，没有第二部片子交叉验证。
   下一部 terminal 片若有大段编译/下载，应重新校准（可能要到 12–15s）。
2. **`frame_metrics.py` 的 terminal 读数语义未标定**：主体尺度/柔光/碎屑三列在
   终端画面上的数值分布没有统计过。目前只用「空场」一列。
3. **多 agent 并行录制的冲突未实测**：`agent-build-rules.md` 的「一个 cast 文件
   一个写者」是按 manim/remotion 的事故经验推的，没有 terminal 场景的实证。
4. **全屏 TUI（vim/less/htop）未验证**：光标序列会让画面乱跳是推断，未实测。
   建议第一阶段避开 TUI 录制。
