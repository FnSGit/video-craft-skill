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

# ---- emission 强度上限（实测标定，Blender 5.3 + Standard 色调映射）----
# ⚠ **上限取决于场景有没有面光**，差 2 倍多。实测同一块板的渲出色：
#
#   A. 无灯（只有 emission）：白底+紫光 s=1.0 → RGB(211,195,253) B−R **+42**
#   B. 有灯（TimedScene.setup 的 800W 面光）：白底+紫光 s=0.55 → B−R **+21**
#                          s=1.0  → RGB(255,253,255) B−R **0**（紫完全消失）
#
# 根因：有灯时 Base Color 也反射白光，白光叠加把 B 通道提前推满。
# **实际场景都有灯**（`TimedScene.setup()` 调 `make_area_light()`），
# 所以取 B 的上限 0.55 —— 按 A 的 1.15 会渲成一片白（构建 agent 实测踩到，
# 报「白底+提高白 emission 无法表达强调」）。
#
# 更好的解法是**别用「白底 + 彩光」**：把 Base Color 同时改成强调色。
# 实测紫底+紫光 s=0.55 → RGB(210,194,251) B−R **+41**，比白底强一倍。
# 分两种底：
#   Base Color 为**白**     → 上限 0.55（超过就截白，紫完全消失）
#   Base Color 为**强调色** → 上限 0.70（紫底+紫光 0.7 时 B−R 仍有 +31）
# 想要更亮：改成强调色底，而不是加 strength（紫底 0.55 的 B−R +41 是白底两倍）。
# ⚠ 上限还取决于**灯光数量**。实测同一块紫底紫光板：
#   单面光(800)          0.55 → B−R +29
#   双面光(800 + 300)    0.55 → B−R  +8   ← 紫几乎消失
#                        0.15 → B−R +33   ← 双面光下才有紫
# 「左右对称的双面光」是为让薄板两个侧面都受光，凡是用它的场景
# （OB03 副光 / OB10-OB14 副光）**彩色文字必须降到 0.15~0.25**。
EMISSION_MAX_ACCENT = 0.55   # 白底 + 彩光（单面光）
EMISSION_MAX_TINTED = 0.70   # 彩底 + 彩光（单面光）
EMISSION_MAX_TINTED_2L = 0.25  # 彩底 + 彩光 + 双面光
# ⚠ **三点光（key+fill+rim）下还要再降**：实测同一个立方体
#   base=(0.30,0.22,0.62) + es=0.55 → B−R 只有 +16（紫几乎消失）
#   base=(0.20,0.12,0.55) + es=0.20 → B−R +62（推荐）
#   base=(0.14,0.08,0.45) + es=0.15 → B−R +85（主角）
# 规则：三点光的场景，紫件压**基色**而不是压 strength —— 压 strength 只是变暗，
# 压基色才保得住紫。
EMISSION_MAX_WHITE = 2.0     # 纯白自发光（无色相可截，只受亮度感约束）


def clamp_emission(strength: float, emission=WHITE, base=WHITE) -> float:
    """返还可用的 emission 强度上限（超过会把色相截掉）。

    **可选调用**——`principled()` 不会自动应用它。理由见文件头注释：
    自动 clamp 会把场景作者写的 1.6 静默改成 0.55，两个不同的值渲成一样，
    比「截白」更难查。需要保护时显式调。

    emission 是纯白时不受色相约束，只受亮度感约束（2.0 够用）。
    """
    if tuple(emission[:3]) == (1.0, 1.0, 1.0):
        return min(strength, EMISSION_MAX_WHITE)
    if tuple(base[:3]) == (1.0, 1.0, 1.0):
        return min(strength, EMISSION_MAX_ACCENT)
    return min(strength, EMISSION_MAX_TINTED)

# ---- 画幅（与 remotion / manim 一致；render.sh 用 VC_RESOLUTION 覆盖）----
W, H = 1280, 720
FPS = 30

# ---- 引擎 ----
ENGINE_EEVEE = "BLENDER_EEVEE"   # 实时，秒级/帧，预览与 QC 迭代
ENGINE_CYCLES = "CYCLES"         # 路径追踪，分钟/帧，仅终片

# ---- 采样 ----
# EEVEE：viewport/render 采样分开。render 侧默认 64（质量），预览侧降到 16
# ⚠ 3D 舞台下 EEVEE 的时间在阴影求交上，采样数几乎只影响时间不影响画质：
#   s64 = 4.30s/帧、s32 = 2.03s、s16 = 1.29s；16 vs 64 画质差平均 0.29 灰阶、
#   >20 灰阶的像素 0.00%（视觉不可辨）。取 32 作为 final 的折中。
EEVEE_RENDER_SAMPLES = 32
EEVEE_PREVIEW_SAMPLES = 16
# CYCLES：CPU 路径追踪。16 采样 + OIDN 降噪是预览级；64 是终片级
CYCLES_SAMPLES = 64
CYCLES_PREVIEW_SAMPLES = 16

# ---- 字号：**按屏幕墨迹像素给定**，不再用世界单位 ----
# ⚠ V1 曾给 FONT_TITLE=0.53「≈96px」这类世界单位常量，并假设世界 y 是屏幕
#   竖直轴。两处都错（2026-11-28 三个并行 agent 各自独立撞上，实测见
#   common/projection.py 头注释）：
#   1. 世界 y 是**景深**，竖直轴是 z；
#   2. 文字默认平躺在 XY 平面，法线与相机视线夹角 86.3°，掠射把字形压扁
#      14.4 倍（size=0.53 的「国」平躺 8px / 立起 115px）。
# 所以字号一律按 **想要的屏幕墨迹像素** 表达，由 projection.ink_height() 换算：
#     size = projection().ink_height(96)   # 想要 96px 墨迹
# 下面这些常量保留给「已按立起标定」的场景继续用（数值是按立起实测反推的）：
INK_TITLE = 96         # 标题墨迹高（px）
INK_LABEL = 80         # 标签
INK_TEXT = 63          # 正文
INK_SMALL = 47         # 小标注
INK_SUBTITLE = 44      # 字幕（对齐 remotion 字幕规范）

# 兼容旧代码的世界单位字号（= projection().ink_height(对应像素) 的近似值）
FONT_TITLE = 0.416     # ≈96px 墨迹
FONT_LABEL = 0.347     # ≈80px
FONT_TEXT = 0.273      # ≈63px
FONT_SMALL = 0.204      # ≈47px
FONT_SUBTITLE = 0.191   # ≈44px

# ---- 相机默认机位 ----
# 约定所有场景共用一套「正面机位」，让不同 agent 写的场景拼在一起风格统一。
# ⚠ 这些值必须与 common/projection.py 的 DEFAULT_CAM_* 一致；改任何一项，
#   projection 的换算表全部失效，需重跑标定探针。
CAM_LOC = (0.0, -7.2, 0.9)          # 略高于原点，俯一点
CAM_ROT = (1.507, 0.0, 0.0)         # radians(86.4°)：看向原点略向下
CAM_FOCAL = 50.0                    # mm，与 remotion 的透视直觉接近

# ---- 版式：**全部按屏幕像素**（左上原点），不用世界坐标 ----
# 详见 common/projection.py 的 CONTENT_* / SUBTITLE_* 常量。
# 旧版这里的 SUBTITLE_Y / SAFE_TOP_Y / SAFE_BOTTOM_Y 把景深当竖直轴，
# 已废弃，仅保留为「在 y=0 平面上落到该屏幕行所需的世界 z」，供老代码过渡：
#     SUBTITLE_Y = projection().row_to_depth_offset(663) ≈ -0.80
# 实测（y=0 平面，解析公式与 Blender world_to_camera_view 误差 <0.005px）：
subtitle_z = -0.806          # 第 663 行的 z（字幕墨迹中心）
safe_top_z = 1.528           # 第 90 行的 z（内容上界）
safe_bottom_z = -0.669       # 第 630 行的 z（内容下界）
center_z = 0.440             # 第 360 行的 z（画面竖直中心）

# ⚠ 下面三个是 V1 的错误常量，**新场景不要用**；保留只为不让旧场景文件报错。
SUBTITLE_Y = -3.50
SAFE_TOP_Y = 2.40
SAFE_BOTTOM_Y = -3.00
CENTER_Y = 0.00

# ---- 材质速查 ----
def _bsdf(mat):
    """取材质的 Principled BSDF 节点。

    ⚠ 必须按 **type** 取，不能按名字取：界面语言是 zh_HANS 时节点叫
    「原理化 BSDF」，`nodes.get("Principled BSDF")` 返回 None，
    后续解引用直接 AttributeError（Blender 5.3.0 实测，本机默认 zh_HANS）。
    """
    for n in mat.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            return n
    raise RuntimeError(f"材质 {mat.name} 没有 Principled BSDF 节点")


def _bg_node(world):
    """取世界节点的 Background。同 _bsdf：zh_HANS 下叫「背景」。"""
    for n in world.node_tree.nodes:
        if n.type == "BACKGROUND":
            return n
    raise RuntimeError(f"世界 {world.name} 没有 Background 节点")


def principled(name: str, color=WHITE, roughness=0.5, metallic=0.0,
               emission=None, emission_strength=0.0):
    """建一个 Principled BSDF 材质（Blender 4.x/5.x 的 emission 输入名是
    'Emission Color'，3.x 是 'Emission'——两个都试，取存在的那个）。"""
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = _bsdf(mat)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0:
        key = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"
        bsdf.inputs[key].default_value = emission
        # 不自动封顶：见 clamp_emission 的说明（静默改值比截白更难查）
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    return mat


def set_emission(mat, strength: float):
    """直接改材质自发光强度（打关键帧用：动作原语只覆盖 loc/rot/scale）。

    不自动封顶（见 clamp_emission 的说明）；需要保护时调用方显式 clamp。
    """
    _bsdf(mat).inputs["Emission Strength"].default_value = strength


def black_world(strength: float = 0.0):
    """纯黑世界底（对齐 remotion 的 --bg #000000）。

    默认 strength=0：世界不发光，EEVEE 下黑底是纯黑；
    Cycles 下提高 strength 可当环境光用（0.3–0.5 够照亮金属）。
    """
    world = bpy.data.worlds.new("world_black")
    world.use_nodes = True
    bg = _bg_node(world)
    bg.inputs[0].default_value = BLACK
    bg.inputs[1].default_value = strength
    return world


def standard_view_transform():
    """把 view_transform 改成 Standard。

    ⚠ Blender 5.x 默认 AgX 色调映射会**降饱和**：紫 emission 的 B−R 从 16
    掉到 2，紫色肉眼不可辨（实测）。remotion/manim 后端是 sRGB 直出，
    这里对齐成 Standard 才能保证三个后端的强调色一致。
    """
    try:
        bpy.context.scene.view_settings.view_transform = "Standard"
    except (AttributeError, TypeError):
        pass




def sweep_band(mat, base_strength: float = 0.25, sweep_strength: float = 1.6,
               width: float = 0.06, color=None):
    """在字面上扫过一道**变色**亮带 —— 返回可打关键帧的 Value 节点。

    为什么不是「变亮」：结论大字是白底受光 + 紫 emission，像素已经**饱和在 255**
    （实测 p90=255、≥250 占 24.9%），再加 emission 增益恒为 0。扫光必须改变
    **色相/发光方式**：带内的字整体换成 `color` 的纯自发光（Mix Shader），
    带外仍是原来的 Principled（白字受光）。白→紫的掠过在灰底上非常明显。

    节点链：
        Generated.Y ─ SUB(base) ─ ABS ─ LESS_THAN(width) ─→ MixShader.Fac
        Principled.BSDF ───────────────────────────────→ MixShader.A
        Emission(color, strength) ─────────────────────→ MixShader.B
    ⚠ Generated 是物体**原始网格**的归一化包围盒（0..1），与 scale 无关；
      文字局部 Y 就是屏幕竖直（Y=1 顶、Y=0 底）。
    ⚠ width 是归一化高度：ink 74px 取 0.06 ≈ 4-5px 带宽；再窄 720p 会闪。
    ⚠ 关键帧打在**返回的 Value 节点**上；窗口外显式给 -1（Blender 首帧前/
      末帧后是常量外插，不给就会把亮带钉在整段上）。

    用法：
        band = style.sweep_band(mat, color=style.PURPLE, sweep_strength=1.2)
        for i in range(n + 1):
            band.outputs[0].default_value = -0.12 + 1.24 * i / n
            band.outputs[0].keyframe_insert("default_value", frame=f0 + i)
    """
    nt = mat.node_tree
    bsdf = _bsdf(mat)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")

    coord = nt.nodes.new("ShaderNodeTexCoord")
    coord.location = (-1300, 0)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-1120, 0)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])

    band = nt.nodes.new("ShaderNodeValue")
    band.name = "sweep_band"
    band.label = "sweep_band"
    band.location = (-1300, -260)
    band.outputs[0].default_value = -1.0

    sub = nt.nodes.new("ShaderNodeMath")
    sub.operation = "SUBTRACT"
    sub.location = (-940, -120)
    nt.links.new(sep.outputs["Y"], sub.inputs[0])
    nt.links.new(band.outputs[0], sub.inputs[1])

    ab = nt.nodes.new("ShaderNodeMath")
    ab.operation = "ABSOLUTE"
    ab.location = (-780, -120)
    nt.links.new(sub.outputs[0], ab.inputs[0])

    lt = nt.nodes.new("ShaderNodeMath")
    lt.operation = "LESS_THAN"
    lt.location = (-620, -120)
    lt.inputs[1].default_value = width
    nt.links.new(ab.outputs[0], lt.inputs[0])

    emis = nt.nodes.new("ShaderNodeEmission")
    emis.location = (-620, 220)
    emis.inputs["Color"].default_value = color if color else PURPLE
    emis.inputs["Strength"].default_value = float(sweep_strength)

    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.location = (-320, 60)
    nt.links.new(lt.outputs[0], mix.inputs[0])
    nt.links.new(bsdf.outputs["BSDF"], mix.inputs[1])
    nt.links.new(emis.outputs["Emission"], mix.inputs[2])

    # 把输出从 BSDF 改接到 MixShader
    for l in list(nt.links):
        if l.to_socket == out.inputs["Surface"]:
            nt.links.remove(l)
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return band
