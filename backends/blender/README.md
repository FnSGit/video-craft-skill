# Blender 后端

> 状态：**V1 实现（最小闭环已验证）** · 2026-11-28
> 定位：**需要真实 3D 空间结构 / 材质 / 电影级 CG** 的视频
> 与 remotion / manim 后端的分工见 `../../routing/router.md` R5

---

## 零、本地环境实测结论（2026-11-28，macOS arm64 / Blender 5.3.0）

**这些是实测出来的，不是文档抄的。在新机器上搭环境前先读这节。**

### 安装（本机实际用的命令）

```bash
brew install --cask blender      # 5.3.0，约 1.5G（下载 + 解压共 ~4 分钟）
```

装完确认：

```bash
$ blender --background --python-expr "import bpy; print(bpy.app.version_string)"
5.3.0
```

| 项 | 状态 | 说明 |
|---|---|---|
| Blender | ✅ 5.3.0 | `brew install --cask blender`；CLI 链到 `/opt/homebrew/bin/blender` |
| bpy 内置 Python | ✅ 3.13.13 | Blender 自带，**与 `~/.venvs/video-craft` 无关** |
| ffmpeg | ✅ 已装 | `/opt/homebrew/bin/ffmpeg`，render.sh 拼帧用 |
| Noto Sans SC | ⚠ 未确认 | 本机中文能渲染（走系统字体回退）；要稳装 `brew install --cask font-noto-sans-sc` |

### 🔴 最大的环境坑：bpy 不能用 video-craft 的 venv

`bpy` **只能**在 Blender 内置解释器里跑。用 `~/.venvs/video-craft/bin/python`
`import bpy` 必然失败（那个 venv 是给 core/ 的 QC 脚本用的：numpy / pillow /
scipy / edge-tts）。

```bash
# ❌ 错：用 venv 跑 bpy
~/.venvs/video-craft/bin/python -c "import bpy"     # ModuleNotFoundError

# ✅ 对：用 blender 跑 bpy 脚本
blender --background --python scenes/OB01.py
```

**两个解释器分工，别混**：

| 解释器 | 跑什么 |
|---|---|
| Blender 内置 Python 3.13 | `common/` + `scenes/`（bpy 场景脚本） |
| `~/.venvs/video-craft` Python 3.13 | `core/tts_build.py` / `motion_check.py` / `frame_metrics.py` / `sheet.py` |

### 🔴 第二大的坑：Blender 5.x 不读 `PYTHONPATH`

实测 5.3.0：设 `PYTHONPATH=/proj` 再 `blender --background --python-expr "import common"`
仍 `ModuleNotFoundError`。它启动时把 `sys.path` 清成只含自己的
`scripts/modules` + `site-packages`。

**解法**：场景脚本顶部自己注入（模板 `scenes/OB01.py` 已带）：

```python
import os, sys
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene   # 必须在那两行之后
```

`common/timed_scene.py` 内部也做了一次同样的注入（用 `__file__` 反推），
所以从任何 cwd 调 `blender --python scenes/OBxx.py` 都能 import。

### 🔴 第三大的坑：默认场景有 Cube，不删就挡画面

`blender --background` 启动时场景里已有默认的 **Cube + Light + Camera**。
`bpy.ops.mesh.primitive_cube_add()` 只是**又加一个**。

**实测症状**（排查了很久）：文字建了、scale 关键帧也对了，但渲染出来
「只有一块灰」——默认 Cube 占在画面中央，把后面的文本全挡住。

**解法**：`TimedScene.setup()` 第一步调 `clear_scene()` 删光再建相机/灯：

```python
def setup(self):
    self.clear_scene()      # ← 必须
    self.make_camera()
    self.make_area_light()
```

### ⚠ 引擎枚举名变了（4.2 → 5.x）

| Blender 版本 | EEVEE 标识符 |
|---|---|
| ≤4.1 | `BLENDER_EEVEE` |
| 4.2–4.5 | `BLENDER_EEVEE_NEXT` |
| **5.x（本机）** | `BLENDER_EEVEE`（改回来了） |

`scene.render.engine` 的枚举在 5.3 实测只有 `[('BLENDER_EEVEE', 'EEVEE')]`。
`common/style.py` 用 `ENGINE_EEVEE = "BLENDER_EEVEE"` 常量，换版本只改这一处。

### ⚠ Action API 在 4.4+ 变了（layers / strips / channelbags）

`action.fcurves` **已不存在**（实测 `AttributeError: 'Action' object has no
attribute 'fcurves'`）。5.x 的路径是：

```python
act = ob.animation_data.action
for lay in act.layers:            # 通常一个 'Layer'
    for st in lay.strips:         # ActionKeyframeStrip
        for cb in st.channelbags: # ActionChannelbag
            for fc in cb.fcurves: # ← fcurve 在这
```

`common/timed_scene.py` 的 `_smooth()` 封装了这条路径，场景代码不直接碰。

### ⚠ 关键帧默认「常量外插」

只打终点关键帧，物体从第 1 帧就出现在终点（首帧之前返回首值）。
`show()` / `move()` 都显式打了起始帧关键帧。

### ⚠ 材质 emission 输入名（4.x/5.x）

`Principled BSDF` 的发光输入：4.x 之前叫 `Emission`，之后叫 `Emission Color`。
`style.principled()` 两个都试，取存在的那个。

---

## 一、EEVEE vs Cycles 实测耗时对比（这是选引擎的唯一依据）

全部在 **MacBook Air（M 系，CPU 渲染）** 实测，场景 = 1 个立方体 + 1 盏面光 + 纯黑世界：

| 引擎 | 画质 | 分辨率 | 采样 | 实测 | 每帧 | 一条 30s 片（900 帧） |
|---|---|---|---|---|---|---|
| **EEVEE** | preview | 640×360 | taa 16 | 39 s / 308 帧 | **0.13 s** | **~2 分钟** |
| **EEVEE** | final | 1280×720 | taa 64 | 123 s / 308 帧 | **0.40 s** | **~6 分钟** |
| **Cycles** | preview | 320×180 | 32 + OIDN | 0.74 s / 3 帧 | 0.25 s | ~4 分钟 |
| **Cycles** | preview | 1280×720 | 32 + OIDN | 8.47 s / 3 帧 | **2.82 s** | **~42 分钟** |
| **Cycles** | final | 1280×720 | 64 + OIDN | 9.58 s / 2 帧 | **4.79 s** | **~72 分钟** |

**结论（写进设计决策）**：

1. **默认一律 EEVEE**。预览、QC 迭代、确认点 4 样片全走 EEVEE——
   一条 10 秒片 123 秒渲完，改一版看一版的成本可以接受。
2. **Cycles 只用于终片，且必须显式要求**。1280×720@64samples 是 EEVEE 的
   **12 倍**耗时。一条 3 分钟片 = 5400 帧 ≈ **7.2 小时**。
   → 上 Cycles 前先问自己：这条片非路径追踪不可吗？（玻璃折射、焦散、
   多次反弹间接光、产品级金属）如果只是「看起来更精致」，EEVEE + 好材质够了。
3. **Cycles 的降本手段**（未实测，列为 V2 待办）：
   - 降采样 + OIDN 放大（`use_denoising` 已默认开）
   - 只对需要折射/反射的**几个镜头**单独上 Cycles，其余 EEVEE，最后 concat
   - 上 GPU（本机是 Apple Silicon，Cycles 的 Metal 后端需单独验证）

---

## 二、AI 驱动 blender 的两条路（结论）

### 路 A：CLI + bpy 脚本（本后端采用，已验证）

```bash
blender --background --python scenes/OB01.py
```

- **优点**：零额外依赖、可复现、与 git 友好、`--background` 无 GUI 开销
- **缺点**：agent 看不到渲染结果，只能靠「渲 still → 读像素」间接判断
- **适用**：本 skill 的全流程（分镜表 → 场景脚本 → 批量渲染）

### 路 B：Blender MCP（开源项目，未实测）

agent 通过 MCP 实时驱动一个开着的 Blender GUI 会话，能直接看渲染结果、
读场景树、改参数。

- **优点**：真正的「实时看渲染结果自我修正」
- **缺点**：需要一个常驻的 Blender GUI + MCP server；本机是 headless 工作流，
  与 `--background` 批量渲染冲突
- **结论**：**V1 不走这条路**。本后端的「视觉检查闭环」用
  `still.sh` + 读帧实现，见 `reference/agent-build-rules.md`。
  若后续要做交互式 3D 建模，再评估 Blender MCP。

---

## 三、工程骨架

```text
backends/blender/
├── README.md                   ← 本文件（环境实测结论）
├── template/
│   ├── config.json             # {"slug", "lang", "backend": "blender"}（tts_build.py 读它）
│   ├── narration.txt           # 解说词（core 格式）
│   ├── common/
│   │   ├── style.py            # 配色/字号/相机机位/世界 y→px 标定表
│   │   ├── timeline.py         # ★ timeline.json → bpy 关键帧时间点（本后端基石）
│   │   ├── timed_scene.py      # TimedScene 基类（帧预算/字幕/动作原语）
│   │   ├── test_timeline.py    # timeline.py 的单元测试（12 个，不需要 Blender）
│   │   └── __init__.py
│   ├── scenes/
│   │   └── OB01.py             # 每个镜头/物体一个 bpy 脚本
│   └── script/                 # tts_build.py 产出 timeline.json / audio.wav
├── scripts/
│   ├── env.sh                  # BLENDER_BIN 查找
│   ├── new_project.sh          # 建项目骨架
│   ├── render.sh               # --engine eevee|cycles → mp4 + fin_frames/
│   ├── preview.sh              # 前 N 秒（强制 EEVEE + 640×360，出 mp4）
│   ├── preview_blend.sh        # 生成可交互 .blend（每镜头一个 scene + VSE 剪辑台）
│   ├── preview_open.sh         # 在 GUI 里打开该 .blend（渲染着色 + 相机视角）
│   ├── still.sh                # 单帧 PNG（视觉检查用）
│   ├── test_render.sh          # 低画质快渲单个场景
│   └── gen_frame_offsets.py    # 分镜表 → .frame_offsets.json（多场景字幕对齐）
├── reference/
│   ├── storyboard.md           # blender 分镜单元：物体 + 动作 + 时间区间
│   ├── agent-build-rules.md    # 含「渲 still → 看图 → 改」闭环纪律
│   ├── agent-qc-rules.md       # 哪些 core 判据沿用 / 哪些换成 blender 特定判据
│   └── style-guide.md          # 配色/机位/字号换算表
└── examples/
    └── minimal-cube/           # V1 最小闭环样片（10.3s / 308 帧 / EEVEE）
```

---

## 四、最核心的新增件：`common/timeline.py`

core 的 `tts_build.py` 产出 `script/timeline.json`（每句/每字幕块的
from/to，单位**帧**）。blender 侧的一切动画都必须以帧号定位。

`Timeline` 类把 JSON 转成**按帧索引的事件表**：

```python
from common.timeline import Timeline

tl = Timeline("script/timeline.json")
tl.frame_of("S02")        # → 116（句子起始帧）
tl.end_of("S02")          # → 207（句子结束帧）
tl.frame_of("S01.c1")     # → 41（第 1 个字幕块起始帧）
tl.next_event(116)        # → 116 之后最近的事件帧
tl.subtitle_at(150)       # → 该帧的字幕文本
tl.keyframes(["S01","S02"])  # → 排序去重的关键帧号
tl.to_seconds(116)        # → 3.87
```

**为什么需要它**（Blender 原生 API 看着够用的三处不一致）：

1. core 帧号从 **1** 起，Blender `frame_start` 任意；多场景渲染要靠
   `frame_offset` 换算
2. core 一句 = 多个字幕块（`|` 切分），场景要按**块**做动作，需展平
3. 章节卡 / 段末停顿散落在 `chapters` / `para` 字段，场景要直接问
   「下一个事件在哪」

**已单测**（`template/common/test_timeline.py`，12 个用例全过，
用 manim 样片《梯度下降的公式》的真 timeline.json 3962 帧验帧号语义）：

```bash
~/.venvs/video-craft/bin/python backends/blender/template/common/test_timeline.py
# Ran 12 tests in 0.002s — OK
```
> ⚠ **12 个用例里有 9 个依赖 manim 样片的 timeline.json**（`TestWithRealTimeline`）。
> 在 skill 仓库内跑全过；但 `new_project.sh` 建出的新项目里那 9 个会 **skip**
> （新项目没有 `backends/manim/`）。想跑全套就在 skill 仓库内跑上面这条命令。


---

## 五、TimedScene：帧级驱动的场景基类

manim 后端用 `self.wait(秒)` + 帧预算；blender 侧同理。Blender 原生能精确到帧，
但缺三样：帧号起点换算、字幕、帧预算核对。`TimedScene` 一次解决。

```python
class OB01(TimedScene):
    span = ["S01", "S02"]        # 本场景覆盖的 timeline 事件（帧预算核对用）

    def construct(self):
        tl = self.timeline()
        f2 = tl.frame_of("S02")
        f_end = tl.end_of("S02")

        cube = self.cube("cube", loc=(0, 0, 0), size=1.4,
                         color=style.WHITE, emission=style.PURPLE,
                         emission_strength=0.6)
        self.show(cube, until=f2)                       # 入场（24 帧）
        self.move(cube, to=(1.2, 0, 0), until=f_end, frames=60)  # 位移
        self.breathe(cube, until=f_end, amount=0.04, period=50)  # 持续呼吸
```

### 动作原语（全部吃**全片绝对帧号**）

| 原语 | 作用 | 备注 |
|---|---|---|
| `show(*obs, until, frames=24)` | 缩放 0→1 入场 | tail 只推进到入场结束帧，给后续动作留空间 |
| `hold(until)` | 停留（画面不变） | ⚠ 纯 hold 会被 QC 判「真静」 |
| `move(ob, to, until, frames=30)` | 位移（缓出） | 显式打起始帧关键帧 |
| `breathe(ob, until, amount, period)` | 三角波呼吸（持续动作） | 替代 remotion 的「常动层」 |
| `turn(ob, axis, until, turns)` | 持续旋转 | ⚠ 见下面「旋转不可见」 |
| `key_at(ob, frame_abs, **props)` | 任意属性打关键帧 | 逃生舱 |

### 🔴 动作游标必须是 per-object（实测踩过的最深 bug）

第一版用「全局单游标」：`title.breathe()` 把游标推到 f207 后，
`cube.show()` 从 **f207** 开始打关键帧 → 全部落在场景结束帧之外 → 被裁掉
→ **立方体 scale 恒 0、整个物体不出现**（而 fcurve 看起来是有的，
只是帧号 207–209 超出渲染范围）。

已改为 `self._tails[ob.name]` 每物体独立跟踪。

---

## 六、旋转不可见的坑（blender 特有，QC 会误判）

**轴对称物体绕自身对称轴旋转，像素级完全不可见。**

实测（1280×720，EEVEE，单面光源）：

| 物体 | 旋转 | 渲染结果 |
|---|---|---|
| 立方体（size 1.4，单材质） | 绕 Y 转 90° | **逐字节相同**（diff = 0） |
| 圆锥（radius 0.5，单材质） | 绕 Y 转 90° | **逐字节相同**（diff = 0） |
| 文本 "ROTATE"（自发光） | 绕 Y 转 90° | **27473 px 变化**（横排变竖排） |
| 球体 | 位移 ±2 单位 | 93044 px 变化 |

**根因**：单面光源下，立方体各面灰度一致；旋转只改面与面的**位置关系**，
不改任何像素值。降采样 + JPEG 后更是完全抹掉。

**要「看到物体在转」，必须满足其一**：

1. 物体有方向性（文本、箭头、L 形、非等高长方体）
2. 材质有纹理，或每个面单独赋不同色材质
3. 多光源 / HDRI 环境让各面明暗不同

**分镜表写法**：不要写「立方体旋转 90 度」——要写「立方体位移 + 缩放」，
或「带文字的牌子绕 Y 转 90 度」。见 `reference/storyboard.md` §四。

---

## 七、QC：core 三脚本零改动用

core 的三个读帧脚本**直接可用**（它们只读像素）。但**判据要换**，
详见 `reference/agent-qc-rules.md`。要点：

```bash
# 节奏：整片可跑（motion_check 全量 6.8s / 26 镜头，见 core/lessons.md）
~/.venvs/video-craft/bin/python core/motion_check.py --frames fin_frames \
  --shots OB01:1-308 --still-max 5.0 --no-hold

# 构图：必须带 --shots（全量会超时，见 core/lessons.md 2026-11-28 实测）
~/.venvs/video-craft/bin/python core/frame_metrics.py --frames fin_frames \
  --shots OB01:1-308 --bg flat

# 通读：输出必须在项目内（输出到 /tmp 会得到 ../Users/… 相对路径，图片全裂）
~/.venvs/video-craft/bin/python core/sheet.py fin_frames renders/sheet_v1.html 60
```

### 哪些判据沿用 / 哪些替换

| core 判据 | blender 端 |
|---|---|
| `motion_check` 最长静止 ≤3s | **放宽到 5.0s**（`--still-max 5.0`） |
| `motion_check` 末拍稳定期 hold ≥30f | **关掉**（`--no-hold`，无离场概念） |
| `frame_metrics` 主角 ≥170px 带光 | **不判**（3D 场景无「主角」概念；改用下述 blender 判据） |
| `frame_metrics` 紫色碎片 ≥8 | **只报不判**（3D 材质的紫色面积语义不同） |
| `frame_metrics` 背景碎屑 ≥10 | **只报不判**（EEVEE 的抗锯齿/阴影会产生碎屑） |
| `frame_metrics` 空场 | **沿用但改口径**：blender 的空场 = 主体 bbox 面积 < 5% 且无光活动 |

**blender 特定判据**（core 没有的，见 `reference/agent-qc-rules.md`）：

1. **帧号与分镜表对账**：每个场景实际渲出的帧数 = 声明帧数（±2 帧）
2. **字幕位置**：字幕墨迹必须落在 y637–690（`still.sh` 出图量行）
3. **物体在画面内**：物体投影 bbox 不超出安全区（用 `world_to_camera_view` 算）
4. **旋转/位移可见性**：`still.sh` 出首尾两帧，像素 diff > 10000 才算「看得到」

---

## 八、脚本用法

```bash
# 建项目
backends/blender/scripts/new_project.sh <目标目录> <slug>

# 配音 + 时间轴（core 脚本，用 venv）
cd <项目根> && ~/.venvs/video-craft/bin/python scripts/tts_build.py

# 分镜令牌替换（core 脚本）
cd <项目根> && ~/.venvs/video-craft/bin/python scripts/render_storyboard.py

# 低画质快渲单个场景（几秒）
scripts/test_render.sh OB01

# 出静帧（视觉检查闭环第一环）
scripts/still.sh OB01 150 stills/f_0150.png

# 前 N 秒样片（确认点 4，强制 EEVEE + 640×360，出 mp4）
scripts/preview.sh 30

# 可交互预览工程（.blend，每镜头一个 scene + VSE 剪辑台按绝对帧号串联）
bash scripts/preview_blend.sh           # 产出 renders/<slug>_preview.blend
bash scripts/preview_open.sh OB03 448   # GUI 打开：渲染着色 + 相机视角 + 撑满视口
bash scripts/preview_open.sh VIDEO_EDIT 1283   # 整片剪辑台（VSE 场景）

# 整片渲染（默认 EEVEE）
VC_ENGINE=eevee VER=v1 scripts/render.sh

# 终片（Cycles，慢 12 倍，先看 README §一）
VC_ENGINE=cycles VER=v1 scripts/render.sh
```

---

## 九、实测：V1 最小闭环（examples/minimal-cube/）

**跑通的完整链路**（2026-11-28，全部真实输出）：

```bash
# 1. 装 blender
brew install --cask blender
blender --background --python-expr "import bpy; print(bpy.app.version_string)"
# → 5.3.0

# 2. 建项目
bash backends/blender/scripts/new_project.sh /tmp/blend-demo blend-demo
# → blender: /opt/homebrew/bin/blender
#     bpy 5.3.0
#   project ready: /tmp/blend-demo (slug=blend-demo, backend=blender)

# 3. 写解说词 + 跑 TTS（core 脚本）
~/.venvs/video-craft/bin/python scripts/tts_build.py --root /tmp/blend-demo
# → 2 句分成 1 段，成片 10.3s，纯语音 5.2s
#   total_frames=308 sentences=2 chars=26 speech=5.2s rate=4.97 字/s

# 4. 低画质快渲
scripts/test_render.sh OB01
# → OK: renders/test_OB01 (308 frames, 39s, 640x360 eevee-preview)

# 5. 整片渲染
VC_ENGINE=eevee bash scripts/render.sh
# → OB01: 308 frames
#   frames rendered in 123s (eevee)
#   done: renders/blend-demo_v1.mp4 (370 frames, 123s total, engine=eevee)

# 6. core QC 读帧（不许改 core）
~/.venvs/video-craft/bin/python scripts/motion_check.py --frames fin_frames \
  --shots OB01:1-308 --still-max 5.0 --no-hold
# → OB01   10.3s     32%     2.2s  210f~  OK
#   shots failing: 0

~/.venvs/video-craft/bin/python scripts/frame_metrics.py --frames fin_frames \
  --shots OB01:1-308 --bg flat
# → | OB01 | 1–308 | 336 / 0 | 12 | 43 / 336 | 0 | 59 | 低:主角无光 |
```

**产出**：`renders/blend-demo_v1.mp4`（1280×720@30fps，370 帧 = 12.3s）
+ `fin_frames/f_0001.jpg … f_0370.jpg`（core QC 直接消费）。

**EEVEE 实测耗时**：1280×720 final **0.40 s/帧**；640×360 preview **0.13 s/帧**。
（ Cycles 1280×720：32 samples **2.82 s/帧**、64 samples **4.79 s/帧**。）

### 样片内容

`examples/minimal-cube/`：2 句解说 / 10.3s / 1 个场景（OB01）。
画面 = 标题「一个立方体」+ 立方体（位移 + 呼吸）+ 标签「90 度」+ 字幕。
**这是最小闭环验证，不是质量标尺样片**。

### 质量标尺样片（2026-11-29）

`examples/cpu-demo/`：**3′56″ / 7093 帧 / 6463 场景帧 / 14 镜头**
《CPU 是怎么干活的》。这一片是 blender 后端第一次跑满量级，也是模板层
26 条缺陷的发现来源（全部修在 `template/` 并已入库）。

实测（1280×720 EEVEE final，M 系单机）：

| 项 | 数值 |
|---|---|
| 单帧 | ≈0.40 s（与 V1 一致，场景复杂度不影响——瓶颈是固定开销） |
| 全片 | 6463 帧 ≈ 43 min（并行 2 条 render.sh 时可压到 ~30 min） |
| 装配 | symlink 序列 + `ffmpeg -framerate 30` → h264/aac 均 236.433s |
| 成片体积 | 20.6 MB（20,590,594 字节） |

开工前先看 `examples/cpu-demo/frames/overview_1..2.jpg` 建立标尺。

---

## 十、已验证 / 未验证 / V2 待办

### ✅ 已验证（本机实测，2026-11-28）

| 项 | 证据 |
|---|---|
| Blender 5.3.0 安装 + bpy 可用 | `--python-expr "import bpy"` → 5.3.0 |
| `new_project.sh` 建骨架 | `/tmp/blend-demo` 全目录 + config.json |
| `tts_build.py` 在 blender 项目里跑通 | 308 帧 timeline.json + audio.wav |
| bpy 脚本 → EEVEE 渲染 → mp4 + fin_frames/ | 370 帧，core QC 零改动读 |
| `motion_check.py` 读 blender 帧 | `OB01 32% 2.2s OK` |
| `frame_metrics.py` 读 blender 帧 | 19s 出表（必须 `--shots`） |
| `timeline.py` 单元测试 | 12/12 过（真 timeline.json 验帧号） |
| EEVEE / Cycles 耗时对比 | 见 §一 表格 |
| 字幕落在 remotion 字幕带 y637–690 | still 量墨迹行 660–684 |
| 旋转不可见坑 | 立方体/圆锥 diff=0，文本 diff=27473 |

### ⚠ 设计但未验证

| 项 | 状态 |
|---|---|
| Cycles GPU（Metal） | 未测（本机 CPU 实测） |
| Blender MCP（路 B） | 未测，V1 不走 |
| 多场景拼接 + `.frame_offsets.json` 字幕对齐 | 脚本已写（gen_frame_offsets.py 单测过），**未做多场景端到端验证** |
| Cycles 降本（采样子集 / 只对部分镜头上 Cycles） | 未测 |
| HDRI 环境光照 | 未测（`style.black_world()` 已留 strength 参数） |
| 中文字体（Noto Sans SC）显式安装 | 未装；本机走系统回退能渲染 |
| 玻璃 / 金属 / 折射材质 | 未测（`style.principled()` 参数已留） |

### V2 待办

1. **多场景端到端**：3+ 个 OBxx 场景 + 分镜表 → `.frame_offsets.json` →
   拼接后字幕对齐验证（manim 后端 V2 做过同类，可照做）
2. **质量标尺样片**：一条 30–60s 真 3D 片（芯片拆解 / 机械原理 / 建筑生长），
   对标 remotion 的 `examples/rag/`
3. **agent-qc-rules.md 的 blender 判据实测校准**：V1 只给了判据定义，
   阈值要用真样片跑一遍再定
4. **Cycles 混合渲染**：只对需要路径追踪的镜头上 Cycles，其余 EEVEE，concat
5. **HDRI + 多光源**：让旋转可见（解「旋转不可见」的另一条路）
6. **纹理 / 多面材质**：同上
7. **`preview.sh` 的 ffmpeg concat 在 >2 场景时的帧号连续性**：V1 只验了单场景

---

## 十一、与 manim 后端的结构对应（照 manim 的形状做）

| manim | blender | 差异 |
|---|---|---|
| `common/style.py` | 同名 | manim 提供 remotion→manim 坐标换算；blender **不提供**（3D 无左上原点，只有相机投影标定表） |
| `common/subtitle.py` | 合入 `timed_scene.py._setup_subtitle()` | blender 用 `hide_render` 关键帧切换文本对象 |
| `common/timed_scene.py` | 同名 | manim 包 `Scene`；blender 是独立类（脚本模式，`render()` 里取 `bpy.context.scene`） |
| `common/formula.py` | 无 | blender 不做公式排版（那是 manim 的活） |
| `common/timeline.py` | **同名，新增** | manim V1 没有（V2 才补 frame_offset）；blender V1 就有 |
| `scripts/env.sh` | 同名 | manim 管 cairo/texlive；blender 只找 `BLENDER_BIN` |
| `scripts/render.sh` | 同名 | manim 逐 Scene 用 manim CLI；blender 逐场景 `blender --background --python` |
| `scripts/gen_frame_offsets.py` | 同名 | 解析 OBxx 而非 DPxx |
