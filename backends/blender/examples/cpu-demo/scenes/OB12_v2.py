"""OB12  为什么分层 + 64 字节一行（V2 真 3D）

分镜：f5664-5977（314 帧）。
台词（以配音为准）：
    S43 f5664 「为什么要分这么多层？」→ f5719 「因为主存太远了」
    S44 f5768 「而且核不是按字节取的，一次搬整整 64 字节」
         f5832 「一次搬」→ f5850 「整整 64 字节」
    S45 f5902 「要了这一字节，隔壁很可能也要」

V2 的构图语言：
    ① **深度差 = 远**：L3 环在**近端**（画面右下、离相机近），
       DRAM 机柜阵列在**远端**（画面左上、离相机远、被景深糊掉）。
       「主存太远」是这张画面的全部论点，必须一眼看出远近；
    ② DRAM 是**一排真实的机柜**（每台有门缝、有指示灯、有厚度），
       不是一块灰色板；
    ③ cache line = **8 个并排的实体方块**整体从 DRAM 搬到 L3 环里
       （40 帧，慢 = 「一次搬整整 64 字节」的重量）；
    ④ 「隔壁也要」= 相邻两格变紫 + 预取器小方块亮起。

⚠ 实测踩过的坑（沿用 OB10 / OB11 的结论）：
    1. **cam_push 必须在全部 caption 建完之后调**（否则下半屏标签埋进地面）。
    2. **fade 必须幂等 + 清掉之后的 scale 关键帧**（否则淡出的物体又冒出来）。
    3. **caption 是挂在相机上的广告牌**（深度=焦平面），会被更近的 3D 物体
       挡住 —— 右侧标签栏必须留在 3D 物体的横向范围之外。
    4. 三点光下 key=620 合适；900 会把表面打到 200+ 层次全丢。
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
CABINET = (0.115, 0.125, 0.148, 1.0)   # DRAM 机柜
CAB_DOOR = (0.165, 0.178, 0.205, 1.0)  # 机柜门
CAB_LED = (0.55, 0.60, 0.68, 1.0)      # 指示灯
RACK = (0.300, 0.320, 0.360, 1.0)      # L3 环
LINE = (0.640, 0.660, 0.700, 1.0)      # cache line 方块
CABLE = (0.230, 0.245, 0.275, 1.0)    # 地面上的长连线

# ---- 几何（世界单位）----
RING_R, RING_T, RING_Z = 0.92, 0.044, 0.42
RING_X, RING_Y = 1.15, -0.70           # L3 环在近端
POST_R = 0.020
DRAM_X, DRAM_Y = -1.25, 3.70          # DRAM 机柜在远端
DRAM_N = 5                             # 机柜台数
# ⚠ 高 1.55 时机柜顶落 row 17（越上界 73 行）→ 降到 0.95（顶行 ~98）
DRAM_W, DRAM_D, DRAM_H = 0.52, 0.46, 0.95
LINE_N = 8                             # cache line = 8 格
CELL = 0.175
CELL_GAP = 0.035

# ---- 节拍（绝对帧）----
F_TITLE = 5664
F_FAR = 5719            # S43.c3 因为主存太远了
F_BYTES = 5768         # S44 不是按字节取的
F_BIG = 5832            # S44.c3 一次搬
F_MOVE = 5850           # S44.c4 整整 64 字节
F_NEXT = 5902           # S45 隔壁很可能也要
F_END = 5977


class OB12(TimedScene):
    span = ["S43", "S44", "S45"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        self.rgb_lights(key=620, fill=90, rim=180)
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=6.8,
                       target=(0.0, 0.4, 0.28), focal=38.0, dof_fstop=2.6)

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
              parent=None):
        bpy.ops.mesh.primitive_torus_add(
            major_radius=major, minor_radius=minor,
            major_segments=96, minor_segments=12, location=loc)
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic))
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
        """缩放到 0（退场）。⚠ 幂等 + 清掉之后的 scale 关键帧。"""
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

        # ================= 近端：L3 环 =================
        ring = self.torus("l3r", RING_R, RING_T, (RING_X, RING_Y, RING_Z),
                          RACK, metallic=0.55, roughness=0.24)
        self.breathe(ring, until=F_END, amount=0.010, period=38)
        for k in range(4):
            a = math.radians(45.0 + 90.0 * k)
            px, py = RING_X + RING_R * math.cos(a), RING_Y + RING_R * math.sin(a)
            h = RING_Z - RING_T
            p = self.cyl(f"l3r_post_{k}", POST_R, h, (px, py, h / 2),
                         (0.230, 0.245, 0.275, 1.0), metallic=0.45, roughness=0.32)
            self.breathe(p, until=F_END, amount=0.010, period=38)

        # 环心的核心块（近端一点景深参照）
        core = self.cyl("core", 0.20, 0.44, (RING_X, RING_Y, 0.24),
                        PURPLE, metallic=0.25, roughness=0.22,
                        emission=style.PURPLE, es=0.20, vertices=6)
        self.breathe(core, until=F_END, amount=0.035, period=32)

        # ================= 远端：DRAM 机柜阵列 =================
        # 一排 5 台机柜，每台有柜体 + 门缝 + 指示灯条 —— 远端被景深糊掉，
        # 但仍看得出「那里有一大片东西」。
        cabinets = []
        for i in range(DRAM_N):
            cx = DRAM_X + (i - (DRAM_N - 1) / 2) * (DRAM_W + 0.06)
            cab = self.box(f"cab_{i}", (cx, DRAM_Y, DRAM_H / 2),
                           (DRAM_W, DRAM_D, DRAM_H), CABINET,
                           metallic=0.35, roughness=0.45, bevel=0.012)
            door = self.box(f"cabd_{i}", (cx, DRAM_Y - DRAM_D / 2 - 0.012,
                                          DRAM_H / 2),
                            (DRAM_W - 0.07, 0.03, DRAM_H - 0.10), CAB_DOOR,
                            metallic=0.45, roughness=0.35, bevel=0.006)
            led = self.box(f"cabl_{i}", (cx, DRAM_Y - DRAM_D / 2 - 0.028,
                                         DRAM_H * 0.68),
                           (DRAM_W - 0.20, 0.012, 0.030), CAB_LED,
                           metallic=0.2, roughness=0.3, emission=style.WHITE,
                           es=0.25)
            for ob in (cab, door, led):
                self.breathe(ob, until=F_END, amount=0.008, period=38)
            cabinets.append((cab, door, led))

        # 地面上的长连线：把「远」画出来（DRAM 到 L3 环的一条地面轨道）
        cable = self.box("cable", ((DRAM_X + RING_X) / 2,
                                   (DRAM_Y + RING_Y) / 2, 0.012),
                         (0.085, abs(DRAM_Y - RING_Y) + 0.6, 0.024), CABLE,
                         metallic=0.4, roughness=0.4)
        self.enter(cable, F_FAR, 24)
        self.breathe(cable, until=F_END, amount=0.008, period=38)

        # ================= cache line：8 个并排实体方块 =================
        # 首帧就在 DRAM 那一端（这是缓存的既存物，不是等到那句话才出现）
        total_w = LINE_N * CELL + (LINE_N - 1) * CELL_GAP
        cells = []
        for i in range(LINE_N):
            ox = -total_w / 2 + CELL / 2 + i * (CELL + CELL_GAP)
            c = self.box(f"line_{i}", (DRAM_X + ox, DRAM_Y - 0.44, 0.09),
                         (CELL, CELL, CELL), LINE,
                         metallic=0.40, roughness=0.24, bevel=0.010,
                         emission=style.WHITE, es=0.10)
            self.breathe(c, until=F_MOVE, amount=0.02, period=38)
            cells.append(c)

        # ================= 文字 =================
        # ⚠ 标题 py=196：机柜阵列顶在 row≈40，占了 col 210-590；
        #   py=150 时标题墨迹（115-185）横穿机柜、读不清（实测 f5860）。
        # ⚠ 机柜阵列占 col 210-590 / row 122-272，标题原来锚 px=760 但宽 480px
        #   → 左端伸到 520，压在机柜上（实测 f5820 标题与机柜重叠）。
        #   改锚 px=900（宽 480 → 660-1140），完全落在右半空区。
        title = self.caption("为什么要分这么多层？", name="title",
                             px=900, py=124, ink=60, emission=style.WHITE,
                             emission_strength=0.45)
        self.enter(title, F_TITLE - 26, 26)
        self.breathe(title, until=F_END, amount=0.014, period=38)

        lab_dram = self.caption("主存 DRAM", name="lbl_dram", px=228, py=300,
                                ink=40, color=style.WHITE,
                                emission=style.WHITE, emission_strength=0.45)
        self.enter(lab_dram, F_FAR + 16, 18)
        self.breathe(lab_dram, until=F_END, amount=0.016, period=38)

        lab_l3 = self.caption("L3", name="lbl_l3", px=1096, py=402,
                              ink=44, align_x="LEFT")
        self.enter(lab_l3, F_FAR + 16, 18)
        self.breathe(lab_l3, until=F_END, amount=0.016, period=38)

        big = self.caption("64 B", name="big_64b", px=1096, py=478,
                           ink=64, color=style.WHITE,
                           emission=style.PURPLE, emission_strength=0.25)
        self.enter(big, F_BIG, 20)
        self.breathe(big, until=F_END, amount=0.016, period=38)

        lab_far = self.caption("太远了", name="lbl_far", px=228, py=348,
                               ink=40, color=style.PURPLE,
                               emission=style.PURPLE, emission_strength=0.22)
        self.enter(lab_far, F_FAR + 34, 18)
        self.breathe(lab_far, until=F_MOVE - 10, amount=0.018, period=38)
        self.fade(lab_far, F_MOVE - 10, 14)

        # ================= f5719：DRAM 被照亮一次 =================
        for cab, door, led in cabinets:
            self.emis(led, [(F_FAR - 1, 0.25), (F_FAR + 14, 1.30),
                            (F_FAR + 52, 0.25)])
        self.emis(ring, [(F_FAR - 1, 0.0), (F_FAR + 14, 0.22), (F_FAR + 52, 0.0)])

        # ================= f5850：8 格整体搬到 L3 环里 =================
        # 40 帧（慢 = 「一次搬整整 64 字节」的重量）
        # ⚠ 落在环**前方**的地面上（y = RING_Y - 1.02），不是环心：
        #   环心是空的、环有壁厚，格子在环心会被环的前沿挡住大半
        #   （实测 f5970：8 格里只看得见 2 格）。
        target_mid = (RING_X, RING_Y - 1.02, 0.055)
        for i, c in enumerate(cells):
            ox = -total_w / 2 + CELL / 2 + i * (CELL + CELL_GAP)
            # 目标：沿 x **拉开**成一行（8 格各自独立，不能叠成一条长条——
            # 实测 ox*0.62 缩放后行距小于格宽，8 格糊成一根白条）
            tgt = (target_mid[0] + ox * 1.15, target_mid[1], target_mid[2])
            self.slide(c, tgt, F_MOVE, 40)
            self.emis(c, [(F_MOVE - 1, 0.10), (F_MOVE + 40, 0.26)])
        self.emis(ring, [(F_MOVE + 30, 0.0), (F_MOVE + 44, 0.34),
                          (F_MOVE + 70, 0.0)])

        # ================= f5902：相邻两格高亮（隔壁也要）=================
        # 预取器小方块：猜到隔壁也要，先备料
        pref = self.box("prefetcher", (RING_X - 1.32, RING_Y - 0.95, 0.10),
                        (0.19, 0.19, 0.19), PURPLE, metallic=0.30,
                        roughness=0.24, bevel=0.008,
                        emission=style.PURPLE, es=0.20)
        self.enter(pref, F_NEXT - 26, 16)
        self.emis(pref, [(F_NEXT - 1, 0.20), (F_NEXT + 12, 0.34),
                         (F_NEXT + 40, 0.20)])
        self.breathe(pref, until=F_END, amount=0.05, period=32)

        lab_pref = self.caption("预取器", name="lbl_pref", px=560, py=592,
                                ink=36, color=style.PURPLE,
                                emission=style.PURPLE, emission_strength=0.22)
        self.enter(lab_pref, F_NEXT - 16, 16)
        self.breathe(lab_pref, until=F_END, amount=0.018, period=38)

        # 相邻两格变紫（Base Color 改色，白 emission 会削顶）
        for idx in (5, 6):
            self.tint(cells[idx],
                      base_keys=((F_NEXT - 1, LINE), (F_NEXT + 10, PURPLE)),
                      emis_color_keys=((F_NEXT - 1, style.WHITE),
                                       (F_NEXT + 10, style.PURPLE)))
            self.emis(cells[idx], [(F_NEXT - 1, 0.26), (F_NEXT + 10, 0.34)])
            self.breathe(cells[idx], until=F_END, amount=0.04, period=32)

        # ---- 运镜（最后调）：拉远以容纳前后深度差 ----
        self.cam_push(F_FAR, F_FAR + 40, 1.0, 0.88)


if __name__ == "__main__":
    OB12().render()
