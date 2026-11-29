"""OB08  分支预测：猜与倒带（V2 真 3D）

分镜：f3676-4072（397 帧）。OB07 传送带的连续叙事 —— 同一条带子
走到岔路口。机位/带轴/材质配方全部沿用 scenes/OB07.py。

S27 3676  麻烦出在岔路口。
S28 3724  程序里到处是 if，走到一半才知道该往哪边走。
S29 3849  等弄清楚再走，整条线就得停。
S30 3939  于是核里有个部件先猜一条路，接着往下做。

要素：
  · 岔路口 = 主带末端分成**一条继续上坡的主路 + 一条向右下岔开的支路**：
    上轨偏 10°、抬升 15°（继续往前），下轨偏 −50°、下降 12°（拐向另一处）。
    走向一上一下、末端各有一根落地支撑柱（一高一矮）→ 无需箭头也读得出
    「两条路不一样」；箭头尖作为第二重线索压在轨面上。
  · 带面沿带轴每 0.30 一条刻度条 —— S29「整条线就得停」时方块停住位移，
    「刻度不再从方块下划过」是这句台词的可观察证据（运动里可见）。
  · 预测器：紫立方体（base=(0.16,0.08,0.50) + metallic=0 + es≤0.30）
    立在岔口前的带面上，立柱落带面。
  · 4 个半成品方块沿上轨推进；S29 起位移停住（breathe 不停）。
  · 问号：caption 广告牌（可读符号，不跟物体移动）。

⚠ 俯仰符号：Blender 里 euler ry = −θ 才让局部 +X 抬起（实测 +θ 是压低），
  所以 `branch_box` 的旋转取 −pitch，与 `branch_at` 的 +sin(pitch)·t 抬升一致。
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

# ---- 传送带几何（与 OB07 完全一致）----
BELT_A = (-1.690, -0.517)                  # 近端（带轴坐标 t=0）
BELT_B = (2.576, 0.506)                    # 远端（带轴坐标 t=L）
BELT_Z = 0.56                              # 带面高
BELT_LEN = math.dist(BELT_A, BELT_B)
BELT_U = ((BELT_B[0] - BELT_A[0]) / BELT_LEN,
          (BELT_B[1] - BELT_A[1]) / BELT_LEN)
BELT_N = (-BELT_U[1], BELT_U[0])           # 法线（右手）
BELT_ANGLE = math.degrees(math.atan2(BELT_U[1], BELT_U[0]))

HALF_W = 0.38                              # 带半宽
DECK_T = 0.12                              # 带面板厚
RAIL_T = 0.06                              # 侧栏厚
RAIL_H = 0.11                              # 侧栏高

BLK = 0.34                                 # 方块边长（间距 0.44 > 0.34：4 块各自分离）

BELT_TOP = (0.26, 0.27, 0.31, 1.0)         # 带面（机加工深灰）
BELT_SIDE = (0.17, 0.18, 0.22, 1.0)        # 侧板
FRAME = (0.44, 0.46, 0.51, 1.0)            # 立柱
# 三点光下的紫件配方：深紫基色 + metallic=0 + es≤0.30（见 CONTRACT_V2 §7）
BLK_PURPLE = (0.16, 0.08, 0.50, 1.0)

# ---- 岔路口（主带末端）----
FORK_T = 2.78                              # 分叉点（主带轴坐标）
UP_ANG, UP_PITCH, UP_LEN = 14.0, 10.0, 1.62   # 继续往前、明显上坡
DN_ANG, DN_PITCH, DN_LEN = -48.0, -22.0, 1.25  # 拐向右下、一路落到近地面
BR_HW = 0.26                               # 分支轨半宽


def belt_at(t, off=0.0, z=BELT_Z):
    """带轴坐标 → 世界坐标。t 沿带，off 横跨带，z 是高度。"""
    return (BELT_A[0] + BELT_U[0] * t + BELT_N[0] * off,
            BELT_A[1] + BELT_U[1] * t + BELT_N[1] * off, z)


def branch_at(t, ang=UP_ANG, pitch=UP_PITCH, off=0.0, h=0.0):
    """分支轨局部坐标 → 世界坐标。

    t=0 在岔口的带面上；沿 ang 偏角在水平面内张开、按 pitch 度抬升
    （负值=下沉）。h 是相对该点轨面的额外抬高（方块用 BLK/2 抬到轨面）。
    """
    base = belt_at(FORK_T, 0.0, BELT_Z)
    theta = math.radians(BELT_ANGLE + ang)
    u = (math.cos(theta), math.sin(theta))
    n = (-u[1], u[0])
    dz = math.sin(math.radians(pitch)) * t
    return (base[0] + u[0] * t + n[0] * off,
            base[1] + u[1] * t + n[1] * off, base[2] + dz + h)


class OB08(TimedScene):
    span = ["S27", "S28", "S29", "S30"]

    PY_TITLE = 118
    # 问号落点：右上空处（上轨箭头终点在 ~(1064,138)，不重叠）
    PX_Q, PY_Q = 1205, 152

    def setup(self):
        super().setup()
        self.stage(size=34.0, color=(0.024, 0.024, 0.028, 1.0), roughness=0.92)
        self.rgb_lights(key=680, fill=100, rim=220)
        self.camera_34(pitch_deg=22.0, yaw_deg=13.0, dist=7.0,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.0)
        fwd = self.proj()._fwd
        self.face_ang = math.atan2(fwd[0], -fwd[1])

    # ---------- 薄封装（照抄 OB07） ----------
    def key(self, ob, frames_vals):
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def grow(self, ob, f0, dur=16, s=1.0):
        return self.enter(ob, f0, dur, final=s)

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

    def belt_box(self, name, t, off, z, along, across, thick, color,
                 metallic=0.0, roughness=0.45, emission=None, es=0.0,
                 bevel=0.0, parent=None):
        loc = belt_at(t, off, z)
        ob = self.box(name, loc, (along, across, thick), color,
                      metallic=metallic, roughness=roughness,
                      emission=emission, es=es, bevel=bevel)
        ob.rotation_euler = (0.0, 0.0, math.radians(BELT_ANGLE))
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def branch_box(self, name, t, off, z, along, across, thick, color,
                   ang=UP_ANG, pitch=UP_PITCH, metallic=0.0, roughness=0.45,
                   emission=None, es=0.0, bevel=0.0, parent=None):
        """分支轨上的盒子：z 是**相对该点轨面**的偏移。

        欧拉 XYZ = Rz@Ry@Rx：先绕 y 俯仰（取 −pitch 让局部 +X 抬起，
        与 branch_at 的 +sin(pitch)·t 一致），再绕 z 对齐轨道走向。
        """
        loc = branch_at(t, ang, pitch, off, h=z)
        ob = self.box(name, loc, (along, across, thick), color,
                      metallic=metallic, roughness=roughness,
                      emission=emission, es=es, bevel=bevel)
        ob.rotation_euler = (0.0, -math.radians(pitch),
                             math.radians(BELT_ANGLE + ang))
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob


    def flat_arrow(self, sink, prefix, tip_t, ang, pitch, color,
                   shaft=0.50, barb=0.22, barb_deg=30.0, h=0.005):
        """在分支轨面上刷一支贴面箭头（箭尖落在 tip_t 处）。

        ⚠ 斜须不能用 `off` 横移定位（那样会跑到箭杆侧外、悬成两根白棍）。
          正确做法：斜须**锚在箭尖世界坐标**，沿自己做标出的方向往后缩。
        """
        tip_xy = branch_at(tip_t, ang, pitch)
        # 箭杆：从箭尖往后 shaft 长
        sink.append(self.box(prefix + "_arrow_shaft",
                             branch_at(tip_t - shaft / 2.0, ang, pitch, 0.0, h),
                             (shaft, 0.052, 0.012), color,
                             metallic=0.15, roughness=0.40))
        sink[-1].rotation_euler = (0.0, -math.radians(pitch),
                                   math.radians(BELT_ANGLE + ang))
        for sgn in (+1.0, -1.0):
            barb_ang = ang - sgn * barb_deg
            # 斜须中心 = 箭尖后退半根、沿斜须方向
            theta = math.radians(BELT_ANGLE + barb_ang)
            dx, dy = math.cos(theta) * barb / 2.0, math.sin(theta) * barb / 2.0
            sink.append(self.box(
                prefix + ("_arrow_barb_a" if sgn > 0 else "_arrow_barb_b"),
                (tip_xy[0] - dx, tip_xy[1] - dy, tip_xy[2] + h),
                (barb, 0.052, 0.012), color, metallic=0.15, roughness=0.40))
            sink[-1].rotation_euler = (0.0, -math.radians(pitch),
                                       math.radians(BELT_ANGLE + barb_ang))
    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f27, f28, f29, f30 = F("S27"), F("S28"), F("S29"), F("S30")
        end = tl.end_of("S30")

        rig = self.rig("ob08_rig", px=640, py=430, yaw_deg=0.0)
        rig.location = (0.0, 0.0, 0.0)

        # ================= 主带（OB07 同款） =================
        deck = self.belt_box("belt_deck", BELT_LEN / 2, 0.0, BELT_Z - DECK_T / 2,
                              BELT_LEN, HALF_W * 2, DECK_T, BELT_TOP,
                              metallic=0.5, roughness=0.34, bevel=0.010)
        rail_n = self.belt_box("belt_rail_near", BELT_LEN / 2, -HALF_W - RAIL_T / 2,
                                BELT_Z + RAIL_H / 2 - DECK_T,
                                BELT_LEN, RAIL_T, RAIL_H + DECK_T, BELT_SIDE,
                                metallic=0.6, roughness=0.36, bevel=0.006)
        rail_f = self.belt_box("belt_rail_far", BELT_LEN / 2, HALF_W + RAIL_T / 2,
                               BELT_Z + RAIL_H / 2 - DECK_T,
                               BELT_LEN, RAIL_T, RAIL_H + DECK_T, BELT_SIDE,
                               metallic=0.6, roughness=0.36, bevel=0.006)
        self.attach(rig, deck, rail_n, rail_f)

        # 带面刻度条：沿带轴每 0.30 一条细横杠（传送带的通用视觉语汇）。
        tick_obs = []
        for i, tt in enumerate(0.25 + 0.30 * k for k in range(9)):
            tick_obs.append(self.belt_box(
                f"tick{i}", tt, 0.0, BELT_Z + 0.004,
                0.030, HALF_W * 2 - 0.05, 0.008, (0.40, 0.41, 0.46, 1.0),
                metallic=0.35, roughness=0.42, bevel=0.0))
        self.attach(rig, *tick_obs)

        # 主带落地支腿（OB07 里门架就是支撑；这里没有门架，补支腿）
        LEG_XY = (0.30, 1.15, 2.00)
        for i, t in enumerate(LEG_XY):
            for side, so in (("n", -HALF_W + 0.06), ("f", HALF_W - 0.06)):
                self.attach(rig, self.belt_box(
                    f"leg{i}_{side}", t, so, (BELT_Z - DECK_T) / 2,
                    0.075, 0.075, BELT_Z - DECK_T, (0.19, 0.20, 0.24, 1.0),
                    metallic=0.7, roughness=0.38, bevel=0.005))

        # ================= 岔路口：一上一下两条实体轨 =================
        UP_DECK = (0.34, 0.35, 0.40, 1.0)      # 上轨面：亮一档（被猜中的路）
        DN_DECK = (0.155, 0.165, 0.205, 1.0)   # 下轨面：暗一档
        DN_SIDE = (0.10, 0.105, 0.135, 1.0)
        ARROW = (0.70, 0.72, 0.78, 1.0)
        fork_parts = []
        for tag, ang, pitch, ln in (("up", UP_ANG, UP_PITCH, UP_LEN),
                                    ("dn", DN_ANG, DN_PITCH, DN_LEN)):
            bright = tag == "up"
            deck_c = UP_DECK if bright else DN_DECK
            side_c = BELT_SIDE if bright else DN_SIDE
            fork_parts.append(self.branch_box(
                f"br_{tag}_deck", ln / 2, 0.0, -DECK_T / 2,
                ln, BR_HW * 2, DECK_T, deck_c, ang=ang, pitch=pitch,
                metallic=0.5 if bright else 0.3,
                roughness=0.34 if bright else 0.42, bevel=0.010))
            for side, so in (("n", -BR_HW - RAIL_T / 2),
                             ("f", BR_HW + RAIL_T / 2)):
                fork_parts.append(self.branch_box(
                    f"br_{tag}_rail_{side}", ln / 2, so, RAIL_H / 2,
                    ln, RAIL_T, RAIL_H, side_c, ang=ang, pitch=pitch,
                    metallic=0.6 if bright else 0.4,
                    roughness=0.36, bevel=0.006))
            # 落地支撑柱：柱高 = 该点轨面离地高度（上轨柱高、下轨柱矮）
            for tt in (ln * 0.38, ln * 0.92):
                p_xy = branch_at(tt, ang, pitch)
                hpost = p_xy[2]
                pk = self.box(f"br_{tag}_post_{tt:.2f}",
                              (p_xy[0], p_xy[1], hpost / 2),
                              (0.060, 0.060, hpost), (0.19, 0.20, 0.24, 1.0),
                              metallic=0.7, roughness=0.38, bevel=0.004)
                pk.rotation_euler = (0.0, 0.0, math.radians(BELT_ANGLE + ang))
                fork_parts.append(pk)
            # 轨末挡块（路有终点）
            fork_parts.append(self.branch_box(
                f"br_{tag}_curb", ln - 0.05, 0.0, 0.045,
                0.14, BR_HW * 2 + RAIL_T * 2, 0.09, side_c,
                ang=ang, pitch=pitch, metallic=0.5, roughness=0.36,
                bevel=0.006))
            # 轨面刷一支**贴面箭头**：箭杆 + 两根斜须，全部躺在轨面上（抬 5mm），
            # 从斜机位看就是路面上的指示标记。
            # ⚠ 两版都错过的点：斜须若用 `off` 沿「斜须自己的法线」偏移，
            #   位置会跑到箭杆侧面之外（实测渲成两根漂在空中的白棍）。
            #   斜须必须锚在**箭尖**世界坐标上，再沿自身方向往后缩半个长度。
            self.flat_arrow(fork_parts, f"br_{tag}", ln - 0.16,
                            ang, pitch, ARROW)
        self.attach(rig, *fork_parts)

        # 预测器：紫立方体立在岔口前（立柱落带面）。顶面压在 ~1.05
        # —— 抬到 1.25 时屏幕顶部会压住标题（实测 f4072 标题被紫块遮挡）。
        pred_post = self.belt_box("pred_post", FORK_T - 0.70, 0.0,
                                   BELT_Z + 0.17,
                                   0.075, 0.075, 0.34, FRAME,
                                   metallic=0.45, roughness=0.35, bevel=0.005)
        pred = self.belt_box("predictor", FORK_T - 0.70, 0.0, BELT_Z + 0.34 + 0.15,
                              0.46, 0.46, 0.46, BLK_PURPLE,
                              metallic=0.0, roughness=0.30,
                              emission=style.PURPLE, es=0.25, bevel=0.012)
        self.attach(rig, pred_post, pred)

        # 问号（可读符号，caption 广告牌）
        qmark = self.caption("?", name="qmark", px=self.PX_Q, py=self.PY_Q,
                             ink=96, emission=style.PURPLE,
                             emission_strength=0.55)

        # ================= 4 个半成品方块（沿上轨推进） =================
        # t 步长 0.28 → 屏上相隔约 100px，4 块各自立得清。
        T_STOP = tuple(0.24 + 0.44 * k for k in range(4))
        blocks = []
        for k, ts in enumerate(T_STOP):
            blk = self.branch_box(f"blk{k}", ts, 0.0, BLK / 2,
                                   BLK, BLK, BLK, BLK_PURPLE,
                                   metallic=0.0, roughness=0.28,
                                   emission=style.PURPLE, es=0.22, bevel=0.010)
            self.attach(rig, blk)
            blocks.append(blk)

        # ================= 动作 =================
        title = self.caption("分支预测：先猜一条路", name="title",
                             px=560, py=self.PY_TITLE, ink=54,
                             emission=style.WHITE, emission_strength=0.45)
        self.grow(title, f27, 20, 0.86)
        self.breathe(title, until=end, amount=0.015, period=38)

        # ⚠ 带子**首帧就是完整的**：本镜头承接 OB07，带子已经走了 12 秒，
        #   再 grow-in 会让 f3676 只有一块浮空薄板（实测 f3690：带面成一条
        #   悬空长条、侧栏还没长出来）。只让岔路/预测器/方块入场。
        for ob in (deck, rail_n, rail_f, *tick_obs):
            b = self._base_scale(ob)
            self.key_at(ob, f27 - 8, scale=b)
        for i in range(len(LEG_XY)):
            for side in ("n", "f"):
                leg = self.scene.objects[f"leg{i}_{side}"]
                b = self._base_scale(leg)
                self.key_at(leg, f27 - 8, scale=b)

        # 分叉轨（S28 「到处是 if」时张开）
        for i, ob in enumerate(fork_parts):
            self.grow(ob, f28 - 12 + i * 2, 16, 1.0)

        # 预测器：S28 后段入场
        self.grow(pred_post, f28 + 40, 14, 1.0)
        self.grow(pred, f28 + 50, 16, 1.0)
        self.breathe(pred, until=end, amount=0.02, period=34)
        self.breathe(pred_post, until=end, amount=0.003, period=38)

        # 问号（S29 停线时出现）
        self.grow(qmark, f29 + 12, 14, 1.0)
        self.breathe(qmark, until=f30 + 30, amount=0.04, period=28)

        # 4 个方块沿上轨推进：S29「整条线就得停」起停住位移（刻度不再划过）
        stop_f = f29 + 4
        for k, blk in enumerate(blocks):
            f0 = f28 + 18 + k * 9
            base = self._base_scale(blk)
            p0 = branch_at(0.04, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p1 = branch_at(T_STOP[k], UP_ANG, UP_PITCH, 0.0, BLK / 2)
            self.key_at(blk, f0, location=p0, scale=(0.0,) * 3)
            self.key_at(blk, f0 + 10, location=p0, scale=base)
            arrive = max(f0 + 16, min(stop_f - k * 3, f0 + 56))
            self.key_at(blk, arrive, location=p1)
            self._set_tail(blk, self.to_scene_frame(arrive))
            self.emis(blk, [(f0 + 10, 0.12), (arrive, 0.26)])

        # S30「猜一条路」：预测器点亮，方块重新起步沿上轨走
        self.emis(pred, [(f28 + 50, 0.25), (f30, 0.25), (f30 + 14, 0.55),
                         (end - 4, 0.50)])
        for k, blk in enumerate(blocks):
            p1 = branch_at(T_STOP[k], UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p2 = branch_at(T_STOP[k] + 0.08, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            self.key_at(blk, f30 + 24, location=p1)
            self.key_at(blk, end - 6, location=p2)
            self._set_tail(blk, self.to_scene_frame(end - 6))
            self.emis(blk, [(f30 + 24, 0.26), (end - 6, 0.34)])

        # ================= 运镜（S30 缓推 1.08×） =================
        self.cam_push(f30, f30 + 36, 1.0, 1.08)

        # ================= 持续动作（breathe 不能停） =================
        for ob in (deck, rail_n, rail_f):
            self.breathe(ob, until=end, amount=0.006, period=38)
        for i, t in enumerate(LEG_XY):
            for side in ("n", "f"):
                leg = self.scene.objects[f"leg{i}_{side}"]
                self.breathe(leg, until=end, amount=0.004, period=38)
        for ob in tick_obs:
            self.breathe(ob, until=end, amount=0.004, period=32)
        for ob in fork_parts:
            self.breathe(ob, until=end, amount=0.005, period=36)
        for blk in blocks:
            self.breathe(blk, until=end, amount=0.02, period=34)


if __name__ == "__main__":
    OB08().render()
