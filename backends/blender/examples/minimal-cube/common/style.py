"""blender 后端的视觉基调——与 remotion / manim 后端对齐。

同一系列的不同集可能混用后端，所以配色/字号/安全区必须一致。
⚠ Blender 没有「左上角原点」的概念：3D 世界里相机看向原点，
  画面的构图由相机（location / rotation_euler / focal）决定。
  所以本模块只提供配色/字号/帧率常量与「相机机位」约定，
  不提供 remotion→blender 的坐标换算（那是 manim 的做法，2D 才能换算）。
"""
import bpy

# ---- 调色板（对齐 remotion src/ui.tsx / manim common/style.py）----
BLACK = (0.0, 0.0, 0.0, 1.0)
WHITE = (1.0, 1.0, 1.0, 1.0)
PURPLE = (0.655, 0.545, 0.980, 1.0)     # #A78BFA 强调/当前重点
DIM = (0.541, 0.561, 0.639, 1.0)        # #8A8FA3 次要文字
GREY = (0.227, 0.247, 0.322, 1.0)       # #3A3F52 结构线
BG = BLACK

# ---- 画幅（与 remotion / manim 一致；render.sh 用 VC_RESOLUTION 覆盖）----
W, H = 1280, 720
FPS = 30

# ---- 引擎 ----
ENGINE_EEVEE = "BLENDER_EEVEE"   # 实时，秒级/帧，预览与 QC 迭代
ENGINE_CYCLES = "CYCLES"         # 路径追踪，分钟/帧，仅终片

# ---- 采样 ----
# EEVEE：viewport/render 采样分开。render 侧默认 64（质量），预览侧降到 16
EEVEE_RENDER_SAMPLES = 64
EEVEE_PREVIEW_SAMPLES = 16
# CYCLES：CPU 路径追踪。16 采样 + OIDN 降噪是预览级；64 是终片级
CYCLES_SAMPLES = 64
CYCLES_PREVIEW_SAMPLES = 16

# ---- 字号（Blender 文字对象的 size 是世界单位；用相机机位换算到屏幕高度）----
# 约定：相机默认在 (0, -7.2, 0) 看向原点，focal 50mm，此时
#   文字 size（世界单位）× 投影系数 ≈ 屏幕像素高度。
# 实测（1280×720、上述机位）：size 0.5 ≈ 92px、size 1.0 ≈ 183px。
# 所以「字幕 44px」≈ size 0.24；「标题 96px」≈ size 0.53。
# 详见 reference/style-guide.md §机位与字号的换算表。
FONT_TITLE = 0.53      # ≈96px
FONT_LABEL = 0.44      # ≈80px
FONT_TEXT = 0.35       # ≈63px
FONT_SMALL = 0.26      # ≈47px
FONT_SUBTITLE = 0.24   # ≈44px（对齐 remotion 字幕规范）

# ---- 相机默认机位 ----
# 约定所有场景共用一套「正面机位」，让不同 agent 写的场景拼在一起风格统一。
CAM_LOC = (0.0, -7.2, 0.9)          # 略高于原点，俯一点
CAM_ROT = (1.507, 0.0, 0.0)         # radians(86.4°)：看向原点略向下
CAM_FOCAL = 50.0                    # mm，与 remotion 的透视直觉接近

# ---- 字幕带（世界坐标 y）----
# remotion 端字幕带 y637–690（左上原点），字幕墨迹应落在其中。
# 默认相机机位（CAM_LOC/CAM_ROT/focal 50mm）下**实测标定**（2026-11-28，
# Blender 5.3.0，size 0.24 ≈ 44px 墨迹高）：
#     y=-3.35 -> px 658-682     y=-3.50 -> px 660-684   ← 采用
#     y=-3.55 -> px 666-690     y=-3.65 -> px 676-702   y=-3.75 -> px 688-716
# 取 SUBTITLE_Y = -3.50：墨迹 660–684 居中于 637–690。
# ⚠ 相机机位/focal 一变这个值就失效——改机位必须重新标定（still.sh 出图量墨迹行）。
SUBTITLE_Y = -3.50

# ---- 世界 y → 屏幕 px 的标定表（实测，x=0 竖直线）----
# 相机 (0,-7.2,0.9) rot 86.4° focal 50mm @1280x720：
#   y=-4.00->680  -3.50->625  -3.00->583  -2.50->549  -2.00->522
#   y=-1.50->500  -1.00->481  -0.50->465   0.00->451  +0.50->439
#   y=+1.00->428  +1.50->419  +2.00->411  +2.40->405
# 内容安全区（不压字幕带 637–690）：y ∈ [+2.4, -3.0] → px 405–583
SAFE_TOP_Y = 2.40       # px 405，标题位置
SAFE_BOTTOM_Y = -3.00   # px 583，内容下界（字幕带上边 637 之上留 54px）
CENTER_Y = 0.00         # px 451，画面中心

# ---- 材质速查 ----
def principled(name: str, color=WHITE, roughness=0.5, metallic=0.0,
               emission=None, emission_strength=0.0):
    """建一个 Principled BSDF 材质（Blender 4.x/5.x 的 emission 输入名是
    'Emission Color'，3.x 是 'Emission'——两个都试，取存在的那个）。"""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = emission
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def black_world(strength: float = 0.0):
    """纯黑世界底（对齐 remotion 的 --bg #000000）。

    默认 strength=0：世界不发光，EEVEE 下黑底是纯黑；
    Cycles 下提高 strength 可当环境光用（0.3–0.5 够照亮金属）。
    """
    world = bpy.data.worlds.new("world_black")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = BLACK
    bg.inputs[1].default_value = strength
    return world


