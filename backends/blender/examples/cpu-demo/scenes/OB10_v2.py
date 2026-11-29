"""OB10  三层架子 + 一纳秒的尺度（V2 真 3D）

分镜：f4567-5163（597 帧）。
台词（以配音为准，分镜表 OB10 已按此重写）：
    S35 f4567 「芯片上有很大一块面积不是用来算的，是用来存的」
    S36 f4699 「核心手边有三层架子，越远越大，也越慢」
    S37 f4823 「最里层叫 L1 … 4 到 5 个周期」
    S38 f5011 「按 4 千兆赫折算约一纳秒，一纳秒里光只能走三十厘米」

V1 的病灶（实测，不是感觉）：V1 的 OB10 三个环是**正对相机的圆环线**、
核心是 0.1 厚度的薄板、没有任何地面 —— 于是画面就是一张同心圆示意图。

V2 的处方：
    ① **一切都立在地面上**：三层架子 = 撑在裸片上的三只**实体圆环**
       （torus，有环体厚度、有高光、有接地阴影），每层由细柱撑起、
       逐层抬高 —— 3/4 视角下自然成为透视椭圆，而不是屏幕上的圆；
    ② **核心是立在中心的塔**（六棱柱 + 紫色发光芯），不是贴脸卡片；
    ③ 「一纳秒 30 厘米」用**实体标尺 + 飞行的光点**演出来，不靠文字自证；
    ④ 3/4 机位（俯 24° + 偏 12°）+ 可见地面 + 三点光 + 景深。

画面语义：
    · 裸片（暗色大板）= 「芯片」
    · 板上三层架子 = 「很大一块面积…是用来存的」
    · 中央紫色塔 = 「用来算的」（小）
    · 三颗数据珠从 L1/L2/L3 依次跑向核心，**耗时 20 / 30 / 40 帧递增**
      —— 这是「越远越大，也越慢」唯一的可读证据（静态同心圆读不出快慢）

⚠ 两条实测踩过的坑（都在本文件里用注释标出）：
    1. **`cam_push()` 之后建 caption → 字幕全沉到地面以下**。
       `cam_push()` 把相机停在**末帧**位置（k=0.86 = 拉远），此时
       `caption()` 用末帧的相机算广告牌深度，越靠下的行落点越靠前、
       离地高度被地面夹住 → 画面下半部的标签**整个埋进地面**（实测
       lbl_ring_1 世界 z=−0.167、lbl_ring_2 z=−0.197，渲出来只有
       「L1 32 KB」一行，L2/L3 消失）。
       修法：**先建 caption（用末帧机位算出的位置），再调相机**——
       caption 是挂相机的广告牌，相机一动它跟着走，位置不变。
    2. **三点光 key=520 在这个尺度上不够**：地面读数 58-88（暗）、
       裸片顶面 110-125，整个画面发闷。OB02 的教训是「主角只有 2.6 单位宽
       时 900/120 会欠曝」——这里主体 3.3 单位宽、地面 30 单位，
       key 要 900 才有「金属有高光、地面有渐变」的层次。

⚠ 紫色纪律（三点光标定）：紫件压**基色**不压 strength。
   base=(0.20,0.12,0.55) + es=0.20 → B−R +62；主角用 (0.14,0.08,0.45) + es=0.15。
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
PURPLE = (0.20, 0.12, 0.55, 1.0)      # 主角紫（B−R +62 @ es=0.20）
PURPLE_HI = (0.14, 0.08, 0.45, 1.0)   # 更紫的核心（B−R +85 @ es=0.15）
SILICON = (0.038, 0.044, 0.056, 1.0)  # 裸片（暗硅）
PAD = (0.165, 0.175, 0.200, 1.0)      # 核心区底座
GRID = (0.105, 0.115, 0.135, 1.0)     # 裸片分区线
RING = (0.520, 0.550, 0.600, 1.0)     # 环体（亮金属 = 「存」）
POST = (0.250, 0.270, 0.305, 1.0)     # 立柱
RULE = (0.320, 0.340, 0.380, 1.0)     # 标尺杆
TICK = (0.720, 0.740, 0.780, 1.0)     # 刻度
TOWER = (0.120, 0.130, 0.155, 1.0)    # 塔身
# ---- 几何（世界单位）----
SLAB_W, SLAB_D, SLAB_T = 3.30, 2.70, 0.05
RING_R = (0.52, 0.82, 1.16)            # L1 / L2 / L3 半径
RING_T = (0.036, 0.040, 0.044)         # 环体粗细
RING_Z = (0.17, 0.33, 0.51)            # 环心高度（逐层抬高 = 架子）
POST_R = 0.018
TOWER_H, TOWER_R = 0.62, 0.17
RULE_Y = -1.52                          # 标尺所在地面 y（最靠近相机）
RULE_LEN = 3.90
ASSY_Y = 0.18                           # 装配体整体后移，给前景留出标尺带

# ---- 节拍（绝对帧）----
F_TITLE = 4567
F_RINGS = 4699            # S36 三层架子
F_L1 = 4823               # S37 取数
F_PERIOD = 4880           # 「4-5 周期」
F_SCALE = 5011            # S38 一纳秒
F_NS = 5061               # 「一纳秒」
F_CM = 5111               # 「30 厘米」
F_END = 5163


class OB10(TimedScene):
    span = ["S35", "S36", "S37", "S38"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        # key 900：主体 3.3 单位宽 + 30 单位地面，520 会让整个画面发闷
        self.rgb_lights(key=900, fill=110, rim=260)
        # 俯 24° + 偏 12°：侧面投影率 sin24=41%，两个面都看得见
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
        """**立在地面上的实体圆环**（Blender 的 torus 默认就在 XY 平面）。

        这是 V2 相对 V1 的关键差别：V1 的环是正对镜头的圆环线，
        V2 的环是有厚度、有高光、有接地阴影的实物。
        """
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
        """六棱柱（核心塔的塔身）。"""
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
        """从当前位置滑到 to（绝对帧 f0 起，dur 帧，缓出）。"""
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

        ⚠ **必须清掉 fade 之后的 scale 关键帧**：breathe() 会把 scale 曲线
           铺到它的 until，若 fade 的起点在 breathe 区间之内，不清的话
           物体会在淡出后被 breathe 的关键帧拉回满尺寸（画面上「退了又回来」）。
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
        """给材质的 Base Color / Emission Color 打关键帧。

        ⚠ Base Color / Emission Color 必须是 **RGBA 四元组**，传三元组会报
           「sequences of dimension 0 should contain 4 items」（实测）。
           这里统一补 alpha=1.0，调用方写 RGB 即可。
        """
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

        # ================= 裸片（大块暗板 = 「芯片」）=================
        # ⚠ 入场起点放在 F_TITLE **之前**（本镜第一帧就是 f4567，
        #   到那时 scale 必须已满，否则首帧空场）。
        slab = self.box("slab", (0.0, ASSY_Y, SLAB_T / 2),
                        (SLAB_W, SLAB_D, SLAB_T), SILICON,
                        roughness=0.55, bevel=0.012)
        self.enter(slab, F_TITLE - 92, 30)

        # 分区线：裸片上刻出的功能块边界（让顶面读成「一块硅」而不是一张纸）
        grid = []
        for i in range(4):
            gx = -1.24 + i * 0.83
            grid.append(self.box(f"grid_v_{i}", (gx, ASSY_Y, SLAB_T + 0.004),
                                 (0.015, SLAB_D - 0.14, 0.008), GRID))
        for i in range(3):
            gy = ASSY_Y - 0.84 + i * 0.84
            grid.append(self.box(f"grid_h_{i}", (0.0, gy, SLAB_T + 0.004),
                                 (SLAB_W - 0.14, 0.015, 0.008), GRID))
        for g in grid:
            self.enter(g, F_TITLE - 72, 26)
            self.breathe(g, until=F_END, amount=0.008, period=38)

        # ================= 核心（立在中心的塔）=================
        pad = self.box("pad", (0.0, ASSY_Y, SLAB_T + 0.010),
                       (0.86, 0.86, 0.020), PAD, roughness=0.40, bevel=0.006)
        tower = self.prism("tower", TOWER_R, TOWER_H,
                           (0.0, ASSY_Y, SLAB_T + 0.02 + TOWER_H / 2),
                           TOWER, metallic=0.45, roughness=0.35)
        core = self.prism("core", 0.118, 0.24,
                          (0.0, ASSY_Y, SLAB_T + 0.02 + TOWER_H - 0.11),
                          PURPLE, metallic=0.25, roughness=0.22,
                          emission=style.PURPLE, es=0.20)
        cap = self.prism("cap", 0.062, 0.070,
                         (0.0, ASSY_Y, SLAB_T + 0.02 + TOWER_H + 0.02),
                         PURPLE_HI, metallic=0.20, roughness=0.18,
                         emission=style.PURPLE, es=0.15)
        self.enter(pad, F_TITLE - 58, 24)
        self.enter(tower, F_TITLE - 54, 26)
        self.enter(core, F_TITLE - 42, 24)
        self.enter(cap, F_TITLE - 34, 22)
        self.breathe(tower, until=F_END, amount=0.012, period=38)
        self.breathe(core, until=F_END, amount=0.035, period=34)
        self.breathe(cap, until=F_END, amount=0.05, period=30)

        # ================= 三层架子（撑在裸片上的实体圆环）=================
        rings = []
        for i, (nm, r, t, z) in enumerate(zip(("l1_ring", "l2_ring", "l3_ring"),
                                              RING_R, RING_T, RING_Z)):
            ring = self.torus(nm, r, t, (0.0, ASSY_Y, z), RING,
                              metallic=0.40, roughness=0.28,
                              emission=style.WHITE, es=0.12)
            # 由内而外逐个入场（每层 16 帧）
            self.enter(ring, F_RINGS + i * 16, 16)
            self.breathe(ring, until=F_END, amount=0.010, period=38)
            rings.append(ring)
            # 四根立柱把环撑起来（层与层之间有高度差 = 「架子」）
            for k in range(4):
                a = math.radians(45.0 + 90.0 * k)
                px, py = r * math.cos(a), ASSY_Y + r * math.sin(a)
                h = z - t - SLAB_T
                p = self.cyl(f"{nm}_post_{k}", POST_R, h,
                             (px, py, SLAB_T + h / 2), POST,
                             metallic=0.45, roughness=0.32)
                self.enter(p, F_RINGS + i * 16 + 4, 14)
                self.breathe(p, until=F_END, amount=0.010, period=38)

        # ================= 数据珠：把「越远越大也越慢」演出来 =================
        # 三颗珠子分别从 L1/L2/L3 的环上跑向核心，耗时 20/30/40 帧。
        # 静态同心圆读不出「慢」，只有「同一个东西走不同距离用不同时长」
        # 才读得出来。三条路径用不同方位角，互不遮挡。
        bead_plan = (("bead_l1", 0, 232.0, 20), ("bead_l2", 1, 205.0, 30),
                     ("bead_l3", 2, 178.0, 40))
        for nm, idx, azi, dur in bead_plan:
            a = math.radians(azi)
            r0 = RING_R[idx] - RING_T[idx] - 0.04
            r1 = 0.24
            start = (r0 * math.cos(a), ASSY_Y + r0 * math.sin(a),
                     RING_Z[idx] + 0.06)
            end = (r1 * math.cos(a), ASSY_Y + r1 * math.sin(a), SLAB_T + 0.06)
            bead = self.box(nm, start, (0.098, 0.098, 0.098), PURPLE,
                            metallic=0.25, roughness=0.25, bevel=0.008,
                            emission=style.PURPLE, es=0.25)
            t0 = F_RINGS + 16 * (idx + 1)          # 环落定后出发
            self.enter(bead, t0 - 8, 12)
            self.slide(bead, end, t0, dur)
            # 抵达核心时被「吃掉」（缩到 0），核心同时闪一下
            fs = self.to_scene_frame(t0 + dur)
            self._set_scaled(bead, 1.0, fs, smooth=False)
            self._set_scaled(bead, 0.0, fs + 8)
            self.emis(bead, [(t0 - 8, 0.25), (t0 + dur, 0.55),
                             (t0 + dur + 8, 0.0)])
        self.emis(core, [(F_RINGS + 16, 0.20), (F_RINGS + 36, 0.34),
                         (F_RINGS + 66, 0.20), (F_RINGS + 106, 0.42),
                         (F_RINGS + 126, 0.20)])

        # ================= S37：数据块从 L1 环走到核心塔 =================
        a = math.radians(232.0)
        book_start = (0.42 * math.cos(a), ASSY_Y + 0.42 * math.sin(a),
                      RING_Z[0] + 0.06)
        book_end = (0.24 * math.cos(a), ASSY_Y + 0.24 * math.sin(a),
                    SLAB_T + 0.06)
        book = self.box("book", book_start, (0.145, 0.145, 0.145), PURPLE,
                        metallic=0.30, roughness=0.22, bevel=0.010,
                        emission=style.PURPLE, es=0.25)
        self.enter(book, F_L1 - 30, 18)
        self.slide(book, book_end, F_L1, 24)
        self.emis(rings[0], [(F_L1, 0.12), (F_L1 + 10, 0.95), (F_L1 + 34, 0.12)])
        self.emis(book, [(F_L1 - 30, 0.25), (F_L1 + 24, 0.55), (F_L1 + 40, 0.30)])
        self.breathe(book, until=F_SCALE - 16, amount=0.05, period=34)

        # ================= S38：30 厘米标尺 + 飞行的光点 =================
        # 标尺横躺在**前景**地面上（比架子更靠近相机 → 景深里更实、更大），
        # 30 厘米被画成一根真正能比出长度的杆，而不是一句数字。
        rule = self.box("ruler", (0.0, RULE_Y, 0.030),
                        (RULE_LEN, 0.19, 0.058), RULE,
                        metallic=0.45, roughness=0.35, bevel=0.008)
        self.enter(rule, F_SCALE, 22)

        n_tick = 11
        for i in range(n_tick):
            tx = -RULE_LEN / 2 + 0.18 + i * (RULE_LEN - 0.36) / (n_tick - 1)
            h = 0.17 if i % 5 == 0 else 0.10
            t = self.box(f"tick_{i}", (tx, RULE_Y, 0.058 + h / 2),
                         (0.028, 0.14, h), TICK, metallic=0.55, roughness=0.28)
            self.enter(t, F_SCALE + 4 + i * 2, 10)
            self.breathe(t, until=F_END, amount=0.03, period=38)

        for sx in (-1, 1):
            post = self.box(f"rpost_{'l' if sx < 0 else 'r'}",
                            (sx * (RULE_LEN / 2 - 0.05), RULE_Y, 0.165),
                            (0.080, 0.17, 0.33), TICK, metallic=0.55,
                            roughness=0.28)
            self.enter(post, F_SCALE + 2, 14)
            self.breathe(post, until=F_END, amount=0.025, period=38)

        # 光点：在标尺上飞过（= 一纳秒里光走完这 30 厘米）
        bpy.ops.mesh.primitive_uv_sphere_add(
            radius=0.090, location=(-RULE_LEN / 2 + 0.18, RULE_Y, 0.22))
        dot = bpy.context.active_object
        dot.name = "light_dot"
        dot.data.name = "light_dot"
        dot.data.materials.append(
            style.principled("light_dot_mat", style.WHITE, 0.3, 0.0,
                             style.WHITE, 1.6))
        bpy.ops.object.shade_smooth()
        dot["vc_base_scale"] = (1.0, 1.0, 1.0)
        self.enter(dot, F_SCALE + 30, 14)
        self.slide(dot, (RULE_LEN / 2 - 0.18, RULE_Y, 0.22), F_SCALE + 34, 40)
        self.emis(dot, [(F_SCALE + 30, 0.6), (F_SCALE + 40, 1.6),
                        (F_SCALE + 74, 1.6), (F_SCALE + 90, 0.9)])
        self.breathe(dot, until=F_END, amount=0.07, period=32)

        # ================= 文字（全部 caption，屏幕像素定位）=================
        # ⚠ **caption 必须在建完之后才调 cam_push**——见文件头「坑 1」。
        title = self.caption("很大一块面积是用来存的", name="title",
                             px=640, py=150, ink=70, emission=style.WHITE,
                             emission_strength=0.45)
        self.enter(title, F_TITLE - 26, 26)
        self.breathe(title, until=F_SCALE - 20, amount=0.014, period=38)
        self.fade(title, F_SCALE - 18, 14)

        # 右侧一列：三层架子的容量（同心环的层级只能靠有序列表读出来）
        head = self.caption("由内到外", name="lbl_head", px=1004, py=258,
                            ink=30, color=style.DIM, align_x="LEFT")
        self.enter(head, F_RINGS + 48, 16)
        self.breathe(head, until=F_SCALE - 16, amount=0.012, period=38)
        self.fade(head, F_SCALE - 16, 14)

        for i, (txt, row) in enumerate((("L1  32 KB", 308), ("L2  1 MB", 356),
                                        ("L3  32 MB", 404))):
            lb = self.caption(txt, name=f"lbl_ring_{i}", px=1004, py=row,
                              ink=36, align_x="LEFT")
            self.enter(lb, F_RINGS + 60 + i * 12, 16)
            self.breathe(lb, until=F_SCALE - 16, amount=0.014, period=38)
            self.fade(lb, F_SCALE - 16, 14)

        # 「4-5 周期」：L1 的取数延迟
        per = self.caption("4-5 周期", name="lbl_period", px=248, py=250,
                           ink=52, color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.22)
        self.enter(per, F_PERIOD, 18)
        self.breathe(per, until=F_SCALE - 16, amount=0.020, period=38)
        self.fade(per, F_SCALE - 16, 14)

        # 「一纳秒」/「30 厘米」：跟着配音出现（S38.c2 / S38.c4）
        lab_ns = self.caption("一纳秒", name="lbl_ns", px=424, py=232,
                               ink=54, color=style.PURPLE, emission=style.PURPLE,
                               emission_strength=0.22)
        self.enter(lab_ns, F_NS, 18)
        self.breathe(lab_ns, until=F_END, amount=0.020, period=38)

        lab_cm = self.caption("30 厘米", name="lbl_cm", px=868, py=232,
                               ink=54, color=style.WHITE, emission=style.WHITE,
                               emission_strength=0.45)
        self.enter(lab_cm, F_CM, 18)
        self.breathe(lab_cm, until=F_END, amount=0.020, period=38)

        # ---- 运镜（放在最后）：f5011 起拉远以容纳标尺 ----
        self.cam_push(F_SCALE, F_SCALE + 40, 1.0, 0.86)

        # 三层环整体压暗（f5011 起）——「存」让位给「尺度」
        for ring in rings:
            self.tint(ring, base_keys=(
                (F_SCALE - 1, RING),
                (F_SCALE + 16, (0.085, 0.092, 0.105)),
            ))
            self.emis(ring, [(F_SCALE - 1, 0.12), (F_SCALE + 16, 0.02)])
        self.emis(core, [(F_SCALE - 1, 0.20), (F_SCALE + 20, 0.10)])
        self.emis(cap, [(F_SCALE - 1, 0.15), (F_SCALE + 20, 0.08)])
        self.fade(book, F_SCALE - 16, 14)


if __name__ == "__main__":
    OB10().render()
