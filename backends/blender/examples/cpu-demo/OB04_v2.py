"""OB04  核心排：24 个车间，两种活法（V2 真 3D）

分镜：f1769-2371（603 帧）。物体 die_big / p_cores（8） / e_cores（16） /
power_bar / 三个标签。

V2 的核心视觉（与 V1 的根本差别）
    V1 是「一张大板子上贴 24 张小卡片」——薄板 + 逐物体按像素定位。
    V2 是「一块**托盘**，24 个实体方块嵌在托盘里」：
      · 托盘 = 底板 + 四面有厚度的围边（凹槽的边界要看得见）
      · 方块坐在托盘底上 → 侧面 + 顶面都可见，且被围边包着
      · 近侧围边压低到 0.12（俯 24° 时不遮 E 核），远侧 0.22（露凹槽背墙）
    功率条 = **竖起来立在台面上的发光柱**（V1 是躺平的横条）

⚠ 台面是**有限板**，不是无限地面
    3/4 俯视机位下无限地面会铺到画面底边 → 631–706 行全是地面灰度
    → 违反「字幕带外无墨迹」。台面近边垂直于视线，整条边落在同一屏幕行。

⚠ 紫度纪律（三点光下紫会被冲白）
    紫件必须用「深紫基色 + 弱自发光」，不是「亮紫基色 + 强自发光」。
    实测 base(0.16,0.08,0.50) + es0.15 → B−R 中位 68..76（判据 ≥ +60）；
    V1 的 base(0.30,0.22,0.62) + es0.55 → B−R +16（紫几乎消失）。
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402

# ---- 颜色 ----
PURPLE_CORE = (0.16, 0.08, 0.50, 1.0)    # P 核（深紫底，弱紫光 → 保住紫）
TRAY_FLOOR = (0.52, 0.53, 0.57, 1.0)     # 托盘底板
TRAY_RIM = (0.70, 0.71, 0.75, 1.0)       # 托盘围边（亮 → 凹槽边界清晰）
E_CORE = (0.28, 0.30, 0.36, 1.0)         # E 核（暗灰）
PILLAR = (0.16, 0.08, 0.50, 1.0)         # 功率柱（与主角同紫）

# ---- 几何（世界单位）----
TRAY_W, TRAY_D = 3.20, 1.90              # 托盘外廓
TRAY_T = 0.10                            # 底板厚
WALL_T = 0.09                            # 围边厚
WALL_H = 0.12                            # 围边高（近侧同高，E 核不会被遮）
WALL_H_FAR = 0.22                        # 远侧围边更高 → 露出凹槽背墙
P_SIDE, P_GAP, P_N = 0.26, 0.085, 8
E_SIDE, E_GAP, E_N = 0.145, 0.040, 16
P_ROW_Y = 0.44                           # P 排（远）
E_ROW_Y = -0.40                          # E 排（近）
# ⚠ 功率柱是唯一紫件 + 「总功耗」的视觉锚点。0.19×1.05 在 24° 俯角下只占
#   屏幕 0.3%，渲出来是一根牙签（OB05 同问题实测）。放大到 0.40×1.45，
#   并把落点往画面内挪（128 太贴边，dolly 时会被裁）。
# ⚠ 放大后 1.45 高会把标题「没有花在更快上」的左端挡住（实测 f2300）。
#   降高到 1.05、并把落点往左下移到 (170, 585)：柱顶到 195 行，标题从 96 行起，
#   中间留 60px 空档；宽度 0.40 保证有「柱」的体积（0.19 时是一根牙签）。
PILLAR_W, PILLAR_H = 0.40, 1.05          # 功率柱

# ---- 台面 ----
STAGE_W = 6.40
STAGE_D = 4.60
STAGE_T = 0.08
STAGE_T_NEAR = -1.50
STAGE_T_FAR = 3.10


class OB04(TimedScene):
    span = ["S14", "S15", "S16", "S17"]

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

    def grow_z(self, ob, f0, dur):
        """从**底部**往上长高（功率柱用）：z 缩放 0→1，原点留在地面。

        ⚠ 网格原点必须先挪到底面：cube 的原点在中心，直接缩 z 会一半沉进
          地面。用 data.transform 把顶点整体上移 h/2。
        """
        base = tuple(ob["vc_base_scale"])
        s0 = self.to_scene_frame(f0)
        ob.scale = (base[0], base[1], 0.001)
        ob.keyframe_insert(data_path="scale", frame=s0 - 1)
        ob.scale = (base[0], base[1], 0.001)
        ob.keyframe_insert(data_path="scale", frame=s0)
        ob.scale = base
        ob.keyframe_insert(data_path="scale", frame=s0 + dur)
        self._smooth(ob, "scale", s0 + dur)
        self._set_tail(ob, s0 + dur)
        return ob

    # ---------- 台面 ----------
    def stage_slab(self):
        """有限台面板：近边垂直于视线 → 整条近边落在同一屏幕行。

        相机无 roll 时，地面上「视深相同」的点投影到同一屏幕行
        （right·up = 0、fwd·up = 0），所以近边位置可以精确控制。
        """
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
        f14, f15, f16, f17 = F("S14"), F("S15"), F("S16"), F("S17")
        end = tl.end_of("S17")

        self.stage_slab()

        # ================= 托盘（die_big） =================
        tray_rig, _ = self.rig_at("tray_rig", 520, 372)
        floor = self.box("tray_floor", (0.0, 0.0, TRAY_T / 2),
                         (TRAY_W, TRAY_D, TRAY_T), TRAY_FLOOR, roughness=0.55,
                         bevel=0.012, parent=tray_rig)
        # 四面围边：近侧矮（不遮 E 核），远侧高（露凹槽背墙）
        rims = [
            self.box("rim_near", (0.0, -TRAY_D / 2 + WALL_T / 2,
                                  TRAY_T + WALL_H / 2),
                     (TRAY_W, WALL_T, WALL_H), TRAY_RIM, roughness=0.4,
                     bevel=0.008, parent=tray_rig),
            self.box("rim_far", (0.0, TRAY_D / 2 - WALL_T / 2,
                                 TRAY_T + WALL_H_FAR / 2),
                     (TRAY_W, WALL_T, WALL_H_FAR), TRAY_RIM, roughness=0.4,
                     bevel=0.008, parent=tray_rig),
            self.box("rim_left", (-TRAY_W / 2 + WALL_T / 2, 0.0,
                                  TRAY_T + WALL_H / 2),
                     (WALL_T, TRAY_D - 2 * WALL_T, WALL_H), TRAY_RIM,
                     roughness=0.4, bevel=0.008, parent=tray_rig),
            self.box("rim_right", (TRAY_W / 2 - WALL_T / 2, 0.0,
                                   TRAY_T + WALL_H / 2),
                     (WALL_T, TRAY_D - 2 * WALL_T, WALL_H), TRAY_RIM,
                     roughness=0.4, bevel=0.008, parent=tray_rig),
        ]

        # ================= 8 个 P 核（远排，紫） =================
        p_span = P_N * P_SIDE + (P_N - 1) * P_GAP
        p_cores = []
        for i in range(P_N):
            x = -p_span / 2 + P_SIDE / 2 + i * (P_SIDE + P_GAP)
            ob = self.box(f"p_core_{i}",
                          (x, P_ROW_Y, TRAY_T + P_SIDE / 2),
                          (P_SIDE, P_SIDE, P_SIDE), PURPLE_CORE, metallic=0.0,
                          roughness=0.45, emission=style.PURPLE, es=0.20,
                          bevel=0.010, parent=tray_rig)
            p_cores.append(ob)

        # ================= 16 个 E 核（近排，暗灰） =================
        e_span = E_N * E_SIDE + (E_N - 1) * E_GAP
        e_cores = []
        for i in range(E_N):
            x = -e_span / 2 + E_SIDE / 2 + i * (E_SIDE + E_GAP)
            ob = self.box(f"e_core_{i}",
                          (x, E_ROW_Y, TRAY_T + E_SIDE / 2),
                          (E_SIDE, E_SIDE, E_SIDE), E_CORE, metallic=0.0,
                          roughness=0.5, bevel=0.006, parent=tray_rig)
            e_cores.append(ob)

        # ---- 入场 ----
        # ⚠ 托盘必须**从标题就在场**（V1 是 f14−30 起 0.86 缩放）：
        #   若等到 f15 才入场，f1769–f1830 只剩标题 + 一块空台面，
        #   画面读作「还没开始」（实测 f1800 空得发慌）。
        self.key(floor, [(f14 - 30, 0.86), (f14, 1.0)])
        for i, r in enumerate(rims):
            self.key(r, [(f14 - 24 + i * 3, 0.0), (f14 - 4 + i * 3, 1.0)])
        for i, ob in enumerate(p_cores):        # 逐列入场（每列 4 帧）
            self.key(ob, [(f15 + 8 + i * 4, 0.0), (f15 + 20 + i * 4, 1.0)])
            self.breathe(ob, until=end, amount=0.03, period=36)
        for i, ob in enumerate(e_cores):        # 逐列入场（每列 3 帧）
            self.key(ob, [(f16 + i * 3, 0.0), (f16 + 12 + i * 3, 1.0)])
            self.breathe(ob, until=end, amount=0.03, period=34)
        self.breathe(floor, until=end, amount=0.012, period=40)
        for r in rims:
            self.breathe(r, until=end, amount=0.015, period=38)

        # ================= 功率柱（竖起来立在台面上） =================
        # 落点从 px=128（几乎贴左边界）挪到 200，柱子放大后才不会被裁
        pillar_rig, _ = self.rig_at("pillar_rig", 168, 588)
        pillar = self.box("power_pillar", (0.0, 0.0, PILLAR_H / 2),
                           (PILLAR_W, PILLAR_W, PILLAR_H), PILLAR,
                           metallic=0.0, roughness=0.35, emission=style.PURPLE,
                           es=0.30, bevel=0.012, parent=pillar_rig)
        # ⚠ 原点挪到底面 → grow_z 从地面往上长
        pillar.data.transform(Matrix.Translation((0.0, 0.0, PILLAR_H / 2)))
        pillar.location = (0.0, 0.0, 0.0)
        pillar["vc_base_scale"] = (PILLAR_W, PILLAR_W, PILLAR_H)
        # ⚠ 柱子必须在 f17+40 之前**完全不可见**。只把 scale.z 压到 0.001
        #   不够：被压扁的立方体仍有 0.19×0.19 的顶面，在 24° 俯角下投影
        #   成 53×30px 的紫色小片，挂在台面左下角（实测 f1800）。
        #   用 hide_render/hide_viewport 关键帧彻底藏掉。
        for f in (1, f17 + 38):
            pillar.hide_render = True
            pillar.hide_viewport = True
            pillar.keyframe_insert(data_path="hide_render", frame=f)
            pillar.keyframe_insert(data_path="hide_viewport", frame=f)
        pillar.hide_render = False
        pillar.hide_viewport = False
        pillar.keyframe_insert(data_path="hide_render",
                               frame=self.to_scene_frame(f17 + 40))
        pillar.keyframe_insert(data_path="hide_viewport",
                               frame=self.to_scene_frame(f17 + 40))
        self.grow_z(pillar, f17 + 40, 40)
        self.emis(pillar, [(f17 + 40, 0.10), (f17 + 56, 0.30),
                           (f17 + 80, 0.30)])

        # ================= 脉冲（f2190） =================
        # ⚠ 紫件脉冲**只能小幅提自发光**：三点光下 es 一高，白色高光会混进
        #   紫件像素、把 B−R 中位拉低（es0.55 → +16，es0.20 → +71）。
        for ob in p_cores:
            self.emis(ob, [(f17 - 1, 0.20), (f17 + 15, 0.30), (f17 + 30, 0.20)])
        for ob in e_cores:
            self.emis(ob, [(f17 - 1, 0.0), (f17 + 15, 0.0), (f17 + 30, 0.22)])

        # ================= 文字 =================
        title = self.caption("没有花在更快上", name="title", px=640, py=132,
                             ink=style.INK_LABEL, emission=style.WHITE,
                             emission_strength=1.0)
        self.key(title, [(f14 - 8, 0.72), (f14, 1.0)])
        self.breathe(title, until=end, amount=0.02, period=38)

        lab_p = self.caption("8 个干重活", name="lab_p", px=1092, py=262,
                              ink=style.INK_SMALL, color=style.PURPLE,
                              emission=style.PURPLE, emission_strength=0.30)
        self.key(lab_p, [(f16, 0.0), (f16 + 18, 1.0)])
        self.breathe(lab_p, until=end, amount=0.03, period=36)

        lab_e = self.caption("16 个干轻活", name="lab_e", px=1092, py=392,
                              ink=style.INK_SMALL, emission=style.WHITE,
                              emission_strength=1.0)
        self.key(lab_e, [(f16 + 6, 0.0), (f16 + 24, 1.0)])
        self.breathe(lab_e, until=end, amount=0.03, period=36)

        lab_ghz = self.caption("4.06 GHz / 2.75 GHz", name="lab_ghz", px=640,
                               py=548, ink=style.INK_SMALL,
                               emission=style.WHITE, emission_strength=1.0)
        self.key(lab_ghz, [(f16 + 30, 0.0), (f16 + 48, 1.0)])
        self.breathe(lab_ghz, until=end, amount=0.02, period=38)


if __name__ == "__main__":
    OB04().render()
