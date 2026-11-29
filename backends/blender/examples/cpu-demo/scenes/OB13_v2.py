"""OB13  乱序执行与按序提交（V2 真 3D）

分镜：f6008-6381（381 帧）。
台词（以配音为准）：
    S46 f6008 「更反直觉的是顺序。」
    S47 f6059 「核并不按你写的顺序做，彼此不依赖的指令它先做掉。」
    S48 f6179 「但对外交代结果，一定按原顺序盖章。」
    S49 f6284 「这套提前做、按序交的办法，也有代价。」

V2 的构图语言：
    ① 调度器 = **立在地面上的框架箱体**（四壁 + 底板，有壁厚、看得见内部），
       不是一根线框；
    ② 入队 5 块 → 走进箱体 → 从另一侧按 **3/5/1/2/4** 顺序滑出到出队区
       （出队顺序**必须非 1-5**，否则画面表现不出乱序）；
    ③ 邮戳 = **立起的圆柱印章**，按 **1→5** 顺序逐个盖下
       （这是「按序提交」的唯一视觉证据）；
    ④ 方块带编号（挂相机的广告牌，始终正对观众、不会被方块挡住）。

⚠ 实测踩过的坑（沿用 OB10/OB11/OB12 的结论）：
    1. **cam_push 必须在全部 caption 建完之后调**（否则下半屏标签埋进地面）。
    2. **fade 必须幂等 + 清掉之后的 scale 关键帧**（否则淡出的物体又冒出来）。
    3. **caption 是挂在相机上的广告牌**（深度=焦平面），会被更近的 3D 物体
       挡住 —— 标签栏必须留在 3D 物体的横向范围之外。
    4. Base Color / Emission Color 必须是 RGBA 四元组。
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
BLOCK = (0.620, 0.640, 0.680, 1.0)      # 指令方块
WALL = (0.230, 0.245, 0.280, 1.0)       # 箱壁
FLOOR = (0.140, 0.152, 0.178, 1.0)      # 箱底
SEAL = (0.520, 0.540, 0.590, 1.0)       # 印章
SEAL_PURPLE = (0.200, 0.120, 0.550, 1.0)
LANE = (0.075, 0.082, 0.098, 1.0)       # 车道地面标记

# ---- 几何（世界单位）----
SCH_X, SCH_Y = 0.0, 0.30                # 调度器箱体中心
SCH_W, SCH_D, SCH_H = 1.70, 1.40, 0.62   # 箱体外廓（低 = 读得见内部）
WALL_T = 0.075                          # 壁厚
BLK = 0.34                              # 方块边长
IN_X, OUT_X = -1.95, 1.95               # 入队 / 出队两列
BLK_Y = (-0.22, 0.28, 0.78, 1.28, 1.78)  # 5 块的 y 位（纵深错开 = 一条队列）
QUEUE_ORDER = (3, 5, 1, 2, 4)           # 出队顺序（非 1-5，分镜表硬要求）
SEAL_ORDER = (1, 2, 3, 4, 5)            # 盖章顺序（必须 1-5）

# ---- 节拍（绝对帧）----
F_TITLE = 6008
F_DEP = 6075          # S47.c2 你写的顺序做
F_INDEP = 6114        # S47.c3 彼此不依赖的指令
F_FIRST = 6145        # S47.c4 它先做掉
F_RESULT = 6179       # S48 但对外交代结果
F_STAMP = 6238        # S48.c3 原顺序盖章
F_COST = 6284         # S49 也有代价
F_END = 6381


class OB13(TimedScene):
    span = ["S46", "S47", "S48", "S49"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        self.rgb_lights(key=620, fill=90, rim=180)
        self.camera_34(pitch_deg=26.0, yaw_deg=14.0, dist=7.0,
                       target=(0.0, 0.30, 0.30), focal=38.0, dof_fstop=3.0)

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

    def cyl(self, name, radius, depth, loc, color, metallic=0.0, roughness=0.4,
            emission=None, es=0.0, vertices=32, parent=None):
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

    def mark_purple(self, ob, f_mark, dur=10):
        """把方块染成紫色（必须改 Base Color：白 emission 提高只会更白）。"""
        self.tint(ob, base_keys=((f_mark, BLOCK), (f_mark + dur, PURPLE)),
                  emis_color_keys=((f_mark, style.WHITE), (f_mark + dur, style.PURPLE)))

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        self._faded = set()

        # ================= 调度器：立在地面上的框架箱体 =================
        # 四壁 + 底板：能看见内部（V1 的线框读不出「器」）
        floor = self.box("sch_floor", (SCH_X, SCH_Y, 0.03),
                         (SCH_W, SCH_D, 0.06), FLOOR,
                         roughness=0.5, bevel=0.008)
        self.enter(floor, F_TITLE - 24, 24)
        self.breathe(floor, until=F_END, amount=0.008, period=38)

        walls = []
        wall_spec = (
            ("sch_wl", (SCH_X - SCH_W / 2 + WALL_T / 2, SCH_Y, SCH_H / 2),
             (WALL_T, SCH_D, SCH_H)),
            ("sch_wr", (SCH_X + SCH_W / 2 - WALL_T / 2, SCH_Y, SCH_H / 2),
             (WALL_T, SCH_D, SCH_H)),
            ("sch_wb", (SCH_X, SCH_Y + SCH_D / 2 - WALL_T / 2, SCH_H / 2),
             (SCH_W - 2 * WALL_T, WALL_T, SCH_H)),
            # ⚠ 前壁（靠相机那面）不建：建了就把箱内挡死（实测 f6008：
            #   箱体读成一个密封盒子，看不到内部的指令槽）。
            #   3/4 机位下开口朝右前，观众能看进去。
        )
        # 前壁换成半高护栏（0.22 高）：读得出「有个正面」，又不挡内部
        wall_spec = wall_spec + (
            ("sch_wf", (SCH_X, SCH_Y - SCH_D / 2 + WALL_T / 2, 0.11),
             (SCH_W - 2 * WALL_T, WALL_T, 0.22)),
        )
        for nm, loc, size in wall_spec:
            w = self.box(nm, loc, size, WALL, metallic=0.40, roughness=0.38,
                         bevel=0.008)
            self.enter(w, F_TITLE - 20, 24)
            self.breathe(w, until=F_END, amount=0.008, period=38)
            walls.append(w)

        # 箱内的三条指令槽（示意「里面在调度指令」）
        slots = []
        for i in range(3):
            s = self.box(f"sch_slot_{i}", (SCH_X - 0.12, SCH_Y - 0.30 + i * 0.34,
                                           0.05),
                         (0.95, 0.055, 0.022), LANE,
                         metallic=0.3, roughness=0.4)
            self.enter(s, F_TITLE - 12, 14)
            self.breathe(s, until=F_END, amount=0.02, period=38)
            slots.append(s)

        # ================= 入队 / 出队：地面车道标记 =================
        # 车道：三条横线（停止线），不是一整块板（板读成地毯）
        lanes = []
        for sx, nm in ((IN_X, "in"), (OUT_X, "out")):
            for k in range(3):
                ln = self.box(f"lane_{nm}_{k}", (sx, 0.02 + k * 0.80, 0.006),
                              (0.62, 0.055, 0.012), LANE,
                              metallic=0.20, roughness=0.60)
                self.enter(ln, F_TITLE - 18 + k * 4, 16)
                self.breathe(ln, until=F_END, amount=0.008, period=38)
                lanes.append(ln)

        # ================= 5 个编号方块 =================
        blocks = {}
        nums = {}
        for i, by in enumerate(BLK_Y, start=1):
            # ⚠ 与出队区同构：沿斜线排开（x 也错开）—— 全同 x 时
            #   3/4 视角下 5 块叠成一摞、编号被上面的块挡死（实测 f6008）。
            ix = IN_X + (i - 3) * 0.42
            blk = self.box(f"blk_{i}", (ix, by, 0.06 + BLK / 2),
                           (BLK, BLK, BLK), BLOCK,
                           metallic=0.40, roughness=0.24, bevel=0.010,
                           emission=style.WHITE, es=0.10)
            self.enter(blk, F_TITLE - 42 + i * 6, 16)
            self.breathe(blk, until=F_END, amount=0.02, period=38)
            blocks[i] = blk
            # 编号：**立在方块上的 3D 文字**，父级是方块 —— 方块走到哪，
            # 编号跟到哪。
            # ⚠ 文字必须**立起**（rotation x=90°）：Blender 的文字默认躺在
            #   XY 平面，斜机位下会压成一条线（common/projection.py 头注释）。
            # ⚠ 子物体继承父级 scale：blk.scale=0.26 会把 size 0.155 的字
            #   缩到 0.04（几乎看不见）—— 所以 size 要除以 BLK。
            # ⚠ 字号用「屏幕像素」定标：世界尺寸 = ink_px / (ppu * BLK)，
            #   ppu 取该深度处的像素/世界单位。
            # ⚠ 局部坐标会被**父级 scale 一起缩放**：blk.scale=BLK，
            #   所以「挪到前脸外 0.014」要写成 (BLK/2 + 0.014) / BLK，
            #   否则文字埋在方块体内（实测 f6360：一个编号都看不见）。
            num = self.text(str(i), name=f"num_{i}",
                            loc=(0.0, -(BLK / 2 + 0.016) / BLK, 0.02 / BLK),
                            size=0.42 / BLK, color=style.BLACK)
            num.rotation_euler = (math.pi / 2, 0.0, 0.0)
            num.parent = blk
            num.matrix_parent_inverse.identity()
            nums[i] = num

        # ================= 文字 =================
        title = self.caption("更反直觉的是顺序", name="title",
                             px=640, py=150, ink=70, emission=style.WHITE,
                             emission_strength=0.45)
        self.enter(title, F_TITLE - 26, 26)
        self.breathe(title, until=F_END, amount=0.014, period=38)

        lbl_sch = self.caption("调度器", name="lbl_sch", px=640, py=536,
                               ink=40, color=style.DIM)
        self.enter(lbl_sch, F_TITLE + 20, 16)
        self.breathe(lbl_sch, until=F_END, amount=0.016, period=38)

        lbl_in = self.caption("入队", name="lbl_in", px=196, py=200,
                              ink=38, color=style.DIM)
        self.enter(lbl_in, F_TITLE + 24, 16)
        self.breathe(lbl_in, until=F_END, amount=0.016, period=38)

        lbl_out = self.caption("出队", name="lbl_out", px=1084, py=232,
                                ink=38, color=style.DIM)
        self.enter(lbl_out, F_FIRST - 20, 16)
        self.breathe(lbl_out, until=F_END, amount=0.016, period=38)

        # ================= S47：进箱体 → 乱序出队 =================
        # 5 块依次走进箱体（进箱后停在槽位上）
        for i, by in enumerate(BLK_Y, start=1):
            blk = blocks[i]
            slot_y = SCH_Y - 0.40 + ((i - 1) % 3) * 0.42
            self.slide(blk, (SCH_X - 0.18, slot_y, 0.06 + BLK / 2),
                       F_DEP + (i - 1) * 6, 16)

        # 「彼此不依赖」：3、5 染成紫色
        for k in (3, 5):
            self.mark_purple(blocks[k], F_INDEP)

        # 「它先做掉」：3、5 先滑出到出队区（落在**到达顺序**的格位，
        # 不能滑回自己的编号位 —— 否则出队区永远 1-5-4-3-2，看不出乱序）
        for k, num in enumerate(QUEUE_ORDER[:2]):
            self._slide_out(blocks, nums, num, F_FIRST + k * 8)
        # 其余 1、2、4 陆续出队（时序仍是乱的）
        for k, num in enumerate(QUEUE_ORDER[2:]):
            self._slide_out(blocks, nums, num, F_FIRST + 16 + k * 8)

        # ================= S48：按 1→5 顺序盖章 =================
        # 印章 = 立起的圆柱，落点在出队区对应格位正上方
        seals = []
        for i, num in enumerate(SEAL_ORDER):
            slot = QUEUE_ORDER.index(num)
            sy = BLK_Y[slot]
            # ⚠ 印章必须**落到方块顶上**（z = 块顶 + 半个印章高），
            #   不能悬在箱体上方（实测 f6360：五个印章浮在半空像 UFO，
            #   读不出「盖下去」这个动作）。
            rest_z = 0.06 + BLK + 0.040
            seal = self.cyl(f"seal_{num}", 0.105, 0.075,
                            (OUT_X + (slot - 2) * 0.42, sy + (slot - 2) * 0.13 + 0.16,
                            rest_z + 0.55), SEAL,
                            metallic=0.55, roughness=0.30)
            fs = F_STAMP + i * 12
            self.enter(seal, fs, 10)
            self.slide(seal, (OUT_X + (slot - 2) * 0.42,
                           sy + (slot - 2) * 0.13 + 0.16, rest_z),
                       fs + 8, 10)
            self.emis(seal, [(fs, 0.0), (fs + 18, 0.30)])
            self.breathe(seal, until=F_END, amount=0.05, period=32)
            seals.append(seal)

        # 盖章顺序示意（两条并排的顺序文字：出队乱 / 盖章整）
        l_out = self.caption("出队  3 → 5 → 1 → 2 → 4", name="lbl_out_order",
                              px=170, py=484, ink=28, color=style.PURPLE,
                              emission=style.PURPLE, emission_strength=0.22)
        self.enter(l_out, F_FIRST + 4, 16)
        self.breathe(l_out, until=F_END, amount=0.012, period=38)

        l_seal = self.caption("盖章  1 → 2 → 3 → 4 → 5", name="lbl_seal_order",
                               px=1100, py=484, ink=28, color=style.WHITE,
                               emission=style.WHITE, emission_strength=0.45)
        self.enter(l_seal, F_STAMP + 16, 16)
        self.breathe(l_seal, until=F_END, amount=0.012, period=38)

        # ================= S49：也有代价（全部微微变紫）=================
        l_early = self.caption("提前做", name="lbl_early", px=236, py=548,
                                ink=42, color=style.WHITE,
                                emission=style.WHITE, emission_strength=0.45)
        self.enter(l_early, F_COST, 18)
        self.breathe(l_early, until=F_END, amount=0.018, period=38)

        l_order = self.caption("按序交", name="lbl_order", px=1064, py=548,
                                ink=42, color=style.PURPLE,
                                emission=style.PURPLE, emission_strength=0.22)
        self.enter(l_order, F_COST, 18)
        self.breathe(l_order, until=F_END, amount=0.018, period=38)

        # 「代价」= 印章与方块整体微微变紫（伏笔，不画 Spectre）
        for s in seals:
            self.tint(s, base_keys=((F_COST - 1, SEAL),
                                     (F_COST + 16, SEAL_PURPLE)))
        for i in range(1, 6):
            self.tint(blocks[i], base_keys=((F_COST - 1, BLOCK),
                                           (F_COST + 16, PURPLE)))

    def _slide_out(self, blocks, nums, num, f_move, dur=16):
        """把 num 号方块滑到出队区**按到达顺序**填的格位。

        ⚠ 落位必须按**到达顺序**（QUEUE_ORDER.index(num)），不能按编号：
          按编号填格，出队区从上到下永远是 1-2-3-4-5，和入队区一模一样，
          「乱序」只存在于时间轴上、静帧读不出来（分镜表明确要求非 1-5）。
        编号是方块的子物体，随方块一起走。
        """
        k = QUEUE_ORDER.index(num)
        # ⚠ 出队区沿**斜线**排开（x 与 y 同时错开）：全同 y 时 3/4 视角下
        #   五个块叠成一摞、编号互相挡（实测 f6360）；斜线让每块都有自己的位置。
        tgt = (OUT_X + (k - 2) * 0.42, BLK_Y[k] + (k - 2) * 0.13,
               0.06 + BLK / 2)
        self.slide(blocks[num], tgt, f_move, dur)


if __name__ == "__main__":
    OB13().render()
