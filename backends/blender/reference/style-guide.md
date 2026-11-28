# Blender 后端风格指南

> 目标：与 remotion / manim 后端视觉基调一致，同一系列不同集可混用。
> 本文件的数值**全部实测标定**（2026-11-28，Blender 5.3.0，1280×720@30fps，
> 默认相机机位）。

---

## 一、画幅与帧率

| 项 | 值 | 来源 |
|---|---|---|
| 分辨率 | 1280×720 | remotion 模板 |
| 帧率 | 30 fps | 同上 |
| 背景 | 纯黑 `#000000` | remotion `--bg` |
| 色彩空间 | sRGB（默认） | Blender 默认 |

`common/style.py` 的 `W, H, FPS` 与 `render.sh` 的 `VC_RESOLUTION` 是权威来源。

---

## 二、调色板（对齐 remotion `src/ui.tsx` / manim `common/style.py`）

| 名字 | 值 | 用途 |
|---|---|---|
| `BLACK` | `(0,0,0,1)` | 世界底 |
| `WHITE` | `(1,1,1,1)` | 主文字/主体 |
| `PURPLE` | `(0.655,0.545,0.980,1)` = `#A78BFA` | 强调/当前重点 |
| `DIM` | `(0.541,0.561,0.639,1)` = `#8A8FA3` | 次要文字 |
| `GREY` | `(0.227,0.247,0.322,1)` = `#3A3F52` | 结构线 |

### 紫色的使用纪律

remotion 端「紫柔光只给唯一一处当前重点」。blender 端**放宽**（同 manim）：

- 每步/每个阶段可以有一处紫色重点
- 但**同一帧内不超过 2 处**（3D 场景元素多，全紫等于全不紫）
- 紫色 = 自发光材质（`emission=PURPLE, emission_strength=0.6`）
  或紫色面光

---

## 三、机位与字号的换算表（核心）

### 默认机位（所有场景共用）

```python
CAM_LOC = (0.0, -7.2, 0.9)      # 相机位置
CAM_ROT = (1.507, 0.0, 0.0)     # radians(86.4°)，看向原点略向下
CAM_FOCAL = 50.0                # mm
```

### 世界 size → 屏幕像素高（实测）

| size | px 高 | 字号常量 | 用途 |
|---|---|---|---|
| 0.24 | ≈44 | `FONT_SUBTITLE` | 字幕（对齐 remotion 44px 规范） |
| 0.26 | ≈47 | `FONT_SMALL` | 小标注 |
| 0.35 | ≈63 | `FONT_TEXT` | 说明文字 |
| 0.44 | ≈80 | `FONT_LABEL` | 标签 |
| 0.53 | ≈96 | `FONT_TITLE` | 标题 |
| 1.40 | ≈250 | — | 主体物体 |

> 关系近似线性：`px ≈ size × 183`（默认机位、focal 50mm）。

### 世界 y → 屏幕 px（竖直线，x=0）

| 世界 y | 屏幕 px | 用途 |
|---|---|---|
| +2.40 | 405 | `SAFE_TOP_Y` 标题 |
| +1.50 | 419 | 上部标注 |
| 0.00 | 451 | `CENTER_Y` 画面中心 |
| -1.50 | 500 | 下部标注 |
| -2.65 | ≈549 | 标签（`SAFE_BOTTOM_Y + 0.35`） |
| -3.00 | 583 | `SAFE_BOTTOM_Y` 内容下界 |
| -3.50 | 660–684 | `SUBTITLE_Y` 字幕带（remotion 规范 y637–690） |

**安全区**：内容必须在 `y ∈ [+2.4, -3.0]`（px 405–583）。
字幕带 `y < -3.0` 是禁区。

### ⚠ 换机位必须重新标定

上表**只在默认机位下成立**。相机 dolly / 换 focal 后：
- 物体屏幕尺寸变（dolly 近 → 大）
- 字幕位置错（`SUBTITLE_Y` 失效）

**标定方法**：

```bash
scripts/still.sh OB01 <帧> stills/calib.png
```

```python
from PIL import Image
import numpy as np
a = np.asarray(Image.open("stills/calib.png").convert("L")).astype(int)
rm = a.mean(axis=1)
sub = [y for y in range(0, 720, 2) if rm[y] > 60 and y > 500]
print("字幕墨迹行:", sub[0], sub[-1])   # 调 SUBTITLE_Y 使这个区间 = 637–690
```

---

## 四、灯光

### 默认一盏面光

```python
make_area_light(loc=(3.0, -2.0, 5.0), energy=800, size=5.0)
```

- 位置在物体右前上方，制造单侧明暗 → 有体积感
- `energy=800`：EEVEE 下白材质亮度 ≈ 130（足够 QC 的 `>100` 阈值）
- `size=5.0`：面光越大阴影越柔

### 多光源（让旋转可读的一条路）

单面光源下立方体各面灰度一致 → 旋转不可见（README §六）。
加第二盏灯（对侧、不同色温）可让各面明暗不同：

```python
# 场景脚本里
key = self.make_area_light(loc=(3, -2, 5), energy=800)
fill = self.make_area_light(loc=(-3, -2, 3), energy=300)
```

> ⚠ V1 未实测多光源下的旋转可见性，列为 V2 待办。

### 世界底

`style.black_world(strength)`：

- EEVEE 默认 `strength=0`（纯黑）
- Cycles 建议 `0.35`（否则金属全黑——路径追踪需要环境光）
  `TimedScene._setup_render()` 已自动按引擎设

---

## 五、材质

### `style.principled()` 速查

```python
style.principled(
    name,                  # 材质名
    color=WHITE,           # 基础色
    roughness=0.5,         # 粗糙度（0 = 镜面，1 = 哑光）
    metallic=0.0,          # 金属度（Cycles 下才明显）
    emission=None,         # 自发光色
    emission_strength=0.0, # 自发光强度
)
```

### 常用配方

| 效果 | 参数 |
|---|---|
| 白主体 | `color=WHITE, roughness=0.5` |
| 白主体 + 紫重点 | `color=WHITE, emission=PURPLE, emission_strength=0.6` |
| 纯发光文字 | `color=WHITE, emission=WHITE, emission_strength=3.0` |
| 金属（Cycles） | `metallic=1.0, roughness=0.2` + 世界底 0.35 |
| 玻璃（Cycles） | `roughness=0.0` + `blend_method='BLEND'`（V1 未实测） |

### ⚠ emission 输入名

`Principled BSDF` 的发光输入：4.x 之前 `Emission`，之后 `Emission Color`。
`style.principled()` 两个都试，场景代码不直接碰。

---

## 六、文字

### 文本对象

```python
self.text("文字", name="label", loc=(0, -2.65, 0), size=style.FONT_LABEL,
          color=style.PURPLE, emission=style.PURPLE, emission_strength=2.0)
```

- `align_x='CENTER'` / `align_y='CENTER'`：以 `loc` 为锚点居中
- `size` 是世界单位，用 §三 的表换算
- 黑底白字最清晰；要黑边用 `TimedScene._setup_subtitle()` 的做法
  （一层稍大的黑字垫在后面，V1 已实现）

### 中文字体

Blender 文本对象走系统字体。本机未显式装 Noto Sans SC 但中文能渲染
（系统回退）。**要稳就装**：

```bash
brew install --cask font-noto-sans-sc
```

---

## 七、持续动作（blender 端的「常动层」）

remotion 端有「常动层」纪律（core/lessons.md 第四片）。blender 端对应：

| remotion | blender |
|---|---|
| 慢推 1.0→1.05 | **相机 dolly**（真透视，更好）或物体 `breathe` |
| 主角呼吸 ±2% | `breathe(ob, amount=0.02, period=70)` |
| 光效脉冲 | 自发光 `emission_strength` 关键帧 |

### 参数经验值

| 动作 | amount | period | 视觉效果 |
|---|---|---|---|
| 标题呼吸 | 0.02 | 70 | 极轻微，几乎不可察但保证在动 |
| 标签呼吸 | 0.06 | 45 | 明显脉冲 |
| 主体呼吸 | 0.04 | 50 | 中等 |

**纪律**：入场后不许完全静止 > 2 秒（core/lessons.md 第四片教训）。

---

## 八、与 remotion / manim 的对齐清单

| 项 | remotion | manim | blender | 一致？ |
|---|---|---|---|---|
| 画幅 | 1280×720@30 | 同 | 同 | ✅ |
| 背景 | `#000000` | 同 | 同 | ✅ |
| 主色 | 白 | 同 | 同 | ✅ |
| 强调色 | `#A78BFA` | 同 | 同 | ✅ |
| 字幕 | 44px y637–690 | 同 | 同 | ✅ |
| 安全区 | 不压字幕带 | 同 | 同 | ✅ |
| 中文字体 | 思源黑体 | Noto Sans SC | 系统回退 | ⚠ 要装 font-noto-sans-sc |
| 等宽字体 | Fira Code | 同 | — | — |

---

## 九、反面对照（不要这么做）

| ❌ | 为什么 |
|---|---|
| 用 `bpy.ops.mesh.primitive_cube_add()` 后不 `clear_scene()` | 默认 Cube 挡画面 |
| 手写帧号（`until=116`） | 改一个字幕全错位 |
| 写「物体旋转 90 度」不验证可见性 | 轴对称旋转 diff=0 |
| 纯 `hold()` 到场景结束 | QC 判「真静」 |
| 640×360 预览当 QC 判据 | 位移会被降采样抹掉（实测 diff=0） |
| 一上来就 Cycles | 4.79 s/帧，迭代成本 12 倍 |
| 给同一物体连打多个 `show()` | scale 关键帧会互相覆盖 |
