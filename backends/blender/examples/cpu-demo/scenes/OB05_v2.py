"""OB05  功耗墙：电就这么多（V2 真 3D）

分镜：f2402-2793（392 帧）。物体 bulbs（4） / heatsink（5 片） /
大数字 `253 W` / 标签「最大睿频功耗」。

V2 的核心视觉
    ① **散热片 = 真实的散热鳍片组**：底座 + 5 片竖立的鳍片，
       每片有厚度、有间距，从 3/4 视角能看到鳍片之间的缝隙与内侧面。
       ⚠ 鳍片必须**沿屏幕横向排开**（薄面垂直于视线方向）：若鳍片的
       宽面正对镜头，后面的鳍片全被挡住，渲成一整块实心板
       （实测第一版：鳍片宽 1.34 沿深度排 → 画面是一块大白砖）。
       改成「薄片沿 X 排开、长边沿 Y」→ 5 根竖鳍 + 4 道可见的缝。
    ② **灯泡 = 球体 + 灯颈 + 灯座**：球立在灯座上、灯座站在台面上，
       有接地阴影；V1 是 4 个悬空的球（ball() 直接放在画面坐标里）。
    ③ 鳍片从**下方升起**（location 位移，不碰 scale —— 缩放会改长方体比例）。

⚠ 台面是**有限板**：3/4 俯视机位下无限地面会铺到画面底边，
   631–706 行全是地面灰度 → 违反「字幕带外无墨迹」。

⚠ 紫度纪律：紫件必须「深紫基色 + 弱自发光」。
   本镜头的紫件是**功率柱**（承接 OB04 结尾的功率条），B−R 要 ≥ +60。
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402

# ---- 颜色 ----
BULB_GLASS = (0.82, 0.66, 0.36, 1.0)   # 灯泡玻璃（白炽的暖黄：
                                     # 近白基色 + 三点光 = 整个球等亮、
                                     # 渲成平的白圆盘；偏暖的基色才有
                                     # 明暗梯度，球才立得住）
BULB_BASE = (0.22, 0.23, 0.27, 1.0)    # 灯座
FIN_METAL = (0.62, 0.64, 0.69, 1.0)    # 散热鳍片（铝）
FIN_BASE = (0.34, 0.36, 0.41, 1.0)     # 散热底座
PILLAR = (0.16, 0.08, 0.50, 1.0)       # 功率柱（紫）

# ---- 几何（世界单位）----
FIN_N = 5                               # 鳍片数
FIN_T, FIN_GAP = 0.155, 0.115           # 单片厚度 / 间距（沿 X 排开）
FIN_LEN, FIN_H = 1.16, 0.62             # 单片长边（沿 Y）/ 高
FIN_BASE_W = FIN_N * FIN_T + (FIN_N - 1) * FIN_GAP
FIN_BASE_D, FIN_BASE_H = 1.34, 0.09
BULB_R = 0.17                           # 灯泡球半径
BULB_STEM_R, BULB_STEM_H = 0.070, 0.13  # 灯颈
BULB_FOOT_R, BULB_FOOT_H = 0.145, 0.050  # 灯座
BULB_DX = 0.56                          # 灯泡间距
# ⚠ 功率柱是**本镜头唯一的紫件**，也是「253 W 有多耗电」的视觉锚点。
#   实测 0.17 宽 × 0.92 高 只占屏幕 0.20%（1799px）、渲出来是一根牙签
#   （截图确认：右侧只有一条 35px 宽的紫线，读不出「功率柱」）。
#   放大到 0.42 × 1.55 → 占屏 ~1.2%，才有「柱」的体积。
PILLAR_W, PILLAR_H = 0.42, 1.55         # 功率柱

# ---- 台面 ----
STAGE_W = 6.40
STAGE_D = 4.60
STAGE_T = 0.08
STAGE_T_NEAR = -1.50
STAGE_T_FAR = 3.10


class OB05(TimedScene):
    span = ["S18", "S19", "S20"]

    def setup(self):
        super().setup()
        self.rgb_lights(key=700, fill=110, rim=230)
        # 俯 24° + 偏 12°：侧面投影率 sin24 = 41%，两个面同时可见
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=6.9,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.2)

    # ---------- 薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走 `_set_scaled`（按 vc_base_scale 乘标量），直接写 scale 会毁比例。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def box(self, name, loc, size, color, metallic=0.0, roughness=0.45,
            emission=None, es=0.0, bevel=0.0, parent=None, yaw=None):
        ob = self.cube(name, loc=loc, size=1.0, color=color,
                       metallic=metallic, roughness=roughness,
                       emission=emission, emission_strength=es)
        ob.scale = size
        if bevel > 0:
            bpy.ops.object.modifier_add(type="BEVEL")
            ob.modifiers[-1].width = min(bevel, min(size) * 0.25)
            ob.modifiers[-1].segments = 2
            bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = tuple(ob.scale)
        if yaw is not None:
            ob.rotation_euler = (0.0, 0.0, math.radians(yaw))
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def sphere(self, name, loc, r, color, emission=None, es=0.0,
               roughness=0.25, parent=None):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc,
                                             segments=32, ring_count=16)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, 0.0,
                             emission, es))
        bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = (1.0, 1.0, 1.0)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    # ---------- 台面 ----------
    def stage_slab(self):
        """有限台面板：近边垂直于视线 → 整条近边落在同一屏幕行。"""
        cam = self.scene.camera
        # ⚠ 必须先 update：camera_34() 直接写 location/rotation_euler，
        #   matrix_world 要等 depsgraph 更新后才同步 —— 读到的是**旧机位**
        #   的基向量，台面近边会摆成斜线。
        bpy.context.view_layer.update()
        m = cam.matrix_world.to_3x3()
        right = Vector((m @ Vector((1.0, 0.0, 0.0))))
        right.z = 0.0
        right.normalize()
        fwd = Vector((m @ Vector((0.0, 0.0, -1.0))))
        fwd.z = 0.0
        fwd.normalize()
        tc = (STAGE_T_NEAR + STAGE_T_FAR) / 2.0
        yaw = math.degrees(math.atan2(right.y, right.x))
        slab = self.box("stage", (fwd.x * tc, fwd.y * tc, -STAGE_T / 2),
                        (STAGE_W, STAGE_D, STAGE_T),
                        (0.014, 0.014, 0.016, 1.0), roughness=0.92,
                        bevel=0.01, yaw=yaw)
        slab["vc_is_ground"] = True
        return slab

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f18, f19, f20 = F("S18"), F("S19"), F("S20")
        end = tl.end_of("S20")

        self.stage_slab()

        # ================= 4 盏白炽灯（球 + 灯颈 + 灯座） =================
        # 摆在**后左**，与右前方的散热鳍片组形成对角构图
        bulb_rig, _ = self.rig_at("bulb_rig", 300, 520)
        bulbs = []
        for i in range(4):
            x = (i - 1.5) * BULB_DX
            foot = self.box(f"bulb_foot_{i}", (x, 0.0, BULB_FOOT_H / 2),
                            (BULB_FOOT_R * 2, BULB_FOOT_R * 2, BULB_FOOT_H),
                            BULB_BASE, roughness=0.5, bevel=0.008,
                            parent=bulb_rig)
            stem = self.box(f"bulb_stem_{i}",
                            (x, 0.0, BULB_FOOT_H + BULB_STEM_H / 2),
                            (BULB_STEM_R * 2, BULB_STEM_R * 2, BULB_STEM_H),
                            BULB_BASE, roughness=0.4, bevel=0.006,
                            parent=bulb_rig)
            zc = BULB_FOOT_H + BULB_STEM_H + BULB_R
            glass = self.sphere(f"bulb_{i}", (x, 0.0, zc), BULB_R, BULB_GLASS,
                                emission=style.WHITE, es=0.0, roughness=0.18,
                                parent=bulb_rig)
            bulbs.append((foot, stem, glass, i))

        for foot, stem, glass, i in bulbs:
            self.key(foot, [(f18, 0.0), (f18 + 16, 1.0)])
            self.key(stem, [(f18 + 3, 0.0), (f18 + 18, 1.0)])
            self.key(glass, [(f18 + 6, 0.0), (f18 + 20, 1.0)])
            # 4 盏**同时**点亮（解说就是「四盏同时全亮」）
            # ⚠ 自发光不能拉满：1.6 时球体整个截白，渲成一个**平的白圆盘**，
            #   读不出球形。0.55 时还有明暗梯度与高光点 → 是球。
            self.emis(glass, [(f19, 0.0), (f19 + 12, 0.55)])
            self.breathe(glass, until=end, amount=0.05, period=34)
            self.breathe(foot, until=end, amount=0.02, period=38)

        # ================= 散热鳍片组（底座 + 5 片竖鳍） =================
        # 摆在**前右**：与灯泡形成对角，且不挡 `253 W`
        sink_rig, _ = self.rig_at("sink_rig", 930, 452)
        sink_base = self.box("sink_base", (0.0, 0.0, FIN_BASE_H / 2),
                             (FIN_BASE_W, FIN_BASE_D, FIN_BASE_H),
                             FIN_BASE, roughness=0.5, bevel=0.010,
                             parent=sink_rig)
        # 鳍片之间的底板：让缝里有东西（不是纯黑），读作「深槽」
        sink_plate = self.box("sink_plate", (0.0, 0.0, FIN_BASE_H + 0.010),
                              (FIN_BASE_W, FIN_BASE_D, 0.020), FIN_METAL,
                              metallic=0.5, roughness=0.45, parent=sink_rig)
        fins = []
        for i in range(FIN_N):
            x = (i - (FIN_N - 1) / 2.0) * (FIN_T + FIN_GAP)
            fin = self.box(f"fin_{i}", (x, 0.0, FIN_BASE_H + FIN_H / 2),
                           (FIN_T, FIN_LEN, FIN_H), FIN_METAL, metallic=0.5,
                           roughness=0.32, bevel=0.006, parent=sink_rig)
            fins.append(fin)

        # 鳍片从**下方升起**（location 位移，不碰 scale —— 缩放会改长方体比例）
        self.key(sink_base, [(f20 - 10, 0.0), (f20 + 8, 1.0)])
        self.key(sink_plate, [(f20 - 6, 0.0), (f20 + 10, 1.0)])
        for i, fin in enumerate(fins):
            f0 = f20 + i * 6
            goal = tuple(fin.location)
            fin.location = (goal[0], goal[1], goal[2] - 0.42)
            fin.keyframe_insert("location", frame=self.to_scene_frame(f20 - 20))
            fin.location = goal
            fin.keyframe_insert("location", frame=self.to_scene_frame(f0))
            fin.keyframe_insert("location", frame=self.to_scene_frame(f0 + 30))
            self._smooth(fin, "location", f0 + 30)
            self._set_tail(fin, self.to_scene_frame(f0 + 30))
            self.breathe(fin, until=end, amount=0.02, period=34)
        self.breathe(sink_base, until=end, amount=0.015, period=38)

        # ================= 功率柱（紫，立在台面最右） =================
        pillar_rig, _ = self.rig_at("pillar_rig", 1150, 540)
        pillar = self.box("power_pillar", (0.0, 0.0, PILLAR_H / 2),
                           (PILLAR_W, PILLAR_W, PILLAR_H), PILLAR,
                           metallic=0.0, roughness=0.35, emission=style.PURPLE,
                           es=0.25, bevel=0.010, parent=pillar_rig)
        self.key(pillar, [(f20 + 40, 0.0), (f20 + 70, 1.0)])
        self.breathe(pillar, until=end, amount=0.025, period=32)

        # ================= 文字 =================
        title = self.caption("为什么不全是重活核？", name="title", px=640,
                              py=136, ink=style.INK_LABEL,
                              emission=style.WHITE, emission_strength=1.0)
        self.key(title, [(f18 - 8, 0.86), (f18, 1.0)])
        self.breathe(title, until=end, amount=0.02, period=38)

        # 拉丁字形比 CJK 矮 23%，乘 1.35 才与标题视觉等重
        # ⚠ 位置：数字与标签必须落在**中间的竖直空档**（x 430–760），
        #   且与灯泡（左下）、鳍片组（右下）都不重叠 ——
        #   灯泡落在 py520 的地面上（屏幕行 430+），数字占行 187–317；
        #   标签 6 个 CJK 字在 ink=71 下宽 426px，锚在 px=600 会压到
        #   鳍片（x≥745），所以锚在 px=420（跨 207–633）。
        power = self.caption("253 W", name="power", px=600, py=252,
                              ink=style.INK_TITLE * 1.35,
                              emission=style.WHITE, emission_strength=1.2)
        self.key(power, [(f18 - 6, 0.62), (f18 + 14, 1.0)])
        self.breathe(power, until=end, amount=0.012, period=36)
        # f20+60 缩放脉冲 1.0→1.12→1.0
        self.key(power, [(f20 + 60, 1.0), (f20 + 75, 1.12), (f20 + 90, 1.0)])

        lab = self.caption("最大睿频功耗", name="power_label", px=420, py=352,
                           ink=style.INK_TEXT + 8, emission=style.WHITE,
                           emission_strength=1.0)
        self.key(lab, [(f18 - 6, 0.62), (f18 + 14, 1.0)])
        self.breathe(lab, until=end, amount=0.02, period=36)


if __name__ == "__main__":
    OB05().render()
