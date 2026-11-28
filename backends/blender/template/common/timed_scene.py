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
            self.scene.eevee.taa_render_samples = (style.EEVEE_PREVIEW_SAMPLES
                                                   if self.VC_QUALITY == "preview"
                                                   else style.EEVEE_RENDER_SAMPLES)
        # 世界黑底（EEVEE 下纯黑；Cycles 下给一点环境光，否则金属全黑）
        self.scene.world = style.black_world(0.0 if self.VC_ENGINE != "cycles" else 0.35)

    # ---------- 时间轴 ----------
    def timeline(self) -> Timeline:
        """本项目的 Timeline（读 script/timeline.json）。"""
        if self._tl is None:
            path = os.path.join(self.VC_ROOT, TIMELINE_PATH) if self.VC_ROOT else TIMELINE_PATH
            self._tl = Timeline(path)
        return self._tl

    def to_scene_frame(self, absolute: int) -> int:
        """全片绝对帧号 → 场景内帧号（bpy 关键帧用）。"""
        return max(1, absolute - self.frame_offset)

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
            ob.scale = (0.0, 0.0, 0.0)
            ob.keyframe_insert(data_path="scale", frame=start)
            ob.scale = (1.0, 1.0, 1.0)
            ob.keyframe_insert(data_path="scale", frame=start + n)
            self._smooth(ob, "scale", start + n)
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
        ob.scale = (1.0, 1.0, 1.0)
        ob.keyframe_insert(data_path="scale", frame=start)
        for i, v in enumerate(pts[1:], 1):
            f = int(round(start + i * step))
            ob.scale = (v, v, v)
            ob.keyframe_insert(data_path="scale", frame=f)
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
        """在绝对帧 frame_abs 上给 ob 打关键帧（loc/rot/scale）。"""
        f = self.to_scene_frame(frame_abs)
        for path, value in props.items():
            setattr(ob, path, value)
            ob.keyframe_insert(data_path=path, frame=f)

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
        """每帧按绝对帧号查 timeline，字幕文本变了就换 text 对象的 body。

        Blender 的文本对象在帧间改 body 不会自动重算几何（对齐会漂），
        所以做法是：每个不同的字幕块建一个常驻 text 对象，用可见性关键帧切换。
        这里只切换 `hide_render`——比改 body 稳，且 QC 能从像素读出来。
        """
        self._sub_objs = {}
        tl = self.timeline()
        seen = []
        for sb in tl.all("sub"):
            if sb.text in seen:
                continue
            seen.append(sb.text)
            ob = self.text(sb.text, name=f"sub_{len(seen)}", loc=(0, style.SUBTITLE_Y, 0),
                           size=style.FONT_SUBTITLE, color=style.WHITE)
            ob.data.align_x = "CENTER"
            ob.data.align_y = "CENTER"
            # 黑边：Blender 文本没有 stroke，用一层稍大的黑字垫在后面
            shadow = self.text(sb.text, name=f"sub_{len(seen)}_sh",
                               loc=(0, style.SUBTITLE_Y, -0.02),
                               size=style.FONT_SUBTITLE, color=style.BLACK)
            shadow.data.align_x = "CENTER"
            shadow.data.align_y = "CENTER"
            ob.data.materials[0].node_tree.nodes["Principled BSDF"].inputs[
                "Roughness"].default_value = 1.0
            self._sub_objs[sb.text] = (ob, shadow)
            # 默认全隐藏，靠关键帧打开
            for o in (ob, shadow):
                o.hide_render = True
                o.keyframe_insert(data_path="hide_render", frame=1)
        # 每个块在自己的帧区间打开/关闭
        for sb in tl.all("sub"):
            pair = self._sub_objs[sb.text]
            f0 = self.to_scene_frame(sb.frame)
            f1 = self.to_scene_frame(max(sb.end, sb.frame))
            for o in pair:
                o.hide_render = False
                o.keyframe_insert(data_path="hide_render", frame=f0)
                o.hide_render = True
                o.keyframe_insert(data_path="hide_render", frame=f1 + 1)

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
        self.scene.frame_start = self.to_scene_frame(a)
        self.scene.frame_end = self.to_scene_frame(b)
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
