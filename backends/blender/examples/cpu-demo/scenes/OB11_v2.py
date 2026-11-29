"""OB11  L2 的代价 + L3 的容量（V2 真 3D）

分镜：f5194-5633（440 帧）。
台词（以配音为准）：
    S39 f5194 「往外一层叫 L2，Zen 5 的官方口径是至少 14 个周期」
    S40 f5347 「是 L1 的三倍」
    S41 f5393 「再往外是 L3，八个核心共享 32 MB」
    S42 f5519 「按每个汉字四个字节算，装得下约八百万个汉字」

V2 的构图语言（与 OB10 同一套，保证承接）：
    ① 承接 OB10 的三层实体圆环（同一组几何常量）：**L1 已暗、L2/L3 亮着**
       立在裸片上；L2/L3 被点亮时用**紫色脉冲**（环体本身不自发光，
       否则金属环会被烧成一条纯白带子、读不出体积）；
    ② **八个小方块围在 L3 环外** = 「八个核心共享 L3」；
    ③ **八个实体小方块逐块落进 L3 环内** = 八百万字（每块 = 一百万字），
       观众数得出来，所以是「实体块」不是数字；
    ④ 右侧一列有序列表标容量/延迟（同心环的层级只能靠有序列表读出来）。

⚠ 三条实测踩过的坑（都在本文件里用注释标出）：
    1. **承接镜头首帧必须满尺寸**。本镜第一帧就是 f5194（承 OB10 的画面），
       若对承接元素用 `enter()` 入场，首帧就是空的 / 半尺寸的。
       承接元素**不做入场**，只 `breathe()`（breathe 会在起始帧写 scale=1.0）。
    2. **环体不要自发光**。金属环 + 白光已经够亮，加 es 会烧成纯白带子。
    3. **cam_push 必须在建 caption 之前调**（cam_push 把相机停在末帧位；
       caption() 要用**末帧**的机位算广告牌深度，否则按旧机位算出的深度
       在相机压低后会让文字沉到地面以下、被地板横向切掉）。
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

# ---- 配色 ----
PURPLE = (0.20, 0.12, 0.55, 1.0)
PURPLE_HI = (0.14, 0.08, 0.45, 1.0)
SILICON = (0.026, 0.030, 0.038, 1.0)
PAD = (0.165, 0.175, 0.200, 1.0)
GRID = (0.105, 0.115, 0.135, 1.0)
RING = (0.330, 0.350, 0.390, 1.0)
RING_DIM = (0.135, 0.145, 0.165, 1.0)
POST = (0.250, 0.270, 0.305, 1.0)
TOWER = (0.175, 0.188, 0.215, 1.0)
HANZI = (0.620, 0.640, 0.680, 1.0)

# ---- 几何（与 OB10 同一套常量，保证承接）----
SLAB_W, SLAB_D, SLAB_T = 3.30, 2.70, 0.05
RING_R = (0.52, 0.82, 1.16)
RING_T = (0.036, 0.040, 0.044)
RING_Z = (0.17, 0.33, 0.51)
POST_R = 0.018
TOWER_H, TOWER_R = 0.62, 0.17
# ⚠ 装配体整体**左移 0.85**：右侧要放一列容量/延迟标签，而 caption 是
#   挂在相机上的广告牌（深度 = 焦平面），裸片的近角会挡在它前面
#   （实测 f5420：裸片近角在 col 850-996，「≥14 周期」被切掉前半，
#   只剩「14 周期」）。左移后裸片右缘在 col≈904，标签栏从 col 1010 起。
ASSY_X = -0.85
ASSY_Y = 0.18

# ---- 节拍（绝对帧）----
F_L2 = 5194          # S39 往外一层叫 L2
F_PERIOD = 5292     # S39.c3 至少 14 个周期
F_TRIPLE = 5347     # S40 是 L1 的三倍
F_L3 = 5393         # S41 再往外是 L3
F_CORES = 5447      # S41.c2 八个核心
F_SHARE = 5473      # S41.c3 共享 32 MB
F_HANZI = 5519      # S42 装得下
F_BIG = 5596        # S42.c4 约八百万个汉字
F_END = 5633

class OB11(TimedScene):
    span = ["S39", "S40", "S41", "S42"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        # key 620：900 会把裸片顶面打到 200+（实测整片发白、层次全丢）
        self.rgb_lights(key=620, fill=90, rim=180)
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=6.8,
                       target=(0.0, 0.0, 0.28), focal=38.0, dof_fstop=3.2)

    # ---------- 薄封装 ----------
    def key(self, ob, frames_vals):
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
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

    def torus(self, name, major, minor, loc, color, metallic=0.35, roughness=0.30,
              emission=None, es=0.0, parent=None):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=major, minor_radius=minor,
            major_segments=96, minor_segments=12, location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic,
                             emission, es))
        bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = (1.0, 1.0, 1.0)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def cyl(self, name, radius, depth, loc, color, metallic=0.0, roughness=0.4,
            emission=None, es=0.0, vertices=24, parent=None):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=vertices, radius=radius, depth=depth, location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic,
                             emission, es))
        bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = (1.0, 1.0, 1.0)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def prism(self, name, radius, depth, loc, color, metallic=0.0, roughness=0.4,
              emission=None, es=0.0, parent=None):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=6, radius=radius, depth=depth, location=loc,
            rotation=(0.0, 0.0, math.radians(30.0)))
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic,
                             emission, es))
        ob["vc_base_scale"] = (1.0, 1.0, 1.0)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def slide(self, ob, to, f0, dur):
        fs = self.to_scene_frame(f0)
        ob.location = tuple(ob.location)
        ob.keyframe_insert(data_path="location", frame=fs)
        ob.location = tuple(to)
        ob.keyframe_insert(data_path="location", frame=fs + dur)
        self._smooth(ob, "location", fs + dur)
        self._set_tail(ob, fs + dur)
        return ob

    def fade(self, ob, f0, dur=14):
        """缩放到 0（退场）。走 `_set_scaled`，不毁非等比比例。

        ⚠ **必须清掉 fade 之后的 scale 关键帧**：`breathe()` 会把 scale 曲线
           铺到它的 until（本镜是 F_END），若不清，物体在 fade 结束后
           会被 breathe 的关键帧拉回满尺寸 —— 画面上就是「退场后又冒出来」
           （实测 OB11：三层环在 f5519 淡出，f5596 又整整齐齐地站在原地，
           把「800 万字」大字压在环上）。
        """
        # ⚠ **同一物体只能 fade 一次**：第二次 fade 会在更晚的帧再写一个
        #   scale=1.0 的关键帧，把已经淡出的物体「拉回来」（实测 OB11 的
        #   lbl_triple：f5399 已缩到 0，f5507 又被拉回 1.0 → 画面上文字
        #   缩成 9% 大小的一团糊在左上角）。
        if ob.name in self._faded:
            return ob
        self._faded.add(ob.name)
        fs = self.to_scene_frame(f0)
        self._set_scaled(ob, 1.0, fs, smooth=False)
        self._set_scaled(ob, 0.0, fs + dur)
        self._drop_keys_after(ob, "scale", fs + dur)
        self._set_tail(ob, fs + dur)
        return ob

    def tint(self, ob, base_keys=(), emis_color_keys=()):
        mat = ob.data.materials[0]
        bsdf = style._bsdf(mat)
        ek = "Emission Color" if "Emission Color" in bsdf.inputs else "Emission"

        def _rgba(c):
            return tuple(c) if len(c) == 4 else (c[0], c[1], c[2], 1.0)

        for f, col in base_keys:
            bsdf.inputs["Base Color"].default_value = _rgba(col)
            bsdf.inputs["Base Color"].keyframe_insert(
                data_path="default_value", frame=self.to_scene_frame(f))
        for f, col in emis_color_keys:
            bsdf.inputs[ek].default_value = _rgba(col)
            bsdf.inputs[ek].keyframe_insert(
                data_path="default_value", frame=self.to_scene_frame(f))
        return ob

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        self._faded = set()

        self.cam_push(F_L2, F_L2 + 40, 1.0, 1.08)

        # ================= 承接 OB10：裸片 + 核心塔（首帧即满尺寸）=========
        # ⚠ 承接镜头不做入场 —— 本镜第一帧就是 f5194，
        #   入场动画会让首帧出现「半成品」。只 breathe（breathe 起始帧写 1.0）。
        slab = self.box("slab", (ASSY_X, ASSY_Y, SLAB_T / 2),
                        (SLAB_W, SLAB_D, SLAB_T), SILICON,
                        roughness=0.55, bevel=0.012)
        self.breathe(slab, until=F_END, amount=0.008, period=38)

        grid = []
        for i in range(4):
            gx = -1.24 + i * 0.83
            grid.append(self.box(f"grid_v_{i}", (ASSY_X + gx, ASSY_Y, SLAB_T + 0.004),
                                 (0.015, SLAB_D - 0.14, 0.008), GRID))
        for i in range(3):
            gy = ASSY_Y - 0.84 + i * 0.84
            grid.append(self.box(f"grid_h_{i}", (ASSY_X, gy, SLAB_T + 0.004),
                                 (SLAB_W - 0.14, 0.015, 0.008), GRID))
        for g in grid:
            self.breathe(g, until=F_END, amount=0.008, period=38)

        pad = self.box("pad", (ASSY_X, ASSY_Y, SLAB_T + 0.010),
                       (0.86, 0.86, 0.020), PAD, roughness=0.40, bevel=0.006)
        tower = self.prism("tower", TOWER_R, TOWER_H,
                           (ASSY_X, ASSY_Y, SLAB_T + 0.02 + TOWER_H / 2),
                           TOWER, metallic=0.45, roughness=0.35)
        core = self.prism("core", 0.118, 0.24,
                          (ASSY_X, ASSY_Y, SLAB_T + 0.02 + TOWER_H - 0.11),
                          PURPLE, metallic=0.25, roughness=0.22,
                          emission=style.PURPLE, es=0.20)
        cap = self.prism("cap", 0.062, 0.070,
                         (ASSY_X, ASSY_Y, SLAB_T + 0.02 + TOWER_H + 0.02),
                         PURPLE_HI, metallic=0.20, roughness=0.18,
                         emission=style.PURPLE, es=0.15)
        self.breathe(pad, until=F_END, amount=0.008, period=38)
        self.breathe(tower, until=F_END, amount=0.012, period=38)
        self.breathe(core, until=F_END, amount=0.035, period=34)
        self.breathe(cap, until=F_END, amount=0.05, period=30)

        # ================= 三个环（L1 已暗，L2/L3 亮着等自己的节拍）=====
        rings = []
        posts = []
        for i, (nm, r, t, z) in enumerate(zip(("l1_ring", "l2_ring", "l3_ring"),
                                              RING_R, RING_T, RING_Z)):
            base_col = RING_DIM if i == 0 else RING
            # ⚠ 环体本身**不要自发光**：金属 + 白光已经够亮，加 es 会把环
            #   烧成一条纯白带子（实测 es=0.12 时 L2/L3 环全白、读不出体积）。
            #   「点亮」交给脉冲时的紫光（见下面的 tint/emis）。
            ring = self.torus(nm, r, t, (ASSY_X, ASSY_Y, z), base_col,
                              metallic=0.55, roughness=0.24)
            self.breathe(ring, until=F_END, amount=0.010, period=38)
            rings.append(ring)
            for k in range(4):
                a = math.radians(45.0 + 90.0 * k)
                px, py = ASSY_X + r * math.cos(a), ASSY_Y + r * math.sin(a)
                h = z - t - SLAB_T
                p = self.cyl(f"{nm}_post_{k}", POST_R, h,
                             (px, py, SLAB_T + h / 2), POST,
                             metallic=0.45, roughness=0.32)
                self.breathe(p, until=F_END, amount=0.010, period=38)
                posts.append(p)

        # f5194 L2 环脉冲（紫）——「往外一层叫 L2」
        self.emis(rings[1], [(F_L2 - 1, 0.0), (F_L2 + 12, 0.24),
                             (F_L2 + 44, 0.0)])
        self.tint(rings[1], base_keys=(
            (F_L2 - 1, RING), (F_L2 + 12, PURPLE), (F_L2 + 44, RING),
        ))

        # f5347「是 L1 的三倍」：L1 与 L2 各闪一次做对照
        self.emis(rings[0], [(F_TRIPLE - 1, 0.0), (F_TRIPLE + 8, 0.20),
                             (F_TRIPLE + 26, 0.0)])
        self.emis(rings[1], [(F_TRIPLE - 1, 0.0), (F_TRIPLE + 8, 0.24),
                             (F_TRIPLE + 26, 0.0)])

        # f5393 L3 环脉冲
        self.emis(rings[2], [(F_L3 - 1, 0.0), (F_L3 + 12, 0.26),
                             (F_L3 + 54, 0.0)])
        self.tint(rings[2], base_keys=(
            (F_L3 - 1, RING), (F_L3 + 12, PURPLE), (F_L3 + 54, RING),
        ))

        # ================= 八个核心（围在 L3 环外 = 共享）=================
        core_blocks = []
        for i in range(8):
            a = math.radians(22.5 + 45.0 * i)
            r = RING_R[2] + RING_T[2] + 0.15
            cb = self.box(f"core_blk_{i}",
                          (ASSY_X + r * math.cos(a), ASSY_Y + r * math.sin(a), SLAB_T + 0.05),
                          (0.135, 0.135, 0.135), PURPLE,
                          metallic=0.30, roughness=0.24, bevel=0.008,
                          emission=style.PURPLE, es=0.20)
            self.enter(cb, F_CORES + i * 5, 12)
            self.emis(cb, [(F_CORES + i * 5, 0.0), (F_CORES + i * 5 + 10, 0.50)])
            self.breathe(cb, until=F_END, amount=0.045, period=32)
            core_blocks.append(cb)

        # ================= 八百万字：八块实体方块从 L3 环落到地面 =================
        # 每块 = 一百万字；八块 = 八百万。观众数得出来，所以是「实体块」不是数字。
        # 落点：一字排开在**地面**上（y=-1.30），既不挡大数字（广告牌在焦平面，
        # 更近的物体会挡住它），也读得出「八块」。
        hanzi = []
        for i in range(8):
            a = math.radians(22.5 + 45.0 * i)
            r = RING_R[2] - RING_T[2] - 0.12
            cb = self.box(f"hanzi_{i}", (0.0, 0.0, 0.0),
                          (0.155, 0.155, 0.155), HANZI,
                          metallic=0.40, roughness=0.22, bevel=0.010,
                          emission=style.WHITE, es=0.10)
            start = (ASSY_X + r * 1.55 * math.cos(a), ASSY_Y + r * 1.55 * math.sin(a),
                     RING_Z[2] + 0.66)
            cb.location = start
            t0 = F_HANZI + i * 6
            self.enter(cb, t0, 6)
            # 先落到环内的位置（两段位移 = 「掉出来再排好」）
            self.slide(cb, (ASSY_X + r * math.cos(a), ASSY_Y + r * math.sin(a),
                            RING_Z[2] + 0.04), t0, 6)
            # 再滑到地面那一行（观众数得出来 = 八块 = 八百万字）
            tx = ASSY_X - 0.98 + i * 0.28
            self.slide(cb, (tx, -1.30, 0.055), F_HANZI + 30 + i * 3, 8)
            self.emis(cb, [(t0, 0.0), (t0 + 6, 0.38), (t0 + 16, 0.10)])
            self.breathe(cb, until=F_END, amount=0.035, period=32)
            hanzi.append(cb)

        # ================= 文字 =================
        title = self.caption("往外一层：L2 与 L3", name="title",
                             px=640, py=150, ink=70, emission=style.WHITE,
                             emission_strength=0.45)
        self.enter(title, F_L2 - 26, 26)
        self.breathe(title, until=F_BIG - 16, amount=0.014, period=38)
        self.fade(title, F_BIG - 14, 14)

        # 右侧一列：容量 + 延迟（同心环的层级只能靠有序列表读出来）
        head = self.caption("由内到外", name="lbl_head", px=1010, py=246,
                            ink=30, color=style.DIM, align_x="LEFT")
        self.enter(head, F_L2 - 4, 16)
        self.breathe(head, until=F_BIG - 16, amount=0.012, period=38)
        self.fade(head, F_BIG - 16, 14)

        # L1 已暗（承接 OB10 末态）
        lb1 = self.caption("L1  32 KB", name="lbl_ring_0", px=1010, py=292,
                           ink=36, color=style.DIM, align_x="LEFT")
        self.enter(lb1, F_L2 - 4, 16)
        self.breathe(lb1, until=F_BIG - 16, amount=0.014, period=38)
        self.fade(lb1, F_BIG - 16, 14)

        # L2：容量 + 延迟（两个标签上下排开）
        lb2 = self.caption("L2  1 MB", name="lbl_ring_1", px=1010, py=336,
                           ink=36, align_x="LEFT")
        self.enter(lb2, F_L2 - 4, 16)
        self.breathe(lb2, until=F_BIG - 16, amount=0.014, period=38)
        self.fade(lb2, F_BIG - 16, 14)

        per = self.caption("≥14 周期", name="lbl_period", px=1010, py=380,
                           ink=40, color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.22)
        self.enter(per, F_PERIOD, 18)
        self.breathe(per, until=F_BIG - 16, amount=0.020, period=38)
        self.fade(per, F_BIG - 16, 14)

        # 「是 L1 的三倍」：紫色强调（放左侧空白区）
        tri = self.caption("L1 的三倍", name="lbl_triple", px=210, py=246,
                           ink=54, color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.22)
        self.enter(tri, F_TRIPLE, 18)
        self.breathe(tri, until=F_L3 - 8, amount=0.020, period=38)
        self.fade(tri, F_L3 - 8, 14)

        # L3：容量 + 八核共享
        lb3 = self.caption("L3  32 MB", name="lbl_ring_2", px=1010, py=430,
                           ink=36, align_x="LEFT")
        self.enter(lb3, F_L3 + 10, 16)
        self.breathe(lb3, until=F_BIG - 16, amount=0.014, period=38)
        self.fade(lb3, F_BIG - 16, 14)

        share = self.caption("8 核共享", name="lbl_share", px=1010, py=474,
                             ink=32, color=style.DIM, align_x="LEFT")
        self.enter(share, F_SHARE, 16)
        self.breathe(share, until=F_BIG - 16, amount=0.014, period=38)
        self.fade(share, F_BIG - 16, 14)

        # ================= S42：800 万字 =================
        # 大数字进场时把结构图淡出（这一段讲的是量的类比，不是结构）。
        # ⚠ 结构图（裸片 + 环 + 塔）必须**淡出干净**：caption 是挂在相机上的
        #   广告牌（深度=焦平面），裸片会挡在它前面（实测 f5620：
        #   「800 万字」被裸片近角切掉下半、「32 MB ÷ 4 字节/汉字」被切掉上半）。
        for ob in (rings[0], rings[1], rings[2], lb1, lb2, lb3, per, tri,
                   share, head, tower, core, cap, pad, slab):
            self.fade(ob, F_HANZI - 12, 14)
        for g in grid:
            self.fade(g, F_HANZI - 12, 14)
        for pst in posts:
            self.fade(pst, F_HANZI - 12, 14)
        for cb in core_blocks:
            self.fade(cb, F_HANZI - 12, 14)

        big = self.caption("800 万字", name="big_words", px=640, py=210,
                           ink=style.INK_TITLE, color=style.WHITE,
                           emission=style.PURPLE, emission_strength=0.25)
        self.enter(big, F_BIG, 20)
        self.breathe(big, until=F_END, amount=0.014, period=38)

        note = self.caption("32 MB ÷ 4 字节/汉字", name="note_bytes",
                            px=640, py=318, ink=style.INK_SMALL,
                            color=style.PURPLE, emission=style.PURPLE,
                            emission_strength=0.20)
        self.enter(note, F_BIG + 10, 16)
        self.breathe(note, until=F_END, amount=0.020, period=38)

        # ---- 运镜（最后调）：轻推近，配合「越往外越大」----


if __name__ == "__main__":
    OB11().render()
