# Blender 后端构建规则（派构建 agent 用）

> 用法：阶段 5b 派 agent 写 `scenes/OBxx.py` 时，把本文件 + 分镜表 + 调研文档
> 一起给它。它只写 bpy 脚本，不碰 core/。

---

## 零、开工前必读（三个文件，按顺序）

1. `backends/blender/README.md` §零（环境坑）+ §一（引擎耗时）+ §六（旋转不可见）
2. `backends/blender/reference/storyboard.md`（分镜格式）
3. `backends/manim/reference/qc-criteria.md` §一（`motion_check` 降采样口径的局限）

---

## 一、铁律（违反任何一条直接打回）

### 1. 不许改 `core/`

core 是渲染器无关层，两个后端共用。你的适配全放 `backends/blender/`。
想改 core 的判据？在报告里写「建议 core 改 X」，主会话裁定。

### 2. 场景脚本顶部必须注入 sys.path

Blender 5.x 不读 `PYTHONPATH`（README §零实测）。模板 `scenes/OB01.py` 已带：

```python
import os, sys
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene
from common import style
```

**复制模板改，不要从零写。**

### 3. 所有帧号用全片绝对帧号

`show(until=...)` / `move(until=...)` / `breathe(until=...)` 吃的都是
**全片绝对帧号**（与 timeline.json 同源）。从 `tl.frame_of("S01")` 取，不要手写数字。

```python
# ✅ 对
f2 = tl.frame_of("S02")
self.show(cube, until=f2)

# ❌ 错：手写帧号，改一个字幕全错位
self.show(cube, until=116)
```

### 4. 覆盖 `setup()` 时必须先 `clear_scene()`

默认场景有 Cube/Light/Camera，不删会挡画面（README §零）。

```python
def setup(self):
    self.clear_scene()          # ← 必须
    self.make_camera()          # 或自定义机位
    self.make_area_light()
```

---

## 二、视觉检查闭环（blender 的独特价值）

blender 后端最强的地方：**EEVEE 出静帧 0.75s/张，agent 能快速迭代**。

### 闭环纪律（每个场景至少跑 2 轮）

```text
第 1 轮：写场景 → test_render.sh（低分，看能不能跑）
   ↓ 能跑
第 2 轮：still.sh 出 2-3 张关键帧 → 看图 → 改 → 再出图
   ↓ 构图/字号/字幕位置都对
第 3 轮：render.sh 出整段 → motion_check 读帧
```

**「看图」不是可选项**。blender 的 3D 构图无法从代码推断——
相机差 1 度、物体差 0.1 单位，画面就是另一个样子。

### 每轮必出的三张 still

| 帧 | 看什么 |
|---|---|
| 场景第一帧 | 物体是否在画面内、字号是否够大、有没有被默认 Cube 挡 |
| 场景中间帧 | 动作是否在进行、物体位置是否符合分镜 |
| 场景最后一帧 | 落位构图、字幕是否压在物体上 |

```bash
scripts/still.sh OB01 <帧号> stills/OB01_<帧号>.png
```

### 出图后必须量的四个数（用 core venv 的 Python）

```python
from PIL import Image
import numpy as np
a = np.asarray(Image.open("stills/OB01_0150.png").convert("L")).astype(int)
mask = a > 60          # 墨迹掩码（不是行均值）

# 1. 字幕墨迹行（必须落在 637–690）
#    ⚠ 不要用「行均值 rm[y] > 60」——那是在字幕**平躺压扁**时标定的：
#      19 行墨迹挤在一起，单行均值才够 60。字幕立起后摊到 43 行，
#      单行均值必然降到 ~13（实测），14 个镜头会全部误报 FAIL。
sub = mask[637:691]
ys = np.where(sub.any(axis=1))[0]
assert len(ys) > 0, "字幕带内无墨迹（字幕没渲染出来？）"
# 墨迹必须完整落在带内：不能贴住上/下边（贴边说明越界了）
assert ys.min() > 0 and ys.max() < sub.shape[0] - 1, \
       f"字幕墨迹 {ys.min()+637}-{ys.max()+637} 触到或超出 637-690"

# 2. 主体 bbox（内容区 90–630，剔除字幕带）
content = mask[90:631]
yc, xc = np.where(content)
assert yc.min() > 0 and yc.max() < content.shape[0] - 1, \
       f"主体触到内容区边界: {yc.min()+90}-{yc.max()+90}"

# 3. 首尾帧动作可见性（diff > 10000，否则是「旋转不可见」坑）
b = np.asarray(Image.open("stills/OB01_0300.png").convert("L")).astype(int)
diff = int((np.abs(a - b) > 25).sum())
assert diff > 10000, f"动作不可见: diff={diff}"

# 4. 空场检测（墨迹占比 > 5%）
assert float(mask.mean()) > 0.05, "画面太空"
```

> 更省事的做法：用 `scenes/qc.py`（如果有）或直接看
> `scripts/still.sh <OBxx> <帧> out.png` 出的图——**人眼扫一眼比写断言快**。
> 断言的价值在于拦住「文字根本没渲染出来」这类静默失败。

---

## 三、动作原语怎么用

| 想要的效果 | 用哪个 | 注意 |
|---|---|---|
| 物体出现 | `show(ob, until=f)` | 24 帧缩放入场；之后不会自动动 |
| 物体消失 | **V1 没有** | 用 `key_at(ob, f, scale=(0,0,0))` 手动 |
| 物体移动 | `move(ob, to=(x,y,z), until=f, frames=60)` | 缓出；起始帧自动打关键帧 |
| 物体持续呼吸 | `breathe(ob, until=f, amount=0.04, period=50)` | 替代 remotion 的「常动层」 |
| 物体持续旋转 | `turn(ob, axis="y", until=f, turns=0.25)` | ⚠ 先看 §四 |
| 任意属性 | `key_at(ob, f, location=..., rotation_euler=..., scale=...)` | 逃生舱 |

### 「入场即停」是缺陷

core/lessons.md 第四片教训：4/6 镜头静止帧 42–72%，用户第一反应是
「能不能用更丰富的动效」。

**规则**：入场后不许完全静止 > 2 秒。超过就用 `breathe()`。

```python
# ❌ 错：入场后躺平到场景结束
self.show(cube, until=f2)
self.hold(f_end)

# ✅ 对：入场 + 持续呼吸
self.show(cube, until=f2)
self.breathe(cube, until=f_end, amount=0.04, period=50)
```

---

## 四、⚠ 旋转不可见（写分镜前先想清楚）

**轴对称物体绕自身对称轴旋转，渲染结果逐字节相同。** 实测：立方体绕 Y 90°、
圆锥绕 Y 90°，`np.abs(a-b).max() == 0`。

### 三条出路

1. **用有方向性的物体**：文本、箭头、L 形、非等高长方体
2. **给每个面赋不同材质**（要多面不同色）
3. **加多光源 / HDRI**（各面明暗不同）

### 分镜表层面的规避

不要写「旋转 90 度展示结构」。改写：

| 题材 | ❌ | ✅ |
|---|---|---|
| 芯片拆解 | 芯片旋转 | 芯片位移 + 外壳渐隐 + 内部逐层高亮 |
| 机械原理 | 齿轮旋转 | 齿轮切线传动（两个齿轮互相啮合位移）+ 标记点 |
| 建筑生长 | 建筑旋转 | 建筑分段生长（`scale` y 轴逐段拉伸） |

---

## 五、多物体共用时间轴

`TimedScene` 的动作游标是 **per-object** 的（README §五踩坑记录）：
`title.breathe()` 推到 f207 不影响 `cube.show()` 从 f25 开始。

所以可以自由地：

```python
title = self.text("标题", loc=(0, 2.4, 0), size=style.FONT_TITLE)
self.show(title, until=f2)
self.breathe(title, until=f_end, amount=0.02, period=70)

cube = self.cube("cube", loc=(0, 0, 0), size=1.4)
self.show(cube, until=f2)                       # 从 title 的 tail 之后开始？不，从 cube 自己的 tail（f1）
self.move(cube, to=(1.2, 0, 0), until=f_end, frames=60)
self.breathe(cube, until=f_end, amount=0.04, period=50)
```

⚠ 注意：`show(cube, until=f2)` 的 `until` 是**入场截止帧**，
实际占 24 帧，tail 推进到 f25。所以 `move(..., until=f_end)` 有 f25→f_end 的空间。

---

## 六、材质速查

```python
from common import style

# 白主体 + 紫自发光（对齐 remotion 的「紫柔光给当前重点」）
cube = self.cube("cube", size=1.4, color=style.WHITE,
                 emission=style.PURPLE, emission_strength=0.6)

# 金属（Cycles 下才好看；EEVEE 下需要环境光）
bolt = self.cube("bolt", size=0.3, color=style.WHITE,
                 metallic=1.0, roughness=0.2)

# 纯发光文字（不用灯照也亮）
label = self.text("标签", loc=(0, -2.65, 0), size=style.FONT_LABEL,
                  color=style.PURPLE, emission=style.PURPLE, emission_strength=2.0)
```

`style.principled()` 自动处理 4.x/5.x 的 emission 输入名差异。

---

## 七、帧预算核对

`TimedScene.render()` 结束自动核对：场景实际帧数 vs 分镜表声明区间。
超了会打 `⚠ OB01: span [...] 覆盖 f{a}-{b}，超出声明区间 [...]`。

**看到 ⚠ 就改**：要么改场景的 `until` 参数，要么改分镜表。
不改 → 多场景拼接时字幕错位（manim V2 踩过，见其 qc-criteria.md §五）。

---

## 八、BUILD_NOTES 必写

每个场景文件末尾或单独的 `BUILD_NOTES.md` 记录：

1. **偏离分镜表的地方 + 理由**（换尺寸、改机位、加物体）
2. **自建算例的验算**（如果画面上有数字）
3. **未解决的问题**（如「这个镜头 EEVEE 下阴影不对，要 Cycles」）
4. **实测数据**：渲了多少帧、多少秒、still 的 diff 读数

**报告要抽验**（core/lessons.md 第二片教训：不要照抄 agent 自评）。
主会话会自己跑 `motion_check` / `frame_metrics` 复核。

---

## 九、常见错误速查

| 症状 | 根因 | 修法 |
|---|---|---|
| `ModuleNotFoundError: No module named 'common'` | 没注入 sys.path | 用模板顶部那两行 |
| 渲染出来「只有一块灰」 | 默认 Cube 没删 | `setup()` 第一行 `clear_scene()` |
| 物体完全不出现（fcurve 却有） | 关键帧帧号超出渲染范围 | 用 `until=tl.frame_of(...)`，别手写 |
| 字幕看不到 | `_setup_subtitle()` 没被调 | 用 `TimedScene.render()` 入口，别自己写 |
| 字幕位置偏 | `SUBTITLE_Y` 与机位不匹配 | 改机位必须重新标定（README §七） |
| `motion_check` 报「真静」 | 入场后没持续动作 | 加 `breathe()` |
| 旋转看不出 | 轴对称 + 单材质 | 见 §四 |
| Cycles 渲不完 | 1280×720@64samples 是 4.79 s/帧 | 用 EEVEE 迭代，终片再评估 |
