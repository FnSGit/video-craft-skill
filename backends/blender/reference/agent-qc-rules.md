# Blender 后端 QC 判据（V1，最小闭环校准）

> 来源：`examples/minimal-cube/` 最小闭环实测（2026-11-28）
> 样片：308 帧 = 10.3s，1 个场景，2 句解说，EEVEE 1280×720
> ⚠ V1 只有最小闭环，**阈值未用真样片充分校准**。V2 用质量标尺样片再定。

---

## 一、最重要的结论：core 判据在 blender 上半数不适用

`core/motion_check.py` / `frame_metrics.py` 的判据是为 **remotion 概念片**定的
（黑底 MG、一句一镜头、主角 ≥170px 带光）。blender 3D 片的视觉语言不同：

| 判据 | remotion 语义 | blender 现实 |
|---|---|---|
| 主角 ≥170px 带光 | 每镜头一个大字/图元 | 3D 物体尺寸由**相机距离**决定，没有「主角」 |
| 紫色柔光给重点 | 唯一一处高亮 | 紫 = 自发光材质/灯光，面积可以很大 |
| 背景碎屑 ≥10 | 星点/噪点 | EEVEE 抗锯齿/阴影边界会产生碎屑 |
| 入场/离场 | α 渐变 | 3D 物体「离场」= 移出画面或 scale 归零 |
| 空场 | 无主角且无光 | 3D 场景可能「有物体但全黑」 |

**结论：`frame_metrics.py` 的输出在 blender 端只能当「线索」，不能当「判据」。**

---

## 二、三层 QC（从松到严）

### 第 1 层：`motion_check.py --still-max 5.0 --no-hold`（粗筛）

```bash
~/.venvs/video-craft/bin/python core/motion_check.py --frames fin_frames \
  --shots OB01:1-308,OB02:309-600 --still-max 5.0 --no-hold
```

- `--still-max 5.0`：3D 片的「结构展示」需要停留时间比 MG 片长
- `--no-hold`：3D 物体无「末拍离场」概念
- **报 fail 不一定是问题**，进第 2 层确认

**V1 实测**：`OB01 10.3s 32% 2.2s 210f~ OK`（最小闭环）。

### 第 2 层：全分辨率静止检测（确认是否真死寂）

`motion_check` 用 320×180 降采样，**blender 的小幅运动会完全消失**
（与 manim 同病，见 `backends/manim/reference/qc-criteria.md` §一）。

更严重的是：**640×360 的 preview 渲染会让位移也消失**。
V1 实测：立方体位移 1.2 世界单位（≈100px），640×360 下相邻帧
`changed px (fullres >25) = 0`，而 1280×720 下是 76162 px。

```python
import subprocess, numpy as np, glob, os
from PIL import Image
frames = sorted(glob.glob('fin_frames/f_*.jpg'))
prev = None; chg = 0
for p in frames:
    a = np.asarray(Image.open(p).convert('L')).astype(int)
    if prev is not None and int((np.abs(a - prev) > 25).sum()) > 0:
        chg += 1
    prev = a
ratio = chg / (len(frames) - 1)
print(f"动作覆盖率 {ratio:.1%}（{chg}/{len(frames)-1}）")
# 判据：< 20% → 镜头太静，回第 3 层确认是「真静」还是「小幅运动被抹掉」
```

**判据**：动作覆盖率 < 20% 且第 3 层确认无元素位移 → 真死寂，修。

### 第 3 层：物体矩阵追踪（确认小幅运动是否存在）

对「报 fail 但应该有运动」的场景，直接查物体的 `matrix_world`：

```python
# 在 blender 里跑（--python-expr 或场景脚本里 print）
for f in (start, mid, end):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    print(f, ob.location, ob.rotation_euler, ob.scale)
```

矩阵持续变化 = 有运动，`motion_check` 的 fail 是降采样误报。

---

## 三、`frame_metrics.py` 的判据替换表

### ❌ 不判（remotion 特定语义）

| 判据 | 为什么不判 |
|---|---|
| `低:主角<170px` | 3D 无「主角」概念；尺寸由相机决定 |
| `低:主角无光` | 3D 的光来自灯光/自发光，不是「柔光」 |
| `低:紫色碎片≥8` | 紫 = 材质/灯光色，面积语义不同 |
| `中:背景碎屑≥10` | EEVEE 抗锯齿/阴影边界天然产生碎屑 |

### ✅ 沿用（改口径）

| 判据 | remotion | blender |
|---|---|---|
| `中:静止N帧(>3s)` | >3s | **>5s**（`--still-max 5.0` 同口径） |
| `高/中:空场(主体<110px>45帧)` | 主角 <110px | **主体 bbox 面积 < 画面 5% 且无光活动** |

### 🆕 blender 特定判据（core 没有的）

#### B1. 帧号与分镜表对账

每个场景实际渲出的帧数 = 分镜表声明帧数（±2 帧）。

```bash
# render.sh 已打印每场景帧数；对账：
ls fin_frames | wc -l          # 应 = 分镜表总帧数
```

超了/少了 → 改场景 `until` 或分镜表。不改 → 多场景拼接字幕错位。

#### B2. 字幕位置（墨迹必须落在 637–690 行）

```python
from PIL import Image
import numpy as np
a = np.asarray(Image.open("stills/OB01_0150.png").convert("L")).astype(int)
mask = a > 60                    # 墨迹掩码
sub = mask[637:691]
ys = np.where(sub.any(axis=1))[0]
assert len(ys) > 0, "字幕带内无墨迹"
# 判据是「带外无墨迹」，不是「不触边」——字形可能恰好填满带（如含逗号、
# 下伸部），触边仍属正常。实测 12 个场景字幕中心 659-665，带外全干净。
assert not mask[625:637].any(), "字幕上方（内容区）有墨迹渗入"
assert not mask[691:701].any(), "字幕下方有墨迹渗入"
```

> ⚠ **两条曾经踩过的坑**：
> 1. 不要用「行均值 `rm[y] > 60`」判字幕。那是在字幕**平躺压扁**时标定的
>    （19 行墨迹挤在一起，单行均值才够 60）。字幕立起后摊到 43 行，
>    单行均值降到 ~13（实测），**全片 14 个镜头都会误报 FAIL**。
> 2. `SUBTITLE_Y` 是 V1 的错误常量（把景深当竖直轴）。现在字幕由
>    `TimedScene._setup_subtitle()` 按屏幕行 663 自动摆，不需要手工标定。
>    换机位才需要重新验证。

#### B3. 物体在画面内（投影 bbox 不出安全区）

```python
# 在 blender 里算（场景脚本末尾 print）
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
pts = []
for dx in (-0.7, 0.7):
    for dy in (-0.7, 0.7):
        for dz in (-0.7, 0.7):
            p = ob.matrix_world @ Vector((dx, dy, dz))
            co = world_to_camera_view(scene, cam, p)
            pts.append((co.x * 1280, (1 - co.y) * 720))
xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
print(f"bbox x[{min(xs):.0f},{max(xs):.0f}] y[{min(ys):.0f},{max(ys):.0f}]")
# 判据：x ∈ [0,1280]、y ∈ [100, 630]（不压字幕带、不进 HUD 区）
```

#### B4. 动作可见性（首尾两帧 diff > 10000）

这是「旋转不可见」坑的检测手段（README §六）：

```python
a = np.asarray(Image.open("stills/OB01_first.png").convert("L")).astype(int)
b = np.asarray(Image.open("stills/OB01_last.png").convert("L")).astype(int)
diff = int((np.abs(a - b) > 25).sum())
# 判据：diff > 10000。低于这个值说明「动作在像素上不可见」，
#       多半是对称物体旋转或幅度太小——回去改分镜/物体。
```

#### B5. 3D 结构正确性（人工，QC 的命门）

`motion_check` / `frame_metrics` 都查不出来：

1. **结构对**：芯片引脚数、齿轮传动比、建筑层数——对照调研文档逐个核
2. **比例对**：物体间的相对大小符合事实（星球直径比、零件尺寸比）
3. **遮挡对**：该被挡住的部分真被挡住（3D 渲染自动做，但要确认相机角度没穿帮）
4. **光照合理**：阴影方向一致（多光源时最容易乱）

---

## 四、引擎选择对 QC 的影响

| 引擎 | QC 用途 | 注意 |
|---|---|---|
| EEVEE | **所有 QC 迭代** | 0.40 s/帧，改一版看一版 |
| Cycles | **只验终片画质** | 4.79 s/帧；QC 用它跑一轮 = 1 小时起步 |

**纪律**：QC 全程 EEVEE。只有「确认 EEVEE 的材质/光影达到交付标准」
才用 Cycles 渲几条抽检。

---

## 五、V1 实测数据（最小闭环）

```
$ motion_check.py --frames fin_frames --shots OB01:1-308 --still-max 5.0 --no-hold
OB01   10.3s     32%     2.2s  210f~  OK
shots failing: 0

$ frame_metrics.py --frames fin_frames --shots OB01:1-308 --bg flat
| OB01 | 1–308 | 336 / 0 | 12 | 43 / 336 | 0 | 59 | 低:主角无光 |
标记合计：高 0 / 中 0 / 低 1。
```

- `低:主角无光` = **预期不判**（见 §三 ❌ 表）
- `空场 12` = 帧头 lead 期间（f1–f40 无字幕无物体）——**可接受**，
  但如果整片都有长空场，说明分镜的入场太晚
- `柔光 43/336` = 立方体的紫自发光被算进柔光，语义与 remotion 不同，**只报**

---

## 六、判据汇总（blender 端）

| 项 | 判据 | 命令/方法 |
|---|---|---|
| **紫件饱和** | 紫件 `B−R 核心簇中位 ≥ +65`（V1 只有 +42 = 发白紫） | `python3 scripts/probe_purple.py <帧目录> --shot OBxx` |
| **3D 感（硬判据）** | 每镜头 **OBLIQUE ≥ 40%**（正对面投影面积占比 <60%） | `VC_ROOT=<项目> Blender -b --python core/probe_flatness.py -- <场景>` |
| 版式抽样 | 字幕带外无墨迹（631–**635** / 691–706）、内容 90–630；636/690 留抗锯齿余量 | `STEP=25 spot_qc.py <帧目录> <项目根>` |
| 节奏（成片） | 最长静止 ≤3s（**这是 blender 的真实阈值，见下表校准结论**） | `motion_check --frames fin_frames --shots ... --no-hold` |
| 节奏（粗筛） | 最长静止 ≤5s，无 hold 判据 | `motion_check --still-max 5.0 --no-hold` |
| 节奏（确认） | 全分辨率动作覆盖率 ≥20% | §二 第 2 层脚本 |
| 节奏（真静） | 矩阵无变化才算死寂 | §二 第 3 层 |
| 帧号对账 | 每场景帧数 = 声明（±2 帧） | §三 B1 |
| 字幕位置 | 墨迹 y637–690 | §三 B2 |
| 物体在画面内 | bbox 不出安全区 | §三 B3 |
| 动作可见性 | 首尾 diff >10000 px | §三 B4 |
| 主角/光/紫/碎屑 | **不判** | — |
| 3D 结构正确性 | 人工对照调研文档 | §三 B5 |
| 引擎 | QC 全程 EEVEE | §四 |

---

## 七、校准结论（cpu-demo 样片，2026-11-29）

**`--still-max` = 3.0 是对的，不需要放宽到 manim 的 5.0。**

14 镜头 / 6463 帧实测（`--frames fin_frames`）：13 个镜头最长静止 ≤1.4s，
唯一超标的是 OB02 的 6.2s —— 那是**真缺陷**（248px 封装板 breathe ±1.2%
只有 3px 边长变化，帧间变化像素 = 0），不是阈值问题。改成 ±2.5%/周期 70 后
合格。**放宽到 5.0 会漏掉这个真实缺陷**，所以 blender 端固定用 3.0。

V2 其余待校准项：
1. ~~`--still-max` 的真实下限~~ → 已校准为 3.0
2. **空场判据的 5% 阈值**：V1 定的经验值，未验证
3. **动作覆盖率的 20% 阈值**：同上
4. ~~多场景的字幕对齐验证~~ → 已验：14 镜头（含 2 个 dolly）字幕全程
   637–690，判据「带外无墨迹」通过 285 抽样帧
5. **Cycles 终片的画质判据**：V1 未做（无 Cycles 样片）
