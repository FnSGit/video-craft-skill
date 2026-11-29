"""TimedScene —— 帧级驱动的 bpy 场景基类。

manim 后端用 `self.wait(秒)` + `TimedScene` 帧预算；blender 侧同理：
Blender 原生是「帧号 + 关键帧」，本身就能精确到帧，但**缺三样**：

1. **帧号起点**：scene.frame_start 默认 1，多场景渲染时要靠 `frame_offset`
   把「场景内帧号」换算成「全片绝对帧号」，否则 timeline.json 查错位。
2. **字幕**：core/tts_build.py 的时间轴要变成画面底部的字幕（每个场景都得写一遍）。
3. **帧预算核对**：场景实际渲了多少帧 vs 分镜表声明多少帧，差多了要报。

本类一次解决这三件，场景脚本只写「物体 + 动作」。

用法：
    class OB01(TimedScene):
        span = ["S01", "S02"]          # 本场景覆盖的 timeline 事件（帧预算核对用）
        def construct(self):
            tl = self.timeline()
            box = self.cube("demo")
            self.move(box, to=(1.5, 0, 0), until=tl.frame_of("S03"))

⚠ 所有 until / frame 都是**全片绝对帧号**（1 起），与 timeline.json 同源。
  本类内部会减掉 frame_offset 得到场景内帧号去写 bpy 关键帧。
"""
from __future__ import annotations

import json
import math
import os
import sys

import bpy

# ⚠ Blender 5.x **不读 PYTHONPATH**：启动时把 sys.path 清成只含自己的
# scripts/modules + site-packages（实测 5.3.0，见 backends/blender/README.md 零节）。
# 所以场景脚本 `from common.xxx import …` 必须在 import 之前把项目根塞进 sys.path。
# 这里用 __file__ 反推（common/ 的上一级 = 项目根），不依赖 cwd——render.sh
# 会 cd 到项目根，但 still.sh / test_render.sh 也可能从别处调。
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from . import style
from .timeline import Timeline, TimelineError

TIMELINE_PATH = "script/timeline.json"
OFFSETS_PATH = ".frame_offsets.json"


class TimedScene:
    """混入类：被场景类继承（`class OB01(TimedScene)`）。

    不需要继承 bpy.types.Scene——blender 的脚本模式是「模块级执行」，
    渲染入口是 `render()`，我们自己在 render() 里拿到 bpy.context.scene。
    """

    # 子类覆盖
    span: list[str] = []        # 本场景覆盖的 timeline 事件 id，如 ["S01","S02"]
    show_subtitle: bool = True
    frame_offset: int = 0       # 全片起始帧偏移；0 = 单场景独立渲染
    frame_span: tuple[int, int] | None = None   # (start, end) 声明区间，核对用

    # ---- 环境注入（render.sh 设置）----
    VC_ROOT = os.environ.get("VC_ROOT", "")
    VC_ENGINE = os.environ.get("VC_ENGINE", "eevee").lower()
    VC_QUALITY = os.environ.get("VC_QUALITY", "final")     # final | preview
    VC_STILL = os.environ.get("VC_STILL", "")              # 帧号 → 只渲单帧
    VC_RESOLUTION = os.environ.get("VC_RESOLUTION", "")    # "1280x720" / "640x360"

    def __init__(self):
        self.scene = bpy.context.scene
        self._tl: Timeline | None = None
        self._sub_mob = None
        self._sub_text = ""
        self._tails: dict = {}          # ob.name -> 下一个动作起始帧（per-object 游标）
        self._global_tail: int | None = None
        self._apply_frame_offset()
        self._setup_render()

    # ---------- 环境 ----------
    def _apply_frame_offset(self):
        """从 .frame_offsets.json 读本场景的全片起始帧。

        文件由 render.sh 从分镜表生成，格式 {"OB01": {"start": 1, "end": 90}, ...}。
        找不到就保持 0（单场景独立渲染，字幕仍按场景内帧号对齐）。
        """
        path = os.path.join(self.VC_ROOT, OFFSETS_PATH) if self.VC_ROOT else OFFSETS_PATH
        if not os.path.exists(path):
            return
        try:
            offs = json.load(open(path, encoding="utf-8"))
        except (ValueError, OSError):
            return
        me = offs.get(type(self).__name__)
        if me:
            self.frame_offset = int(me.get("start", 1)) - 1
            self.frame_span = (int(me["start"]), int(me["end"]))

    def _setup_render(self):
        """按 VC_ENGINE / VC_QUALITY / VC_RESOLUTION 设渲染参数。

        引擎是双轨的：EEVEE 默认（秒级/帧，预览与 QC），Cycles 仅终片。
        画幅默认 1280×720@30fps（对齐 remotion/manim），VC_RESOLUTION 可覆盖。
        """
        r = self.scene.render
        r.resolution_percentage = 100
        if self.VC_RESOLUTION:
            w, h = self.VC_RESOLUTION.lower().split("x")
            r.resolution_x, r.resolution_y = int(w), int(h)
        else:
            r.resolution_x, r.resolution_y = style.W, style.H
        r.fps = style.FPS
        r.fps_base = 1.0
        r.image_settings.file_format = "JPEG" if not self.VC_STILL else "PNG"
        r.image_settings.quality = 92
        r.film_transparent = False

        if self.VC_ENGINE == "cycles":
            r.engine = style.ENGINE_CYCLES
            self.scene.cycles.device = "CPU"
            self.scene.cycles.samples = (style.CYCLES_PREVIEW_SAMPLES
                                         if self.VC_QUALITY == "preview"
                                         else style.CYCLES_SAMPLES)
            self.scene.cycles.use_denoising = True
        else:
            r.engine = style.ENGINE_EEVEE
            # ⚠ 3D 舞台（stage + 三点光 + 景深）下 EEVEE 的时间几乎全花在
            #   **阴影求交**，与 TAA 采样数近乎解耦：实测同一帧
            #   s64 = 4.30s / s16 = **1.29s**（3.3 倍），而 16 vs 64 的画质差
            #   平均只有 0.29 灰阶、>20 的像素占 0.00% —— 视觉不可辨。
            #   所以 final 降到 16 档的 32（2.03s/帧），preview 用 8。
            n = (style.EEVEE_PREVIEW_SAMPLES if self.VC_QUALITY == "preview"
                 else style.EEVEE_RENDER_SAMPLES)
            self.scene.eevee.taa_render_samples = n
        # 世界黑底（EEVEE 下纯黑；Cycles 下给一点环境光，否则金属全黑）
        self.scene.world = style.black_world(0.0 if self.VC_ENGINE != "cycles" else 0.35)
        # Blender 5.x 默认 AgX 会降饱和（紫 emission 的 B−R 从 16 掉到 2，
        # 肉眼不可辨），改成 Standard 与 remotion/manim 的 sRGB 直出对齐。
        style.standard_view_transform()

    # ---------- 时间轴 ----------
    def timeline(self) -> Timeline:
        """本项目的 Timeline（读 script/timeline.json）。"""
        if self._tl is None:
            path = os.path.join(self.VC_ROOT, TIMELINE_PATH) if self.VC_ROOT else TIMELINE_PATH
            self._tl = Timeline(path)
        return self._tl

    def to_scene_frame(self, absolute: int) -> int:
        """全片绝对帧号 → 场景内帧号（bpy 关键帧用）。

        ⚠ **不做下限 clamp**。旧版是 `max(1, absolute - frame_offset)`，
        导致 `frame_offset≠0` 的场景没法把入场起点放在渲染首帧之前：
        `to_scene_frame(471-24)=1`，于是入场起点正好压在可见首帧上，
        首帧 scale=0、画面占比 0.003、主体 bbox 为空（OB02 实测踩到）。
        现在返回负帧号，bpy 对**负帧关键帧**求值是正常的
        （实测 f-20 到 f4 的入场在 f1 求值得 0.78，无异常）。
        需要「至少第 1 帧」的调用方自己 max(1, ...)。
        """
        return absolute - self.frame_offset

    def to_absolute(self, scene_frame: int) -> int:
        return scene_frame + self.frame_offset

    # ---------- 渲染入口 ----------
    def render(self):
        """渲染入口：setup → construct → 字幕 → 帧预算核对 → 输出。

        ⚠ 字幕必须在 construct 之后建：它按 timeline 的帧区间打可见性关键帧，
          与场景物体共用同一条时间轴。忘了这步 = 全片无字幕（实测踩过）。
        """
        self.setup()
        self.construct()
        if self.show_subtitle:
            self._setup_subtitle()
        self.check_frame_budget()
        self._render_frames()
        self.report()

    def setup(self):
        """子类可覆盖：建场景级共用物（相机/灯/环境）。

        ⚠ 第一步必须是清空默认场景：`blender --background` 启动时场景里已有
          默认的 Cube + Light + Camera（bpy.ops.mesh.primitive_cube_add 只是
          又加一个）。不删的话默认 Cube 会占在画面中央，把文本/图元挡在后面
          ——实测症状是「文字建了、scale 关键帧也对了，但渲染出来只有一块灰」
          （见 README §默认 Cube 坑）。
        """
        self.clear_scene()
        self.make_camera()
        self.make_area_light()

    def clear_scene(self):
        """删掉场景所有物体（保留场景本身与渲染设置）。

        用 bpy.data.objects.remove(do_unlink=True) 一次性从所有集合摘除，
        避免逐个 unlink 时对象已在别处被引用的竞态。
        """
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)

    def construct(self):
        """子类必须实现：写物体与关键帧。"""
        raise NotImplementedError

    # ---------- 图元速查 ----------
    def make_camera(self, loc=style.CAM_LOC, rot=style.CAM_ROT, focal=style.CAM_FOCAL):
        data = bpy.data.cameras.new("camera")
        cam = bpy.data.objects.new("Camera", data)
        self.scene.collection.objects.link(cam)
        cam.location = loc
        cam.rotation_euler = rot
        data.lens = focal
        self.scene.camera = cam
        return cam

    def make_area_light(self, loc=(3.0, -2.0, 5.0), energy=800, size=5.0):
        data = bpy.data.lights.new("light", type="AREA")
        data.energy = energy
        data.size = size
        obj = bpy.data.objects.new("Light", data)
        self.scene.collection.objects.link(obj)
        obj.location = loc
        return obj

    def cube(self, name="cube", loc=(0, 0, 0), size=1.0, color=style.WHITE,
             emission=None, emission_strength=0.0, metallic=0.0, roughness=0.5):
        bpy.ops.mesh.primitive_cube_add(size=size, location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic,
                             emission, emission_strength)
        )
        return ob

    def text(self, body, name="text", loc=(0, 0, 0), size=style.FONT_LABEL,
             color=style.WHITE, emission=None, emission_strength=0.0,
             align_x="CENTER", align_y="CENTER"):
        bpy.ops.object.text_add(location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.body = body
        ob.data.align_x = align_x
        ob.data.align_y = align_y
        ob.data.size = size
        ob.data.materials.append(
            style.principled(name + "_mat", color, 0.5, 0.0, emission, emission_strength)
        )
        return ob

    # ---------- 屏幕像素排版（推荐用这些，不要用 text(loc=世界坐标)）----------
    # ⚠ 文字默认躺在 XY 平面（法线 +Z），默认机位视线 ≈ +Y，夹角 86.3°，
    #   掠射把字形压扁 14.4 倍（size=0.53 的「国」平躺 8px / 立起 115px，实测）。
    #   所以凡是要给观众看的文字都必须立起：rotation_euler=(π/2, 0, 0)。
    #   下面这些方法把「立起 + 按屏幕像素定位 + 按墨迹像素定字号」一次做完。

    def _billboard_depth(self, cam, row=360, min_z=0.25):
        """广告牌（文字）离相机的距离 —— **按目标屏幕行**算，保证不穿地板。

        数学：广告牌在相机空间是 `(0, depth·k, −depth)`，k = (H/2 − row)/f_px，
        世界纵向 = cam_z + depth·(fwd_z + up_z·k)。
        要求它 ≥ min_z（在地面之上），解出 depth 的上限：

            depth ≤ (cam_z − min_z) / −(fwd_z + up_z·k)

        行号越靠下（row 越大）→ k 为负 → 分母变小 → 上限变小。
        这正是「字幕会穿地」的根因：3/4 机位下方视线先撞地板，
        字幕若按焦平面深度摆放，就落到地面以下被地板遮住。

        同时不超过焦平面（否则被散景糊掉）。无景深时退回 1.0，与 V1 一致。
        """
        if not cam.data.dof.use_dof:
            return 1.0
        from mathutils import Vector as _V
        from . import projection
        m = cam.matrix_world.to_3x3()
        fwd_z = (m @ _V((0.0, 0.0, -1.0))).z
        up_z = (m @ _V((0.0, 1.0, 0.0))).z
        f_px = self.proj().f_px
        k = (projection.H / 2.0 - row) / f_px
        denom = -(fwd_z + up_z * k)
        limit = 1e9 if denom <= 1e-6 else max(1.0, (cam.location.z - min_z) / denom)
        return min(cam.data.dof.focus_distance, limit)


    def proj(self):
        """**按当前场景真实相机**构造投影换算器（common/projection.py）。

        ⚠ 旧版返回硬编码默认机位（cam_loc=(0,-7.2,0.9)）。任何改了机位的
        场景（dolly 推近、固定 6.6 特写）用它算出来的位置全是错的——
        实测：按 7.2 算出的字幕世界坐标，在真实 6.6 机位下落到 **row 700**
        （期望 663，带 637-690），直接越界出画（构建 agent 报，第三次了）。
        现在读 scene.camera 的实际 location/rotation/lens/sensor，
        机位一改自动跟着对。
        """
        from . import projection
        cam = self.scene.camera
        if cam is None:
            return projection.projection()
        # ⚠ 画幅一律用**设计分辨率 1280×720**，不读 scene.render.resolution_x/y。
        #   理由：px 坐标（py=663 这类）是分镜表在 1280×720 上签的契约。
        #   读 scene 的分辨率会让 `test_render.sh` 的 VC_RESOLUTION=640x360
        #   把 px_per_unit 减半（实测 245.46 → 122.73），同一场景在全分辨率与
        #   预览下版面完全不同（OB01 末帧主体 116–603 vs 预览 126–222）。
        #   用设计分辨率算出的世界坐标，在 640×360 预览里自然落到相同的**相对**
        #   位置（663/720 = 331.5/360），在全片渲染里落到 663。
        #   由此得出纪律：**预览只能数帧，不能量版面**。
        return projection.Projection(
            cam_loc=tuple(cam.location),
            cam_rot_x=cam.rotation_euler.x,
            focal_mm=cam.data.lens,
            sensor_width_mm=cam.data.sensor_width,
            # ⚠ 必须传偏航：3/4 机位的 Y 欧拉角不为 0，漏传会让所有像素换算
            #   差一个偏航角（实测 OB01 字幕算出来 row 678、实际渲染 row 1396）。
            rot_y=cam.rotation_euler.z,
        )

    def caption(self, body, name="caption", px=640, py=360, ink=None,
                color=style.WHITE, emission=None, emission_strength=0.0,
                depth_y=0.0, align_x="CENTER", align_y="CENTER",
                band=None, check=True):
        """立起并正对相机的文字，**位置与字号都按屏幕像素给**。

        px / py : 屏幕像素位置（左上原点）。`py` 是**墨迹中心行**。
        ink     : 想要的墨迹高（px）；省略则用 style.INK_LABEL
        band    : 允许的屏幕行范围 (top, bottom)。默认按内容/字幕自动选。
                  `check=True` 时越界**抛异常**——故意做成硬失败，否则标题
                  被画面裁掉却没人发现（实测踩过：py=110 + 96px 墨迹，
                  上边到第 62 行，越过内容上界 90 共 28px）。
        """
        import math
        from . import projection
        p = self.proj()
        ink = style.INK_LABEL if ink is None else ink
        if band is None:
            band = ((projection.SUBTITLE_TOP_PX, projection.SUBTITLE_BOTTOM_PX)
                    if py >= projection.SUBTITLE_TOP_PX
                    else (projection.CONTENT_TOP_PX, projection.CONTENT_BOTTOM_PX))
        if check and band:
            top, bottom = py - ink / 2.0, py + ink / 2.0
            if top < band[0] or bottom > band[1]:
                raise ValueError(
                    f"caption({body!r}) 墨迹 {top:.0f}-{bottom:.0f} 行越界 "
                    f"{band[0]}-{band[1]}（py={py}, ink={ink}）"
                    f"—— py 应在 {band[0] + ink / 2:.0f}..{band[1] - ink / 2:.0f} 之间")
        # 字号由「相机眼前 depth_local 处的 ppu」决定（见下方广告牌换算）
        # ⚠ em 框中心 ≠ 墨迹中心：align_y="CENTER" 对齐的是 **em 框**，
        #   而 CJK 字形的墨迹在 em 框里偏上，导致墨迹中心比 em 中心高。
        #   实测（默认机位）：请求 py=145/ink=96，不补偿时墨迹落 83–187，
        #   中心 135 行 —— 比目标高 10px。所以要把对象**往下**挪：
        #   多字 CJK 的偏移动量稳定在 ≈ +22×size px（row 增大 = 向下）。
        #   「Hg」等有下伸部的拉丁字母反号（+15.7/size），混排以 CJK 为准。
        # em 偏移：V1 的 `22 × size_world` 在默认机位等价于 **0.0953 × ink 像素**。
        # 写成墨迹高度比例后，与机位/深度无关（挂相机后 ppu 变了也不漂）。
        row_offset = 0.0953 * ink
        # ⚠ V2：文字是**挂在相机上的广告牌**，像素位置与字号语义完全不变。
        #   理由：斜机位（俯 20°+ 偏航 24°）下，世界空间的文字要么被压成梯形，
        #   要么和结构体混在同一深度层、失去前后关系。挂相机后：
        #     · px/py 仍精确到屏幕像素（沿用全部分镜契约）
        #     · 文字永远正对观众、永不被斜视压扁
        #     · 结构体可以真正倾斜摆放（3D 结构与平面可读文字互不干扰）
        #   ⚠ 深度取**景深焦平面**：写死「眼前 1 单位」在 f/1.8 的 3D 镜头里
        #     会被散景糊到不可读（实测字幕离焦 4.6 单位、散景半径 >8px）。
        cam = self.scene.camera
        depth_local = self._billboard_depth(cam, row=py + row_offset)
        # ⚠ 广告牌离场景面光很远（相机跟前 1~7 单位），**必须自发光**才能读。
        #   实测：白字不发光时在被质心照不到的近景里直接黑掉（minimal-cube 的
        #   标题「一个立方体」整个消失，只因它没显式给 emission）。
        #   调用方显式给了 emission 就不动；没给就按自身颜色微亮自发光。
        if emission is None:
            emission = color
            emission_strength = max(emission_strength, 0.35)
        ppu = p.f_px / depth_local
        lx = (px - p.w / 2.0) * depth_local / p.f_px
        ly = (p.h / 2.0 - (py + row_offset)) * depth_local / p.f_px
        ob = self.text(body, name=name, loc=(0.0, 0.0, 0.0),
                       size=ink / (projection.INK_RATIO_CJK * ppu),
                       color=color, emission=emission,
                       emission_strength=emission_strength,
                       align_x=align_x, align_y=align_y)
        ob.location = (lx, ly, -depth_local)
        ob.rotation_euler = (0.0, 0.0, 0.0)
        ob.parent = cam
        ob.matrix_parent_inverse.identity()
        ob["vc_ink_px"] = ink
        return ob

    def plate(self, name="plate", px=640, py=360, w_px=400, h_px=200,
              thickness=0.02, color=style.WHITE, emission=None,
              emission_strength=0.0, depth_y=0.0):
        """正对相机的薄板，**宽高按屏幕像素给**（卡片/面板/框）。

        用 cube 做（不用 plane）——薄板有厚度，侧面能吃到一点光，
        EEVEE 下不至于变成纯黑边。
        """
        p = self.proj()
        ppu = p.px_per_unit(depth_y)
        x, y, z = p.to_world(px, py, depth_y)
        ob = self.cube(name, loc=(x, y, z), size=1.0, color=color,
                       emission=emission, emission_strength=emission_strength)
        ob.scale = (w_px / ppu, thickness, h_px / ppu)
        # ⚠ 基准比例必须**建完立刻**快照。lazy 快照会抓到之后被
        #   `key_at(ob, f, scale=(0,0,0))` 改过的值，于是 base=(0,0,0)、
        #   后续所有入场/呼吸都退化成 0（实测踩到）。
        ob["vc_base_scale"] = tuple(ob.scale)
        return ob

    def stage(self, size=14.0, y0=0.0, color=(0.09, 0.09, 0.11, 1.0),
              roughness=0.62, name="ground"):
        """铺一块地面：所有 solid() 都立在上面，负责接地阴影。"""
        ob = self.cube(name, loc=(0.0, y0, 0.0), size=1.0, color=color,
                       roughness=roughness)
        ob.scale = (size, size, 0.06)
        ob.location = (0.0, y0, -0.03)
        ob["vc_base_scale"] = tuple(ob.scale)
        ob["vc_is_ground"] = True
        return ob

    def solid(self, name, px=640, py=360, w_px=400, h_px=200,
              thickness=0.5, color=style.WHITE, emission=None,
              emission_strength=0.0, metallic=0.0, roughness=0.45,
              on_ground=True, lift=0.0, bevel=0.02, fallback_depth_y=None):
        """立在地面上的实心块：屏上占地 w×h 像素，厚度是**世界单位**。

        px/py 决定它在画面里的落点（沿用现有分镜的像素坐标），
        thickness 决定纵深（0.5 = 真实可读的厚度，不是 plate 的 0.02 亚像素）。

        ⚠ `py` 在地面上换算成「离相机多远」，不是「屏上多高」——同一屏幕行
          在地面上对应唯一的世界 y。px 同理换算成世界 x。这就是把 2D 版面
          重新解释成 3D 桌面布局的映射。
        """
        p = self.proj()
        # ⚠ 必须用 ground_point（与 z=0 地面求交），不能用 to_world(..., 0.0)
        #   —— 后者与「世界 y=0 竖直平面」求交，斜机位下会把物体甩到很远处。
        gx, gy, _ = p.ground_point(px, py, 0.0)
        # 屏上 w_px 在**该深度**对应多少世界单位（该点离相机的实际距离）
        depth = math.hypot(gx - p.cam[0], gy - p.cam[1], 0.0 - p.cam[2])
        ppu = p.f_px / depth
        sx, sy = w_px / ppu, h_px / ppu
        z0 = lift + thickness / 2.0
        if not on_ground:
            z0 = lift
        ob = self.cube(name, loc=(gx, gy, z0), size=1.0, color=color,
                       emission=emission, emission_strength=emission_strength,
                       metallic=metallic, roughness=roughness)
        # 厚度沿 z（世界竖直），平面展开沿 x/y
        ob.scale = (sx, sy, thickness)
        if bevel > 0:
            bpy.ops.object.modifier_add(type="BEVEL")
            ob.modifiers[-1].width = min(bevel, min(sx, sy, thickness) * 0.2)
            ob.modifiers[-1].segments = 2
            bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = tuple(ob.scale)
        ob["vc_solid"] = True
        return ob

    def rig(self, name="rig", px=640, py=352, yaw_deg=0.0, plane_z=0.0):
        """建一个**可整体搬动的装配体**：返回的 Empty 是父节点。

        为什么需要它（这是 V2 的核心结构性改动）：
        `plate(px, py)` 是**逐物体独立**按屏幕像素定位。一旦机位倾斜，
        同一组应该「围成一圈」的物体各自按自己的像素点求深度 → 深度不同
        → 在画面里四散（实测 OB02 的 54 根引脚围成一圈悬空、彼此脱开）。

        正确做法：物体先在**局部世界坐标**里组装好（相对基板边缘摆放），
        再整体挂到一个 Empty 上、把 Empty 搬到地面上的一点。
        这样屏幕像素只决定「这个整体出现在画面哪里」，组件之间的相对关系
        由真实几何决定 —— 斜机位下也不会散。
        """
        empty = bpy.data.objects.new(name, None)
        empty.empty_display_type = "PLAIN_AXES"
        empty.empty_display_size = 0.2
        self.scene.collection.objects.link(empty)
        gx, gy, gz = self.proj().ground_point(px, py, plane_z)
        empty.location = (gx, gy, gz)
        empty.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        return empty

    def rig_at(self, name, px, py, yaw_deg=0.0, plane_z=0.0):
        """按屏幕像素落 rig，并返回 `(rig, ppu)` —— ppu 是该落点深度的像素/单位。

        用法（**V2 唯一推荐的布局方式**）：

            rig, ppu = self.rig_at("page", 430, 460)
            page = self.box("page", (0, 0, 0.03), (420/ppu, 300/ppu, 0.06), PAPER)
            self.attach(rig, page)

        含义：`px/py` 决定这个整体**出现在画面哪里**，尺寸按「屏幕上多少像素」
        给（除以该深度的 ppu），组件之间用局部世界坐标相对摆放。
        这样斜机位下屏幕尺寸与落点都精确，而组件不会各自被甩到不同深度。
        """
        rig = self.rig(name, px=px, py=py, yaw_deg=yaw_deg, plane_z=plane_z)
        p = self.proj()
        depth = math.dist(rig.location, p.cam)
        return rig, p.f_px / depth

    def attach(self, empty, *obs):
        """把物体挂到 rig 上（保持当前局部坐标），之后移动 rig 它们一起走。"""
        for ob in obs:
            if ob.parent is None:
                ob.parent = empty
                ob.matrix_parent_inverse.identity()
        return empty

    def camera_34(self, pitch_deg=26.0, yaw_deg=10.0, dist=8.4, target=(0.0, 0.0, 0.45),
                  focal=44.0, dof_fstop=2.4):
        """3/4 机位：俯 pitch + 偏 yaw，自动对准 target，开景深。

        与 V1 的 default 机位（俯 3.66°、无 yaw）相对：这是「看得见体积」的
        最低要求（侧面投影率 sin(pitch)，26° = 45%）。
        """
        import math
        from mathutils import Vector
        cam = self.scene.camera
        th, yw = math.radians(pitch_deg), math.radians(yaw_deg)
        cam.location = (-dist * math.sin(yw) * math.cos(th),
                        -dist * math.cos(yw) * math.cos(th),
                        target[2] + dist * math.sin(th))
        cam.rotation_euler = (Vector(target) - Vector(cam.location)).to_track_quat("-Z", "Y").to_euler()
        self._cam34 = (pitch_deg, yaw_deg, dist, tuple(target))
        cam.data.lens = focal
        if dof_fstop:
            cam.data.dof.use_dof = True
            cam.data.dof.focus_distance = (Vector(target) - Vector(cam.location)).length
            cam.data.dof.aperture_fstop = dof_fstop
        return cam

    def cam_push(self, f_a, f_b, start_scale=1.0, end_scale=1.16, ease=True):
        """推近/拉远（沿视线方向移动相机），**同时**给景深焦平面打关键帧。

        为什么不用改焦距：改 lens 会改 f_px，所有按屏幕像素排版的文字
        跟着变大小；沿视线移动则 f_px 不变，只有景深需要跟着改。
        ⚠ 引擎是长方体：相机移动后 `focus_distance` 也得按同一倍率变，
          否则主体出焦（实测推近 1.16× 后主体模糊半径 6px）。
        """
        from mathutils import Vector
        cam = self.scene.camera
        base_loc = tuple(cam.location)
        base_focus = (cam.data.dof.focus_distance if cam.data.dof.use_dof
                      else (Vector(base_loc) - Vector((0.0, 0.0, 0.3))).length)
        # 相机 → 主体方向
        target = Vector((0.0, 0.0, 0.30))
        d = Vector(base_loc) - target
        for f, k in ((f_a, start_scale), (f_b, end_scale)):
            loc = target + d * (1.0 / k)
            cam.location = tuple(loc)
            cam.keyframe_insert("location", frame=self.to_scene_frame(f))
            if cam.data.dof.use_dof:
                cam.data.dof.focus_distance = base_focus / k
                cam.data.dof.keyframe_insert("focus_distance",
                                            frame=self.to_scene_frame(f))
        # ⚠ 不要在这里遍历 fcurves 改插值：Blender 5.x 的 Action 已改成
        #   分层结构（slotted actions），`action.fcurves` 直接 AttributeError
        #   （实测 Blender 5.3：'Action' object has no attribute 'fcurves'）。
        #   keyframe_insert 默认就是 BEZIER，不需要额外设置。

    def rgb_lights(self, key=1400, fill=260, rim=520):
        """三点光：主光 / 补光 / 轮廓光。单个面内要出现明暗梯度，靠的是侧光。"""
        import math
        from mathutils import Vector
        self.make_area_light(loc=(4.5, -4.2, 5.6), energy=key, size=4.0)
        for nm, loc, target, energy, size in (
                ("fill", (-5.0, -2.4, 2.4), (0.0, 0.0, 0.4), fill, 4.0),
                ("rim", (-2.2, 4.8, 3.4), (0.0, 0.0, 0.6), rim, 3.0)):
            d = bpy.data.lights.new(nm, type="AREA")
            d.energy, d.size = energy, size
            o = bpy.data.objects.new(nm, d)
            self.scene.collection.objects.link(o)
            o.location = loc
            o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        # 主光的朝向也对准主体，保证面内有渐变
        main = next(o for o in bpy.data.objects if o.type == "LIGHT")
        main.rotation_euler = (Vector((0.0, 0.0, 0.4)) - Vector(main.location)).to_track_quat("-Z", "Y").to_euler()

    def ball(self, name="ball", px=640, py=360, r_px=20.0,
             color=style.WHITE, emission=None, emission_strength=0.0,
             depth_y=0.0):
        """正对相机方向看去直径为 r_px 的球（灯泡/节点标记）。"""
        p = self.proj()
        ppu = p.px_per_unit(depth_y)
        x, y, z = p.to_world(px, py, depth_y)
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=r_px / ppu, location=(x, y, z))
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, 0.4, 0.0,
                             emission, emission_strength))
        return ob

    def enter(self, ob, f_start, frames=20, final=1.0):
        """从**指定绝对帧**起缩放入场（0→final，final 是标量倍率）。

        与 show() 的区别：show() 的 until 是「最晚出现帧」且游标推进语义不同；
        enter() 直接指定起点帧，适合错峰入场。

        两者都**保留对象的非等比比例**（薄板不会被撑成正方体）。
        """
        s = self.to_scene_frame(f_start)
        self._base_scale(ob)
        self._set_scaled(ob, 0.0, s, smooth=False)
        self._set_scaled(ob, final, s + frames)
        self._set_tail(ob, s + frames)
        return ob

    def emis(self, ob, keys):
        """给材质的自发光强度打关键帧：keys = [(绝对帧, 强度), ...]。

        动作原语只覆盖 loc/rot/scale；发光强度是材质输入，必须在材质上打帧。
        """
        mat = ob.data.materials[0]
        for f_abs, strength in keys:
            style.set_emission(mat, strength)
            mat.node_tree.keyframe_insert(
                data_path='nodes["%s"].inputs["Emission Strength"].default_value'
                          % style._bsdf(mat).name,
                frame=self.to_scene_frame(f_abs))
        return ob

    # ---------- 动作原语（全部吃绝对帧号）-----
    def _smooth(self, ob, path, frame, easing="EASE_OUT"):
        """把 ob 在 frame 帧上的关键帧插值改成 Bezier + 缓动。"""
        act = ob.animation_data.action
        for lay in act.layers:
            for st in lay.strips:
                for cb in st.channelbags:
                    for fc in cb.fcurves:
                        if fc.data_path != path:
                            continue
                        for kp in fc.keyframe_points:
                            if round(kp.co[0]) == round(frame):
                                kp.interpolation = "BEZIER"
                                kp.easing = easing

    # ⚠ show/breathe/enter 都必须**保留对象原本的各轴比例**。
    #   V1 硬写 (1,1,1) / (v,v,v)，会把 plate() 摆好的非等比薄板
    #   （如 110px 宽 × 8px 厚 × 60px 高的卡片）撑成满屏正方体
    #   —— 实测核心板 110px → 245px（三个构建 agent 各自撞上）。
    #   做法：入场/呼吸只乘一个**标量**，各轴按原始相对比例缩放。

    @staticmethod
    def _base_scale(ob):
        """对象的原始各轴比例。

        plate()/ball() 等按像素建对象时已写入 `vc_base_scale`；
        其余（cube/text）走 lazy 快照。**不要在 key_at 改过 scale 之后
        才第一次调用**——那时抓到的基准已经是 0 或别的值。
        """
        b = ob.get("vc_base_scale")
        if b is None:
            b = tuple(ob.scale)
            ob["vc_base_scale"] = b
        return tuple(b)

    def _set_scaled(self, ob, k, frame, smooth=True):
        """按标量 k 乘原始比例设 scale 并打帧（保留非等比）。"""
        b = self._base_scale(ob)
        ob.scale = (b[0] * k, b[1] * k, b[2] * k)
        ob.keyframe_insert(data_path="scale", frame=frame)
        if smooth:
            self._smooth(ob, "scale", frame)

    def show(self, *obs, until: int, frames: int = 24):
        """入场：obs 从当前游标帧缩放 0→1，占用 frames 帧。

        `until` 是「这个物体最晚必须出现的帧」（入场不得晚于它），
        入场实际占用 frames 帧，tail 只推进到**入场结束帧**——
        这样后面的 breathe()/turn() 才有空间做持续动作。

        ⚠ 入场即静止是缺陷（core/lessons.md 第四片教训：「入场即停」
        4/6 镜头静止帧 42–72%）。要持续动作用 breathe()/turn()。
        """
        end = self.to_scene_frame(until)
        for ob in obs:
            start = self._tail_frame(ob)
            n = min(frames, max(1, end - start))
            self._base_scale(ob)                 # 先快照原始比例
            self._set_scaled(ob, 0.0, start, smooth=False)
            self._set_scaled(ob, 1.0, start + n)
            self._set_tail(ob, start + n)

    def hold(self, until: int):
        """停留到 until（画面不变）。仅推进内部游标。

        ⚠ 纯 hold 会让 QC 判「真静」（motion_check 的 fullres-changed-px=0）。
        停留超过 2 秒时改用 breathe() 让物体持续呼吸。
        """
        self._global_tail = self.to_scene_frame(until)

    def breathe(self, ob, until: int, amount: float = 0.03, period: int = 60):
        """持续呼吸：scale 在 [1-amount, 1+amount] 之间按 period 帧周期往复，直到 until。

        这是 blender 端替代 remotion「常动层」的手段——EEVEE 下每帧都在变，
        motion_check 的 fullres-changed-px > 0，不会被判真静。
        """
        end = self.to_scene_frame(until)
        start = self._tail_frame(ob)
        if end <= start:
            self._set_tail(ob, end)
            return
        # 三角波关键帧：起点 1，每 half 帧一个极值（交替 ±amount），终点回到 1
        half = max(2, period // 2)
        span = end - start
        pts = [1.0]
        f = 0
        sign = 1
        while f + half < span:
            f += half
            pts.append(1.0 + sign * amount)
            sign = -sign
        pts.append(1.0)
        step = span / (len(pts) - 1)
        self._base_scale(ob)                     # 先快照原始比例
        ob.keyframe_insert(data_path="scale", frame=start)
        self._set_scaled(ob, 1.0, start, smooth=False)
        for i, v in enumerate(pts[1:], 1):
            f = int(round(start + i * step))
            self._set_scaled(ob, v, f, smooth=False)
        for f in (start, end):
            self._smooth(ob, "scale", f, easing="AUTO")
        self._set_tail(ob, end)

    def turn(self, ob, axis: str, until: int, turns: float = 1.0):
        """持续旋转：ob 绕 axis（'x'/'y'/'z'）转 turns 圈，直到 until。

        用于「机械原理」「芯片拆解」这类必须让人看到物体在转的题材。
        """
        import math
        end = self.to_scene_frame(until)
        start = self._tail_frame(ob)
        if end <= start:
            self._set_tail(ob, end)
            return
        idx = "xyz".index(axis.lower())
        cur = list(ob.rotation_euler)
        ob.rotation_euler = cur
        ob.keyframe_insert(data_path="rotation_euler", frame=start)
        cur[idx] += math.radians(360.0 * turns)
        ob.rotation_euler = cur
        ob.keyframe_insert(data_path="rotation_euler", frame=end)
        self._smooth(ob, "rotation_euler", end)
        self._set_tail(ob, end)

    def move(self, ob, to, until: int, frames: int = 30):
        """ob 从当前位置移动到 to，占用 frames 帧（缓出）。

        ⚠ 起始帧必须显式打关键帧：Blender 的关键帧默认**常量外插**
          （首帧之前返回首值），只打终点会让物体从第 1 帧就出现在终点。
        """
        start = self._tail_frame(ob)
        end = self.to_scene_frame(until)
        n = min(frames, max(1, end - start))
        ob.location = tuple(ob.location)
        ob.keyframe_insert(data_path="location", frame=start)
        ob.location = tuple(to)
        ob.keyframe_insert(data_path="location", frame=start + n)
        self._smooth(ob, "location", start + n)
        self._set_tail(ob, start + n)

    def key_at(self, ob, frame_abs: int, **props):
        """在绝对帧 frame_abs 上给 ob 打关键帧（loc/rot/scale）。

        ⚠ 会推进该对象的 per-object 游标到 `frame_abs`。旧版不推进，
        于是 `key_at(ob, f1, scale=0)` 之后再调 `breathe(ob, until=...)`，
        breathe 会从**旧游标**起铺 scale 关键帧、把这些手写帧覆盖掉
        （实测：想设 f475 不可见，结果首帧就满尺寸出现）。
        """
        f = self.to_scene_frame(frame_abs)
        for path, value in props.items():
            setattr(ob, path, value)
            ob.keyframe_insert(data_path=path, frame=f)
            self._drop_keys_after(ob, path, f)
        self._set_tail(ob, f)

    @staticmethod
    def _drop_keys_after(ob, path, frame):
        """删掉 ob 在 `path` 上帧号 > frame 的关键帧。

        ⚠ 为什么必须删：`breathe(until=200)` 会把 scale 关键帧铺到 200；
        之后 `key_at(ob, 190, scale=(0,0,0))` 想收尾消失，但 200 帧那个
        breathe 关键帧会把值拉回 1.0——**物体消失两帧后又弹回来**
        （实测 f190=0.0、f200=0.8148）。key_at 的语义是「从这一帧起
        按这个值走」，所以它必须作废该帧之后同通道的旧关键帧。
        """
        act = ob.animation_data.action if ob.animation_data else None
        if act is None:
            return
        for lay in act.layers:
            for st in lay.strips:
                for cb in st.channelbags:
                    for fc in cb.fcurves:
                        if fc.data_path != path:
                            continue
                        # ⚠ 必须**按索引降序**删除。`fast=True` 跳过内部重排，
                        #   按正序连续删会让后面的索引失效并抛
                        #   `RuntimeError: 函数曲线中无激活的关键帧`（实测：
                        #   breathe 铺 20 个关键帧后 key_at(150) 必崩，
                        #   且只删掉一半，残留 172/200 帧把物体拉回 1.0）。
                        #   降序删索引不受前面删除的影响，一次到底。
                        idx = [i for i, k in enumerate(fc.keyframe_points)
                               if k.co[0] > frame + 1e-6]
                        for i in reversed(idx):
                            fc.keyframe_points.remove(
                                fc.keyframe_points[i], fast=True)
                        fc.update()

    # ---------- 动作游标（按对象跟踪）----------
    # ⚠ 曾经用「全局单游标」：title 的 breathe 把游标推到 f207 后，
    #   cube 的 show() 从 f207 开始 → 关键帧全部落在场景结束帧之外 → 被裁掉
    #   → 立方体 scale 恒 0、整物体不出现（实测踩过，见 README §游标 bug）。
    # 改成 per-object：每个物体记住自己的「下一个动作起始帧」。
    def _tail(self, ob=None) -> int:
        default = self.to_scene_frame(self.frame_span[0] if self.frame_span else 1)
        if ob is None:
            return getattr(self, "_global_tail", default)
        return self._tails.get(ob.name, default)

    def _set_tail(self, ob, v: int):
        self._tails[ob.name] = v
        cur = self._global_tail
        self._global_tail = v if cur is None else max(cur, v)

    def _tail_frame(self, ob=None) -> int:
        return self._tail(ob)

    # ---------- 字幕 ----------
    def _setup_subtitle(self):
        """按 timeline 的帧区间显示字幕（每块一个常驻对象 + 可见性关键帧）。

        ⚠ 四处实测踩过的缺陷（全部已修，2026-11-28）：

        1. 节点按**名字**取（`nodes["Principled BSDF"]`）——zh_HANS 界面下
           节点叫「原理化 BSDF」，100% KeyError，任何场景都渲不出图。
           改按 type 取（style._bsdf）。

        2. 字幕**平躺**（法线 +Z 与相机视线夹角 86.3°），掠射压扁到 25px。
           改立起 `rotation_euler=(π/2,0,0)` 并按屏幕行 663 对齐。

        3. **区间外字幕被 clamp 到第 1 帧，全片 14 个镜头首帧都会叠字。**
           `to_scene_frame()` 是 `max(1, abs - offset)`：镜头之外的字幕块
           减完是负数、被夹到 1，于是每个镜头首帧都有几十块字幕同时可见。
           实测（20 块字幕、场景覆盖 101-200）：scene f1 同时可见 **6 块**。
           修法：只给与 `frame_span` 相交的块打关键帧，且把 f0/f1 夹进场景边界。

        4. **重复文本互相覆盖。** 旧实现用 `sb.text` 做 dict key，同一文本
           出现在两个时间段时，后一段的 hide 关键帧会盖掉前一段的 show。
           （本片「晶体管」在 1655 与 6762 各出现一次。）
           修法：key 用 `(text, frame)`，dict 的值改成列表。

        5. **有 dolly 的镜头字幕会漂出带外。** 旧实现按 `construct()` 结束时的
           相机位置算一次世界坐标，那次算完相机还会沿关键帧移动——
           OB03 的 dolly 把相机从 y=−7.2 推到 −6.34（前进 0.86 单位，屏高 ×1.19），
           字幕在画面里被同比例放大并**下移**：实测 f1336–1551 落 row 638–719，
           退出带底 690 共 16 行（spot_qc 抽 36 帧报 9 帧）。OB07 早先撞过同一个
           坑，自己写了覆盖实现。
           修法：字幕**挂到相机上**（`parent = scene.camera`，
           `matrix_parent_inverse.identity()`），坐标全在相机局部空间给。
           相机怎么动字幕都固定在同一屏幕行、同一屏幕字号。

        Blender 的 Text 改 body 不会自动重算几何（对齐会漂），所以每块字幕
        建一个常驻对象，用 hide_render 关键帧切换。
        """
        import math
        from . import projection
        self._sub_objs = {}
        tl = self.timeline()
        cam = self.scene.camera
        if cam is None:
            raise RuntimeError("_setup_subtitle() 需要 scene.camera（setup() 里先 make_camera()）")
        f_px = self.proj().f_px
        # 相机局部空间：眼前 SUBTITLE_DEPTH_LOCAL 个单位的平面
        # col = w/2 + f_px*x/depth, row = h/2 - f_px*y/depth
        # ⚠ 字幕必须落在**景深焦平面**上。写死「眼前 1 单位」在 f/1.8 的 3D 镜头里
        #   会被散景糊到不可读（实测字幕离焦 4.6 单位、散景半径 > 8px）。
        #   用 focus_distance 当字幕平面，字幕与主体同样清晰。
        depth = self._billboard_depth(cam, row=projection.SUBTITLE_BASELINE_PX)
        # ⚠ em 框中心 = 屏幕行 663 就是**对的那一行**，不要再 +4 补偿。
        #   实测（挂相机、size 由 INK_SUBTITLE 反算）：
        #     em_row 663 → CJK 637-681、含拉丁 644-688（全在 637-690 带内）
        #     em_row 667 → CJK 641-685、拉丁 648-692（**出带底 2 行**）
        #   旧版世界坐标实现另有 +22*size 的行补偿，那是给 caption() 的 em 偏移
        #   用的；字幕这条路径用的是「按 em 中心对齐 + 空文本墨迹高度」，
        #   两者不能混用。
        em_row = projection.SUBTITLE_BASELINE_PX
        sub_size = style.INK_SUBTITLE / (projection.INK_RATIO_CJK * f_px / depth)
        # ⚠ y 必须按 depth 缩放：row = H/2 − f_px·y/depth ⇒ y = depth·(H/2−row)/f_px。
        #   漏乘 depth 时字幕落 row≈404（实测）而不是 663。
        sub_x, sub_y = 0.0, depth * (projection.H / 2.0 - em_row) / f_px

        # 本场景覆盖的全片帧区间（多场景拼接时由 .frame_offsets.json 给出）
        a, b = self.frame_span or (1, tl.total_frames)

        # 只处理与场景相交的字幕块，并按 (text, frame) 唯一化
        blocks = []
        for sb in tl.all("sub"):
            end = max(sb.end, sb.frame)
            if end < a or sb.frame > b:
                continue                      # 完全在镜头外——跳过（缺陷 3）
            blocks.append(sb)
        if not blocks:
            return

        made = {}
        for sb in blocks:
            key = (sb.text, sb.frame)
            if key in made:
                continue
            # 相机局部空间里 XY 平面已正对视线，**不需要** rotation；
            # 白层必须自发光——字幕离相机只有 1 单位（世界 y≈−6），
            # 场景面光在 (3,−2,5) 照不到，不发光就是全黑不可见（OB07 实测）。
            # ⚠ text() 在 text_add 时就把 loc 写进 object，随后 parent 会把
            #   「当前位置」当世界坐标算 parent_inverse —— 但 text_add 的 loc
            #   又被 apply 成 mesh 变换，两次叠加导致字幕落到画面外
            #   （实测 sub_0 世界 (0,−1.3,−5.8)、屏幕 row 1396）。
            #   修法：建完先归零 location，再设父级，最后赋局部坐标。
            ob = self.text(sb.text, name=f"sub_{len(made)}",
                           size=sub_size,
                           color=style.WHITE, emission=style.WHITE,
                           emission_strength=style.EMISSION_MAX_WHITE / 2.0)
            ob.data.align_x = "CENTER"
            ob.data.align_y = "CENTER"
            # 黑底投影：Blender text 没有 stroke，一层黑字垫在**更深处**。
            # ⚠ 必须同 size、同屏幕位置，只沿局部 +z 后退一点点。
            #   旧版写 size*1.03 + 下移 3px：CJK 笔画间隙只有 2-4px，
            #   外扩 1.3px、下移 3px 已经吃进笔画缝，黑字从缝里透出来，
            #   看起来像字幕重影（实测 2x 放大可见）。
            shadow = self.text(sb.text, name=f"sub_{len(made)}_sh",
                               size=sub_size, color=style.BLACK)
            shadow.data.align_x = "CENTER"
            shadow.data.align_y = "CENTER"
            for o, dz in ((ob, 0.0), (shadow, 0.02)):
                o.rotation_euler = (0.0, 0.0, 0.0)
                o.location = (0.0, 0.0, 0.0)      # 先归零，见上方注释
                o.parent = cam
                o.matrix_parent_inverse.identity()
                o.location = (sub_x, sub_y, -(depth + dz))
                # hide_render 只管最终渲染，视口（Blender GUI / OpenGL 预演）
                # 认的是 hide_viewport —— 只打 hide_render 时，打开 .blend
                # 会看到**全片所有字幕块同时叠在画面上**（实测 OB03 视口
                # 十几块字幕糊成一片）。两个都要打。
                o.hide_render = True
                o.hide_viewport = True
                o.keyframe_insert(data_path="hide_render", frame=1)
                o.keyframe_insert(data_path="hide_viewport", frame=1)
            made[key] = (ob, shadow)

        # 每块在自己的帧区间打开/关闭，f0/f1 夹进场景边界（缺陷 3）
        for sb in blocks:
            pair = made[(sb.text, sb.frame)]
            f0 = max(sb.frame, a) - self.frame_offset
            f1 = min(max(sb.end, sb.frame), b) - self.frame_offset
            for o in pair:
                o.hide_render = False
                o.hide_viewport = False
                o.keyframe_insert(data_path="hide_render", frame=f0)
                o.keyframe_insert(data_path="hide_viewport", frame=f0)
                o.hide_render = True
                o.hide_viewport = True
                o.keyframe_insert(data_path="hide_render", frame=f1 + 1)
                o.keyframe_insert(data_path="hide_viewport", frame=f1 + 1)
        self._sub_objs = made

    # ---------- 输出 ----------
    def _render_frames(self):
        r = self.scene.render
        tl = self.timeline()
        if self.VC_STILL:
            f = int(self.VC_STILL)
            self.scene.frame_set(self.to_scene_frame(f))
            r.filepath = os.environ.get("VC_STILL_OUT", f"/tmp/blender_still_f{f}.png")
            bpy.ops.render.render(write_still=True)
            return
        a, b = (self.frame_span if self.frame_span else (1, tl.total_frames))
        self.scene.frame_start = max(1, a - self.frame_offset)
        self.scene.frame_end = b - self.frame_offset
        r.filepath = os.environ.get("VC_FRAMES_OUT", "/tmp/blender_frames/f_####")
        bpy.ops.render.render(animation=True)

    # ---------- 帧预算核对 ----------
    def check_frame_budget(self):
        """声明区间 vs timeline 总帧数的一致性检查（只警告，不阻断）。"""
        tl = self.timeline()
        if self.frame_span:
            declared = self.frame_span[1] - self.frame_span[0] + 1
            if declared <= 0:
                print(f"⚠ {type(self).__name__}: frame_span 无效 {self.frame_span}")
        if self.span:
            try:
                a, b = tl.scene_span(self.span)
                if self.frame_span and not (a >= self.frame_span[0] and b <= self.frame_span[1]):
                    print(f"⚠ {type(self).__name__}: span {self.span} 覆盖 f{a}-{b}，"
                          f"超出声明区间 {self.frame_span}——检查分镜表")
            except TimelineError as e:
                print(f"⚠ {type(self).__name__}: {e}")

    def report(self):
        tl = self.timeline()
        total = tl.total_frames
        a, b = (self.frame_span if self.frame_span else (1, total))
        print(f"[{type(self).__name__}] 帧区间 f{a}-{b}（{(b-a+1)/tl.fps:.1f}s）"
              f" offset={self.frame_offset} engine={self.VC_ENGINE}"
              f" quality={self.VC_QUALITY} total_film={total}")
