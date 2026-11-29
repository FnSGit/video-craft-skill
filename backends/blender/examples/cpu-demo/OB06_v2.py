"""OB06  频率的天花板：一千二百倍（V2 真 3D）

分镜：f2824-3205（382 帧）。物体：立体折线路径 / 两个节拍柱 / 三个大数字。

V1 的病灶（实测，不是感觉）：
  · 机位俯角 3.66° → 侧/顶面投影率 sin(3.66)=6.4%，等于正面正交投影
  · plate() 厚 0.02 世界单位 = 屏上 4.9px，可见侧面只有 0.31px（亚像素）
  · 坐标系折线是**正对屏幕的平面**，一眼就是 PPT 里的折线图
  · 无地面 → 悬空、无接地阴影；无景深、单光源 → 面内几乎常数色

V2 的处方：
  ① 折线变成**真实的立体路径**：低台 → 竖起的台阶立面 → 架在支腿上的高架道，
     全部有厚度、落在地面上。方向性来自几何本身（低 → 高）。
  ② 节拍点是**立在路径上的小柱体**（柱身 + 顶盖），不是屏幕上的点。
     快慢节奏用顶盖的 emission 脉冲表达（8086 每 6 帧、14900K 每 2 帧）。
  ③ 斜机位（俯 22° + 偏 13°）+ 三点光 + 可见地面 + 景深 f/4.5。
  ④ 文字全部走 `caption()`（挂相机的广告牌，像素精确），不占世界坐标。

机位（common/projection.py 离线复算 + Blender 内探针复核）：
  camera_34(pitch=22, yaw=13, dist=7.0, target=(0,0,0.30), focal=38, f/4.5)
  → 相机 (-1.46,-6.32,2.92)，f_px=1351

实测 OBLIQUE（scripts/probe_flatness.py，镜中帧 f3014）= **100.0%**
（front 0.0% / mid 0.3% / deep 99.7%）
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402
from common import projection  # noqa: E402

# 拉丁字形比 CJK 矮 0.70/0.94 → 拉丁文本的 ink 乘这个比值才与中文视觉等重
LATIN_K = projection.INK_RATIO_CJK / projection.INK_RATIO_LATIN

DECK = (0.50, 0.52, 0.57, 1.0)        # 台面：冷灰金属
DECK_EDGE = (0.30, 0.31, 0.35, 1.0)   # 立面 / 支腿：暗一档
MARK_WHITE = (0.92, 0.93, 0.96, 1.0)
MARK_PURPLE = (0.16, 0.08, 0.50, 1.0)  # 三点光下保紫配方：深紫基色 + metallic=0

# ---- 几何（世界单位）----
HALF_W = 0.42                           # 路径半宽
LOW_X0, LOW_X1 = -2.55, -0.95          # 低台
LOW_TOP = 0.14                         # 低台面高
RISER_X0, RISER_X1 = -0.95, -0.80      # 台阶立面
HIGH_X0, HIGH_X1 = -0.80, 1.62         # 高架道
HIGH_BOT, HIGH_TOP = 0.26, 0.40        # 高架道板（底/顶）
CURB_X0, CURB_X1 = 1.46, 1.62          # 路径尽头的挡块（路走到头了）
CURB_TOP = 0.56
LEG_X = (-0.52, 0.10, 0.72, 1.34)      # 支腿位置
LEG_Y = (-0.30, 0.30)
LEG_HW = 0.065

M1_X = -1.80                           # 8086 节拍柱
PYL1_H = 0.30
M2_X = 1.30                            # 14900K 节拍柱（整根紫柱，不只是顶盖）
PYL2_H = 0.56
PYL_HW = 0.07
PYL2_HW = 0.15                         # 14900K 柱更粗（主角强调件，屏占比 ≥0.8%）
CAP_HW = 0.14
CAP_H = 0.10


class OB06(TimedScene):
    span = ["S21", "S22", "S23"]
    PY_TITLE = 118
    # 两个频率数字分别贴在各自柱帽**上方**（柱 1 在左前、柱 2 在右后，
    # 屏幕上高度差 ~110px，所以两个标签不同行；与标题分列两侧不重叠）。
    PX_M1, PX_M2 = 250, 1078          # 6.0 GHz 放在紫柱**右侧**（柱占 x 821–949）
    PY_FREQ_1, PY_FREQ_2 = 268, 252
    # 年代小字：左下那行落在低台**下面**（低台在屏幕上占 374–500 行，
    # 压在上面会糊），右下那行在高架道下面。
    PY_ERA_1, PY_ERA_2 = 545, 470
    PY_RATIO = 570

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.022, 0.022, 0.026, 1.0), roughness=0.92)
        self.rgb_lights(key=620, fill=90, rim=200)
        self.camera_34(pitch_deg=22.0, yaw_deg=13.0, dist=7.0,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.5)

    # ---------- 薄封装 ----------
    def key(self, ob, frames_vals):
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def grow(self, ob, f0, dur=16):
        """从 0 缩放到 1（入场）。⚠ final=0 会让它永远停在 0 —— 那是 V1 的 fade。"""
        return self.enter(ob, f0, dur, final=1.0)

    def box(self, name, loc, size, color, metallic=0.0, roughness=0.45,
            emission=None, es=0.0, bevel=0.0, parent=None):
        ob = self.cube(name, loc=loc, size=1.0, color=color,
                       metallic=metallic, roughness=roughness,
                       emission=emission, emission_strength=es)
        ob.scale = size
        if bevel > 0:
            bpy.ops.object.modifier_add(type="BEVEL")
            ob.modifiers[-1].width = bevel
            ob.modifiers[-1].segments = 3
            bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = tuple(ob.scale)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def grow_x(self, ob, f0, f1, edge_x, sign=1.0):
        """沿 x **从 edge_x 长出来**（draw-on）。

        只改 scale.x 与 location.x：其余轴保持基准值，薄板不会被撑成正方体。
        sign=+1 → 左端钉在 edge_x 向 +x 长；sign=-1 → 右端钉在 edge_x 向 -x 长。
        """
        b = self._base_scale(ob)
        half = b[0] / 2.0
        y, z = ob.location[1], ob.location[2]
        for f, k in ((f0, 0.015), (f1, 1.0)):
            ob.scale = (b[0] * k, b[1], b[2])
            ob.keyframe_insert(data_path="scale", frame=self.to_scene_frame(f))
            ob.location = (edge_x + sign * half * k, y, z)
            ob.keyframe_insert(data_path="location", frame=self.to_scene_frame(f))
        self._set_tail(ob, self.to_scene_frame(f1))
        return ob

    def grow_up(self, ob, f0, f1):
        """从地面「长高」：底面贴地不动，顶面上升。"""
        b = self._base_scale(ob)
        x, y = ob.location[0], ob.location[1]
        half = b[2] / 2.0
        for f, k in ((f0, 0.012), (f1, 1.0)):
            ob.scale = (b[0], b[1], b[2] * k)
            ob.keyframe_insert(data_path="scale", frame=self.to_scene_frame(f))
            ob.location = (x, y, half * k)
            ob.keyframe_insert(data_path="location", frame=self.to_scene_frame(f))
        self._set_tail(ob, self.to_scene_frame(f1))
        return ob

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_axis = F("S21"), F("S22")
        f_old, f_new = f_axis + 60, f_axis + 120      # 2959 / 3019
        f_cmp = F("S23")
        end = tl.end_of("S23")

        # 装配体：几何按世界坐标摆，挂一个 rig 只做分组（rig 落在世界原点）
        rig = self.rig("ob06_rig", px=640, py=440, yaw_deg=0.0)
        rig.location = (0.0, 0.0, 0.0)

        # ---- 路径：低台 → 台阶立面 → 高架道 → 尽头挡块 ----
        low = self.box("deck_low",
                       ((LOW_X0 + LOW_X1) / 2, 0.0, LOW_TOP / 2),
                       (LOW_X1 - LOW_X0, HALF_W * 2, LOW_TOP),
                       DECK, metallic=0.55, roughness=0.30, bevel=0.012)

        riser = self.box("deck_riser",
                         ((RISER_X0 + RISER_X1) / 2, 0.0, HIGH_TOP / 2),
                         (RISER_X1 - RISER_X0, HALF_W * 2, HIGH_TOP),
                         DECK_EDGE, metallic=0.45, roughness=0.36, bevel=0.008)

        high = self.box("deck_high",
                        ((HIGH_X0 + HIGH_X1) / 2, 0.0, (HIGH_BOT + HIGH_TOP) / 2),
                        (HIGH_X1 - HIGH_X0, HALF_W * 2, HIGH_TOP - HIGH_BOT),
                        DECK, metallic=0.55, roughness=0.30, bevel=0.012)

        curb = self.box("deck_curb",
                        ((CURB_X0 + CURB_X1) / 2, 0.0, (HIGH_TOP + CURB_TOP) / 2),
                        (CURB_X1 - CURB_X0, HALF_W * 2, CURB_TOP - HIGH_TOP),
                        DECK_EDGE, metallic=0.5, roughness=0.32, bevel=0.008)

        legs = []
        for lx in LEG_X:
            for ly in LEG_Y:
                legs.append(self.box(f"leg_{lx}_{ly}",
                                     (lx, ly, HIGH_BOT / 2),
                                     (LEG_HW * 2, LEG_HW * 2, HIGH_BOT),
                                     DECK_EDGE, metallic=0.7, roughness=0.35,
                                     bevel=0.006))

        # ---- 两个节拍柱（立在路径上的小柱体）----
        p1 = self.box("beat_8086_pylon", (M1_X, 0.0, LOW_TOP + PYL1_H / 2),
                      (PYL_HW * 2, PYL_HW * 2, PYL1_H),
                      MARK_WHITE, metallic=0.4, roughness=0.3, bevel=0.005)
        c1 = self.box("beat_8086", (M1_X, 0.0, LOW_TOP + PYL1_H + CAP_H / 2),
                      (CAP_HW * 2, CAP_HW * 2, CAP_H),
                      MARK_WHITE, metallic=0.2, roughness=0.22,
                      emission=style.WHITE, es=0.0, bevel=0.008)
        p2 = self.box("beat_14900_pylon", (M2_X, 0.0, HIGH_TOP + PYL2_H / 2),
                      (PYL2_HW * 2, PYL2_HW * 2, PYL2_H),
                      MARK_PURPLE, metallic=0.0, roughness=0.30, bevel=0.006,
                      emission=style.PURPLE, es=0.25)
        c2 = self.box("beat_14900", (M2_X, 0.0, HIGH_TOP + PYL2_H + CAP_H / 2),
                      (CAP_HW * 2.4, CAP_HW * 2.4, CAP_H),
                      MARK_PURPLE, metallic=0.0, roughness=0.22,
                      emission=style.PURPLE, es=0.0, bevel=0.008)

        self.attach(rig, low, riser, high, curb,
                    p1, c1, p2, c2, *legs)

        # ================= 动作 =================
        title = self.caption("提频这条路早就走到头了", name="title",
                             px=640, py=self.PY_TITLE, ink=52,
                             emission=style.WHITE, emission_strength=0.45)
        self.pop(title, f_title, 20, 0.86)
        self.breathe(title, until=end, amount=0.015, period=38)

        # 低台：从台阶处向 -x 长出来（1978 那段路）
        self.grow_x(low, f_title + 6, f_title + 46, edge_x=LOW_X1, sign=-1.0)
        # 节拍柱 8086
        self.grow(p1, f_title + 34, 18)
        self.grow(c1, f_title + 40, 16)

        # 台阶立面「长高」
        self.grow_up(riser, f_axis, f_axis + 22)
        # 高架道从立面向 +x 长出来
        self.grow_x(high, f_axis + 18, f_axis + 58, edge_x=HIGH_X0, sign=1.0)
        # 支腿逐根长出来
        for i, leg in enumerate(legs):
            self.grow(leg, f_axis + 20 + i * 5, 14)
        # 节拍柱 14900K
        self.grow(p2, f_axis + 62, 18)
        self.grow(c2, f_axis + 68, 16)
        # 尽头挡块
        self.grow(curb, f_axis + 76, 18)

        # ---- 脉冲：8086 每 6 帧（≈5 Hz），14900K 每 2 帧（15 Hz）----
        k1 = [(f_axis + 30, 0.0)]
        f = f_axis + 30
        while f + 6 <= f_cmp:
            k1 += [(f + 3, 0.85), (f + 6, 0.0)]
            f += 6
        self.emis(c1, k1)

        k2 = [(f_axis + 68, 0.0)]
        f = f_axis + 68
        while f + 2 <= f_cmp:
            k2 += [(f + 1, 0.30), (f + 2, 0.0)]
            f += 2
        # S23 同框：停在紫峰值 —— 靠「闪得密」而不是「闪得亮」区分
        k2 += [(f_cmp, 0.30), (end, 0.30)]
        self.emis(c2, k2)

        # ---- 两个频率数字 + 年代 ----
        t_old = self.caption("5 MHz", name="freq_old", px=self.PX_M1,
                             py=self.PY_FREQ_1, ink=62 * LATIN_K,
                             emission=style.WHITE, emission_strength=0.55)
        self.grow(t_old, f_old, 16)
        t_new = self.caption("6.0 GHz", name="freq_new", px=self.PX_M2,
                             py=self.PY_FREQ_2, ink=62 * LATIN_K,
                             emission=style.WHITE, emission_strength=0.55)
        self.grow(t_new, f_new, 16)

        e_old = self.caption("8086 · 1978", name="era_old", px=self.PX_M1,
                             py=self.PY_ERA_1, ink=34 * LATIN_K,
                             color=style.DIM, emission=style.DIM,
                             emission_strength=0.6)
        self.grow(e_old, f_old + 10, 16)
        e_new = self.caption("i9-14900K · 2023", name="era_new", px=self.PX_M2,
                             py=self.PY_ERA_2, ink=34 * LATIN_K,
                             color=style.DIM, emission=style.DIM,
                             emission_strength=0.6)
        self.grow(e_new, f_new + 10, 16)

        # ---- × 1,200（S23 落定）----
        ratio = self.caption("× 1,200", name="ratio", px=640, py=self.PY_RATIO,
                             ink=78 * LATIN_K, color=MARK_PURPLE,
                             emission=style.PURPLE, emission_strength=0.20)
        self.grow(ratio, f_cmp + 30, 18)
        self.breathe(ratio, until=end, amount=0.015, period=38)

        # ---- 持续动作（周期 ≤40 帧，否则 motion_check 判真静）----
        self.breathe(c1, until=end, amount=0.05, period=34)
        self.breathe(c2, until=end, amount=0.05, period=34)
        self.breathe(high, until=end, amount=0.008, period=38)
        self.breathe(low, until=end, amount=0.008, period=38)


if __name__ == "__main__":
    OB06().render()
