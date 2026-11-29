"""OB09  猜错倒带 + Zen 4 吞吐（V2 真 3D）

分镜：f4103-4511（409 帧）。OB07/OB08 同一条流水线。
机位 / 带轴 / 岔路几何 / 材质配方与 scenes/OB08.py **逐参数一致**
（同一台带子、同一个岔路口）。

S31 4103  猜对了，一拍都没浪费。
S32 4180  猜错了，线上的半成品全部作废，从岔路口重来。
S33 4325  AMD 的 Zen 4 每个周期能译码四条指令。
S34 4445  传送带再宽，也怕等。

要素：
  · 4 个方块熄灭（emission 掉到 0）+ 4 个实体 ✕（两根交叉细柱**立于地面**，
    不是文本）。
  · 方块按世界坐标逆向回退：上轨 → 岔口 → 主带左端。
  · 新方块重新进入：重新点亮、再走一遍上轨。
  · `4 条 / 周期`：1/2/3 各只亮 3 帧（不可读），最终 4 停住（阴影深色
    的大字，紫字已是主角色之外的第二处，不用紫）。
  · `AMD Zen 4` 标签（紫，INK_TEXT 级，落在右上内容区）。
  · S34 最后一拍带子空转：方块停在挡块前，只剩 breathe。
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
BELT_N = (-BELT_U[1], BELT_U[0])
BELT_ANGLE = math.degrees(math.atan2(BELT_U[1], BELT_U[0]))

HALF_W = 0.38
DECK_T = 0.12
RAIL_T = 0.06
RAIL_H = 0.11

BLK = 0.34            # 方块边长（间距 0.44 > 0.34：4 块各自分离）

BELT_TOP = (0.26, 0.27, 0.31, 1.0)
BELT_SIDE = (0.17, 0.18, 0.22, 1.0)
FRAME = (0.44, 0.46, 0.51, 1.0)
# 三点光下的紫件配方：深紫基色 + metallic=0 + es≤0.30（见 CONTRACT_V2 §7）
BLK_PURPLE = (0.16, 0.08, 0.50, 1.0)
X_RED = (0.60, 0.10, 0.10, 1.0)            # ✕ 柱：暗红实体
X_EMIT = (1.0, 0.24, 0.18, 1.0)

# ---- 岔路口（与 OB08 逐参数一致）----
FORK_T = 2.78
UP_ANG, UP_PITCH, UP_LEN = 14.0, 10.0, 1.62
DN_ANG, DN_PITCH, DN_LEN = -48.0, -22.0, 1.25
BR_HW = 0.26


def belt_at(t, off=0.0, z=BELT_Z):
    """带轴坐标 → 世界坐标。t 沿带，off 横跨带，z 是高度。"""
    return (BELT_A[0] + BELT_U[0] * t + BELT_N[0] * off,
            BELT_A[1] + BELT_U[1] * t + BELT_N[1] * off, z)


def branch_at(t, ang=UP_ANG, pitch=UP_PITCH, off=0.0, h=0.0):
    """分支轨局部坐标 → 世界坐标（与 OB08 同一套换算）。"""
    base = belt_at(FORK_T, 0.0, BELT_Z)
    theta = math.radians(BELT_ANGLE + ang)
    u = (math.cos(theta), math.sin(theta))
    n = (-u[1], u[0])
    dz = math.sin(math.radians(pitch)) * t
    return (base[0] + u[0] * t + n[0] * off,
            base[1] + u[1] * t + n[1] * off, base[2] + dz + h)


class OB09(TimedScene):
    span = ["S31", "S32", "S33", "S34"]

    PY_TITLE = 118
    # Zen4 标签：右上内容区（上轨箭头终点 ~(1010,156) 之外）
    # 放左上空白区（右侧被上轨与方块占满，右对齐会把字切出画外，实测 f4511）
    # 标签要落在**带面上方的空场**：py 380 那一带是带面板（实测 f4511
    # 「4 条 / 周期」被带子切掉一半）。左上角 x<470 / y 150..300 没有几何。
    PX_ZEN, PY_ZEN = 150, 168

    def setup(self):
        super().setup()
        self.stage(size=34.0, color=(0.024, 0.024, 0.028, 1.0), roughness=0.92)
        self.rgb_lights(key=680, fill=100, rim=220)
        self.camera_34(pitch_deg=22.0, yaw_deg=13.0, dist=7.0,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.0)
        fwd = self.proj()._fwd
        self.face_ang = math.atan2(fwd[0], -fwd[1])

    # ---------- 薄封装（与 OB08 相同） ----------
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

    def fade_base(self, ob, keys):
        """给材质 Base Color 打关键帧（金属/灰化：熄灭后是暗灰实体，不是亮紫）。"""
        mat = ob.data.materials[0]
        for f_abs, col in keys:
            node = style._bsdf(mat)
            node.inputs["Base Color"].default_value = (col[0], col[1], col[2], 1.0)
            mat.node_tree.keyframe_insert(
                data_path='nodes["%s"].inputs["Base Color"].default_value'
                          % node.name, frame=self.to_scene_frame(f_abs))
        return ob

    def cross_x(self, name, cx, cy, h=0.62, t_=0.055):
        """实体 ✕：两根交叉细柱**立于地面**（bottom 在 z=0）。

        两根柱各绕 y 轴倾 ±44°，再绕 z 对齐带轴 —— 从斜机位看是一个
        立在地面上的红叉，不是贴屏的字符。
        """
        parts = []
        for k, tilt in ((0, 44.0), (1, -44.0)):
            ob = self.box(f"{name}_{k}", (cx, cy, h / 2),
                          (t_, t_, h), X_RED,
                          metallic=0.15, roughness=0.36,
                          emission=X_EMIT, es=0.55, bevel=0.004)
            ob.rotation_euler = (math.radians(tilt), 0.0,
                                 math.radians(BELT_ANGLE))
            parts.append(ob)
        return parts

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f31, f32, f33, f34 = F("S31"), F("S32"), F("S33"), F("S34")
        end = tl.end_of("S34")

        rig = self.rig("ob09_rig", px=640, py=430, yaw_deg=0.0)
        rig.location = (0.0, 0.0, 0.0)

        # ================= 主带（与 OB08 同款） =================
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

        tick_obs = []
        for i, tt in enumerate(0.25 + 0.30 * k for k in range(9)):
            tick_obs.append(self.belt_box(
                f"tick{i}", tt, 0.0, BELT_Z + 0.004,
                0.030, HALF_W * 2 - 0.05, 0.008, (0.40, 0.41, 0.46, 1.0),
                metallic=0.35, roughness=0.42, bevel=0.0))
        self.attach(rig, *tick_obs)

        LEG_XY = (0.30, 1.15, 2.00)
        for i, t in enumerate(LEG_XY):
            for side, so in (("n", -HALF_W + 0.06), ("f", HALF_W - 0.06)):
                self.attach(rig, self.belt_box(
                    f"leg{i}_{side}", t, so, (BELT_Z - DECK_T) / 2,
                    0.075, 0.075, BELT_Z - DECK_T, (0.19, 0.20, 0.24, 1.0),
                    metallic=0.7, roughness=0.38, bevel=0.005))

        # ================= 岔路口（与 OB08 逐参数一致） =================
        UP_DECK = (0.34, 0.35, 0.40, 1.0)
        DN_DECK = (0.155, 0.165, 0.205, 1.0)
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
            for tt in (ln * 0.38, ln * 0.92):
                p_xy = branch_at(tt, ang, pitch)
                hpost = p_xy[2]
                pk = self.box(f"br_{tag}_post_{tt:.2f}",
                              (p_xy[0], p_xy[1], hpost / 2),
                              (0.060, 0.060, hpost), (0.19, 0.20, 0.24, 1.0),
                              metallic=0.7, roughness=0.38, bevel=0.004)
                pk.rotation_euler = (0.0, 0.0, math.radians(BELT_ANGLE + ang))
                fork_parts.append(pk)
            fork_parts.append(self.branch_box(
                f"br_{tag}_curb", ln - 0.05, 0.0, 0.045,
                0.14, BR_HW * 2 + RAIL_T * 2, 0.09, side_c,
                ang=ang, pitch=pitch, metallic=0.5, roughness=0.36,
                bevel=0.006))
            self.flat_arrow(fork_parts, f"br_{tag}", ln - 0.16,
                            ang, pitch, ARROW)
        self.attach(rig, *fork_parts)

        # 预测器（与 OB08 同高，避免压标题）
        pred_post = self.belt_box("pred_post", FORK_T - 0.70, 0.0,
                                   BELT_Z + 0.17,
                                   0.075, 0.075, 0.34, FRAME,
                                   metallic=0.45, roughness=0.35, bevel=0.005)
        pred = self.belt_box("predictor", FORK_T - 0.70, 0.0, BELT_Z + 0.34 + 0.15,
                              0.46, 0.46, 0.46, BLK_PURPLE,
                              metallic=0.0, roughness=0.30,
                              emission=style.PURPLE, es=0.25, bevel=0.012)
        self.attach(rig, pred_post, pred)

        # ================= 4 个方块（S31 开局在上轨上） =================
        T_GO = tuple(0.44 + 0.44 * k for k in range(4))
        blocks = []
        for k, tg in enumerate(T_GO):
            blk = self.branch_box(f"blk{k}", tg, 0.0, BLK / 2,
                                   BLK, BLK, BLK, BLK_PURPLE,
                                   metallic=0.0, roughness=0.28,
                                   emission=style.PURPLE, es=0.26, bevel=0.010)
            self.attach(rig, blk)
            blocks.append(blk)

        # ================= 4 个实体 ✕（落地面，方块熄灭时出现） =================
        # ✕ 立在方块**作废时的地面上**（x/y 取方块所在点，z=0 落地）。
        xmarks = []
        for k, tg in enumerate(T_GO):
            # 立在主带**近侧地面的空处**（岔口前）：方块作废的位置下方、
            # 视线不被斜置的上轨挡住（挂在轨面上时实测被轨道遮住、看不见）。
            p = belt_at(1.52 + 0.30 * k, -0.66, 0.0)
            xm = self.cross_x(f"x{k}", p[0], p[1])
            for part in xm:
                self.attach(rig, part)
            xmarks.append(xm)

        # ================= 标题 / Zen4 标签 / 计数 =================
        title = self.caption("猜错了就倒带", name="title",
                             px=640, py=self.PY_TITLE, ink=54,
                             emission=style.WHITE, emission_strength=0.45)
        self.grow(title, f31, 20, 0.86)
        self.breathe(title, until=end, amount=0.015, period=38)

        zen = self.caption("AMD Zen 4", name="zen", align_x="LEFT",
                           px=self.PX_ZEN, py=self.PY_ZEN,
                           ink=style.INK_TEXT,
                           color=BLK_PURPLE, emission=style.PURPLE,
                           emission_strength=0.30)
        # 计数：大数字用白字（紫件全片只给主角，这里是结论不是主角）
        cnt = self.caption("4 条 / 周期", name="cnt", align_x="LEFT",
                           px=self.PX_ZEN, py=self.PY_ZEN + 112,
                           ink=style.INK_TEXT,
                           emission=style.WHITE, emission_strength=0.5)
        cnt1 = self.caption("1 条 / 周期", name="cnt1", align_x="LEFT",
                            px=self.PX_ZEN, py=self.PY_ZEN + 112,
                            ink=style.INK_TEXT,
                            emission=style.WHITE, emission_strength=0.5)
        cnt2 = self.caption("2 条 / 周期", name="cnt2", align_x="LEFT",
                            px=self.PX_ZEN, py=self.PY_ZEN + 112,
                            ink=style.INK_TEXT,
                            emission=style.WHITE, emission_strength=0.5)
        cnt3 = self.caption("3 条 / 周期", name="cnt3", align_x="LEFT",
                            px=self.PX_ZEN, py=self.PY_ZEN + 112,
                            ink=style.INK_TEXT,
                            emission=style.WHITE, emission_strength=0.5)

        # ================= 入场：首帧就是完整装配体（承接 OB08） =================
        # ⚠ 这里不能 grow-in：本镜头是 OB08 的连续叙事，机位/带子/岔路都已经
        #   在场；18 帧的缩放入场会让首帧（f4103）只有 1/3 长度（实测带子糊成
        #   三根细条、方块散在空处）。所以所有静态件首帧直接满尺寸，只保留
        #   后面的 breathe。
        for ob in (deck, rail_n, rail_f, pred, pred_post, *fork_parts,
                   *tick_obs):
            b = self._base_scale(ob)
            self.key_at(ob, f31 - 6, scale=b)
        for i in range(len(LEG_XY)):
            for side in ("n", "f"):
                leg = self.scene.objects[f"leg{i}_{side}"]
                b = self._base_scale(leg)
                self.key_at(leg, f31 - 6, scale=b)
        # ⚠ 承接 OB08：首帧（f4103）方块就该是全尺寸在轨上走 —— 06 帧的
        #   grow-in 会让首帧只有 15% 大小（实测紫件核心像素 248）。
        for k, blk in enumerate(blocks):
            base = self._base_scale(blk)
            self.key_at(blk, f31 - 6, scale=base)
            self._set_tail(blk, self.to_scene_frame(f31 - 6))

        # ✕ 与计数初始不可见（先快照 base_scale 再清零）
        for xm in xmarks:
            for part in xm:
                self.key_at(part, f31 - 6, scale=(0.0, 0.0, 0.0))
        for c in (zen, cnt, cnt1, cnt2, cnt3):
            self._base_scale(c)
            self.key_at(c, f31 - 6, scale=(0.0, 0.0, 0.0))

        # ================= S31：猜对了，方块平稳前进 =================
        for k, blk in enumerate(blocks):
            p0 = branch_at(T_GO[k], UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p1 = branch_at(T_GO[k] + 0.14, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            self.key_at(blk, f31 + 10, location=p0)
            self.key_at(blk, f32 - 8, location=p1)
            self._set_tail(blk, self.to_scene_frame(f32 - 8))
            self.emis(blk, [(f31, 0.26), (f32 - 8, 0.30)])

        # ================= S32：猜错了 — 熄灭 + ✕ + 倒带 =================
        flash_f = f32 + 8
        for k, blk in enumerate(blocks):
            self.emis(blk, [(f32 - 8, 0.30), (flash_f, 0.22), (flash_f + 8, 0.0)])
            # 熄灭 = 紫基色同步掉到暗灰（只压 emission 仍是亮紫，实测 f4245）
            self.fade_base(blk, [(flash_f, BLK_PURPLE),
                                 (flash_f + 8, (0.20, 0.20, 0.23))])

        # ✕ 弹出：每根柱错 4 帧长出（两根交叉 → 一个红叉）
        for xi, xm in enumerate(xmarks):
            for j, part in enumerate(xm):
                b = self._base_scale(part)
                f0 = flash_f + 4 + xi * 3 + j * 3
                self._base_scale(part)
                self.key_at(part, f0, scale=(0.0, 0.0, 0.0))
                self.key_at(part, f0 + 8, scale=b)
                self._set_tail(part, self.to_scene_frame(f0 + 8))

        # 逆向回退：上轨 → 岔口 → 主带左端（世界坐标，不是旋转）
        for k, blk in enumerate(blocks):
            p_bad = branch_at(T_GO[k] + 0.14, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p_fork = branch_at(0.0, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p_left = belt_at(0.16 + 0.40 * k, 0.0, BELT_Z + BLK / 2)
            self.key_at(blk, flash_f + 12, location=p_bad)
            self.key_at(blk, flash_f + 36, location=p_fork)
            self.key_at(blk, flash_f + 78, location=p_left)
            self._set_tail(blk, self.to_scene_frame(flash_f + 78))

        # ✕ 保留到回退完成（作废现场），随后淡出
        for xm in xmarks:
            for part in xm:
                b = self._base_scale(part)
                self.key_at(part, flash_f + 78, scale=b)
                self.key_at(part, flash_f + 90, scale=(0.0, 0.0, 0.0))
                self._set_tail(part, self.to_scene_frame(flash_f + 90))

        # 新方块重新进入：从主带左端重新点亮、再走上轨
        for k, blk in enumerate(blocks):
            p_left = belt_at(0.16 + 0.40 * k, 0.0, BELT_Z + BLK / 2)
            p_fork = branch_at(0.0, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p_new = branch_at(0.14 + 0.44 * k, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            re_f = flash_f + 82 + k * 5
            self.key_at(blk, re_f, location=p_left)
            self.key_at(blk, re_f + 26, location=p_fork)
            self.key_at(blk, re_f + 54, location=p_new)
            self._set_tail(blk, self.to_scene_frame(re_f + 54))
            self.emis(blk, [(re_f, 0.0), (re_f + 8, 0.20), (re_f + 54, 0.28)])
            self.fade_base(blk, [(re_f, (0.20, 0.20, 0.23)),
                                 (re_f + 8, BLK_PURPLE)])

        # ================= S33：Zen 4 吞吐 =================
        self.grow(zen, f33 + 4, 16, 1.0)
        self.breathe(zen, until=end, amount=0.02, period=36)

        # 计数：1/2/3 各只亮 3 帧（不可读），4 停住
        self.key_at(cnt1, f33 + 16, scale=(0.0, 0.0, 0.0))
        self.grow(cnt1, f33 + 17, 3, 1.0)
        self.key_at(cnt1, f33 + 23, scale=(0.0, 0.0, 0.0))
        self.key_at(cnt2, f33 + 23, scale=(0.0, 0.0, 0.0))
        self.grow(cnt2, f33 + 24, 3, 1.0)
        self.key_at(cnt2, f33 + 30, scale=(0.0, 0.0, 0.0))
        self.key_at(cnt3, f33 + 30, scale=(0.0, 0.0, 0.0))
        self.grow(cnt3, f33 + 31, 3, 1.0)
        self.key_at(cnt3, f33 + 37, scale=(0.0, 0.0, 0.0))
        self.grow(cnt, f33 + 37, 10, 1.0)
        self.breathe(cnt, until=end, amount=0.03, period=34)

        # S33：方块在轨上继续列队前进
        for k, blk in enumerate(blocks):
            p_new = branch_at(0.14 + 0.44 * k, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p_go = branch_at(0.34 + 0.44 * k, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            self.key_at(blk, f33 + 8, location=p_new)
            self.key_at(blk, f34 - 12, location=p_go)
            self._set_tail(blk, self.to_scene_frame(f34 - 12))
            self.emis(blk, [(f33 + 8, 0.28), (f34 - 12, 0.32)])

        # ================= S34：传送带再宽，也怕等 — 空转 =================
        for k, blk in enumerate(blocks):
            p_go = branch_at(0.34 + 0.44 * k, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            p_idle = branch_at(0.40 + 0.44 * k, UP_ANG, UP_PITCH, 0.0, BLK / 2)
            self.key_at(blk, f34, location=p_go)
            self.key_at(blk, min(end - 6, f34 + 26), location=p_idle)
            self._set_tail(blk, self.to_scene_frame(min(end - 6, f34 + 26)))
            self.emis(blk, [(f34, 0.32), (min(end - 6, f34 + 26), 0.26)])

        # ================= 运镜（S33 缓推 1.08×） =================
        self.cam_push(f33, f33 + 36, 1.0, 1.08)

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
        self.breathe(pred, until=end, amount=0.02, period=34)
        self.breathe(pred_post, until=end, amount=0.003, period=38)
        for blk in blocks:
            self.breathe(blk, until=end, amount=0.02, period=34)

    def flat_arrow(self, sink, prefix, tip_t, ang, pitch, color,
                   shaft=0.50, barb=0.22, barb_deg=30.0, h=0.005):
        """贴面箭头（与 OB08 同一实现）：斜须锚在箭尖、沿自身方向后退。"""
        tip_xy = branch_at(tip_t, ang, pitch)
        sink.append(self.box(prefix + "_arrow_shaft",
                             branch_at(tip_t - shaft / 2.0, ang, pitch, 0.0, h),
                             (shaft, 0.052, 0.012), color,
                             metallic=0.15, roughness=0.40))
        sink[-1].rotation_euler = (0.0, -math.radians(pitch),
                                   math.radians(BELT_ANGLE + ang))
        for sgn in (+1.0, -1.0):
            barb_ang = ang - sgn * barb_deg
            theta = math.radians(BELT_ANGLE + barb_ang)
            dx, dy = math.cos(theta) * barb / 2.0, math.sin(theta) * barb / 2.0
            sink.append(self.box(
                prefix + ("_arrow_barb_a" if sgn > 0 else "_arrow_barb_b"),
                (tip_xy[0] - dx, tip_xy[1] - dy, tip_xy[2] + h),
                (barb, 0.052, 0.012), color, metallic=0.15, roughness=0.40))
            sink[-1].rotation_euler = (0.0, -math.radians(pitch),
                                       math.radians(BELT_ANGLE + barb_ang))


if __name__ == "__main__":
    OB09().render()
