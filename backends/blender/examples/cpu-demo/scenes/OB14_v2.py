"""OB14  Spectre 的痕迹 + 收尾回扣（V2 真 3D，同镜头双段）

分镜：f6412-6993（582 帧）。**必须同一个场景文件**（帧预算锁在 6412-6993）。
台词（以配音为准）：
    前段 S50 f6412 「2018 年公开的 Spectre，利用的正是提前执行留在缓存里的痕迹。」
         f6481 「利用的正是」→ f6532 「留在缓存里的痕迹」
    空档 6572-6583（句间停顿，11 帧）
    后段 S51 f6583 「回到你按下全选的那一刻。」
         S52 f6648 「屏幕几乎立刻有反应，不是因为那颗核算得快。」
         S53 f6762 「晶体管多了八十六万倍，频率只快一千二百倍。」
         S54 f6883 「这八十多万倍，全花在不让任何一步闲着。」

V2 的构图语言：
    前段：**缓存环**（承接 OB13 的邮戳环语义，但改成平放的实体圆环），
         Spectre 痕迹块贴在**环的边缘**（不是核心上 —— Spectre 泄露的是
         缓存计时痕迹，调研 §3.6 / §5.4），计时探针从右侧沿地面伸向它；
    后段：**承接 OB01 的数据页 + 芯片 + 箭头**，世界尺寸 **×0.6**
         （承接 = 同一套几何常量按 0.6 缩，不是屏幕缩放），
         配 `× 86 万` / `× 1,200` 两个数字与结论大字。

⚠ 实测踩过的坑（沿用 OB10–OB13 的结论）：
    1. **cam_push 必须在建 caption 之前调**（caption 要用末帧机位算
       广告牌深度，否则文字会沉到地面以下、被地板横向切掉）。
    2. **fade 必须幂等 + 清掉之后的 scale 关键帧**。
    3. **caption 是挂在相机上的广告牌**，会被更近的 3D 物体挡住。
    4. **子物体继承父级 scale**：承接 OB01 的部件缩到 0.6 时，
       挂在它身上的编号/贴花也要按 0.6 换算。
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
PAPER = (0.380, 0.395, 0.425, 1.0)
CELL = (0.150, 0.160, 0.185, 1.0)
CHIP_BASE = (0.045, 0.120, 0.062, 1.0)
DIE = (0.20, 0.12, 0.55, 1.0)
LID = (0.400, 0.425, 0.465, 1.0)
ARROW = (0.660, 0.680, 0.720, 1.0)
RING = (0.330, 0.355, 0.395, 1.0)
MARK = (0.200, 0.120, 0.550, 1.0)
PROBE = (0.720, 0.740, 0.780, 1.0)

# ---- 几何 ----
CACHE_R, CACHE_T = 0.95, 0.055
CACHE_X, CACHE_Y = -0.55, 0.05
MARK_A = 28.0                    # 痕迹贴在环的方位角（度）
PROBE_Y = 0.90                # 探针停在痕迹右侧的地面上

# ---- 承接 OB01 的几何（世界尺寸，再乘 SCALE=0.6）----
OB01_PAGE_W, OB01_PAGE_D = 1.62, 1.16
OB01_CHIP_W = 1.06
SCALE = 0.6                      # 承接的缩放（世界尺寸的 0.6 倍）
FIN_X = 0.55                     # 承接装配体的落点
ASSY_Y = 1.60                     # 承接装配体的 y（**在焦平面之后**，
                                  # 否则它比 caption 广告板更近、会挡住文字）

# ---- 节拍（绝对帧）----
F_SPEC = 6412
F_TAG = 6450          # S50.c2 2018 · Spectre
F_EYE = 6481          # S50.c3 利用的正是
F_GAP = 6572          # 前段退场
F_BACK = 6583         # S51 回到那一刻
F_CHIP = 6648         # S52 屏幕几乎立刻有反应
F_TRANS = 6762        # S53 晶体管多了八十六万倍
F_FREQ = 6831         # S53.c4 只快一千二百倍
F_CONCL = 6883        # S54 结论大字
F_END = 6993

class OB14(TimedScene):
    span = ["S50", "S51", "S52", "S53", "S54"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        self.rgb_lights(key=620, fill=90, rim=180)
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=7.4,
                       target=(0.0, 0.70, 0.28), focal=38.0, dof_fstop=3.4)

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

        self.cam_push(F_BACK, F_BACK + 40, 1.0, 1.12)

        # ================= 前段：缓存环 + Spectre 痕迹 =================
        cache = self.torus("cache_ring", CACHE_R, CACHE_T,
                           (CACHE_X, CACHE_Y, 0.20), RING,
                           metallic=0.55, roughness=0.24)
        self.enter(cache, F_SPEC - 40, 26)
        self.breathe(cache, until=F_GAP, amount=0.010, period=38)

        # 环内的 5 格（承接 OB13 已按序交代的五个结果）
        results = []
        for i in range(5):
            # 紧靠环心排成一行（斜着读 = 3/4 视角下的一条队列）
            c = self.box(f"q_{i + 1}",
                         (CACHE_X - 0.36 + i * 0.19, CACHE_Y + 0.10, 0.12),
                         (0.16, 0.16, 0.16), PURPLE,
                         metallic=0.30, roughness=0.24, bevel=0.008,
                         emission=style.PURPLE, es=0.20)
            self.enter(c, F_SPEC - 30, 14)
            self.breathe(c, until=F_GAP, amount=0.035, period=32)
            results.append(c)

        # Spectre 痕迹：贴在**环的边缘**（不是核心上）
        a = math.radians(MARK_A)
        mx = CACHE_X + (CACHE_R - 0.08) * math.cos(a)
        my = CACHE_Y + (CACHE_R - 0.08) * math.sin(a)
        mark = self.box("spectre_mark", (mx, my, 0.22),
                        (0.26, 0.26, 0.26), MARK,
                        metallic=0.30, roughness=0.22, bevel=0.010,
                        emission=style.PURPLE, es=0.20)
        self.enter(mark, F_TAG + 20, 18)
        self.breathe(mark, until=F_GAP, amount=0.06, period=32)

        # 计时探针：从右侧沿地面伸向痕迹（侧信道）
        eye = self.box("timing_eye", (3.40, PROBE_Y, 0.16),
                       (0.28, 0.28, 0.28), PROBE,
                       metallic=0.50, roughness=0.22,
                       emission=style.WHITE, es=0.45)
        self.enter(eye, F_EYE + 30, 18)
        self.slide(eye, (mx + 0.42, PROBE_Y + 0.30, 0.16), F_EYE + 36, 26)
        self.emis(eye, [(F_EYE + 30, 0.45), (F_EYE + 52, 0.85),
                         (F_EYE + 76, 0.45)])
        self.breathe(eye, until=F_GAP, amount=0.05, period=32)

        # 探针到痕迹的连线（地面上的一道细轨）
        rail = self.box("eye_rail", ((mx + 0.42 + 3.40) / 2, PROBE_Y, 0.02),
                        (0.07, abs(mx + 0.42 - 3.40) + 0.35, 0.03),
                        (0.230, 0.245, 0.275, 1.0), metallic=0.4, roughness=0.4)
        self.enter(rail, F_EYE + 30, 20)
        self.breathe(rail, until=F_GAP, amount=0.008, period=38)

        # ================= 前段文字 =================
        t1 = self.caption("代价：缓存里的痕迹", name="t_spectre",
                          px=640, py=150, ink=68, emission=style.WHITE,
                          emission_strength=0.45)
        self.enter(t1, F_SPEC - 26, 26)
        self.breathe(t1, until=F_GAP, amount=0.014, period=38)
        self.fade(t1, F_GAP - 4, 8)

        tag = self.caption("2018 · Spectre", name="tag_spectre", px=210, py=598,
                           ink=52, color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.22)
        self.enter(tag, F_TAG, 18)
        self.breathe(tag, until=F_GAP, amount=0.018, period=38)
        self.fade(tag, F_GAP - 4, 8)

        lbl_cache = self.caption("缓存", name="lbl_cache", px=640, py=596,
                                 ink=40, color=style.DIM)
        self.enter(lbl_cache, F_SPEC - 10, 16)
        self.breathe(lbl_cache, until=F_GAP, amount=0.016, period=38)
        self.fade(lbl_cache, F_GAP - 4, 8)

        # ================= 前段退场（f6572 前，8 帧淡出）=================
        for ob in (cache, mark, eye, rail, tag, lbl_cache):
            self.fade(ob, F_GAP - 8, 8)
        for c in results:
            self.fade(c, F_GAP - 8, 8)

        # ================= 后段：承接 OB01（×0.6）=================
        # 承接的是 OB01 的**数据页 + 芯片 + 箭头**，世界尺寸 ×0.6。
        # ⚠ 0.6 是**世界尺寸**的 0.6 倍，不是屏幕缩放。
        t2 = self.caption("回到那一刻", name="t_back", px=640, py=150, ink=66,
                          emission=style.WHITE, emission_strength=0.45)
        self.enter(t2, F_BACK, 20)
        self.breathe(t2, until=F_TRANS - 10, amount=0.014, period=38)
        self.fade(t2, F_TRANS - 8, 12)

        # 数据页（平铺在地面）
        pw, pd = OB01_PAGE_W * SCALE, OB01_PAGE_D * SCALE
        page = self.box("grid_final", (FIN_X - 1.05, ASSY_Y, 0.015 * SCALE),
                        (pw, pd, 0.03 * SCALE), PAPER,
                        roughness=0.62, bevel=0.006 * SCALE)
        self.enter(page, F_BACK + 6, 22)

        cells = []
        for row in range(3):
            for col in range(6):
                cw, ch = pw / 6 * 0.86, pd / 3 * 0.82
                x = FIN_X - 1.05 + (col - 2.5) * pw / 6
                y = ASSY_Y + (1 - row) * pd / 3
                c = self.box(f"cell_{row}{col}", (x, y, 0.03 * SCALE + 0.012),
                             (cw, ch, 0.024 * SCALE), CELL,
                             roughness=0.55, bevel=0.004 * SCALE)
                self.enter(c, F_BACK + 10 + row * 3 + col, 4)
                self.breathe(c, until=F_END, amount=0.012, period=38)
                cells.append(c)

        # 芯片（立在页面右边）
        cw = OB01_CHIP_W * SCALE
        base = self.box("chip_base", (FIN_X + 0.95, ASSY_Y, 0.12 * SCALE),
                        (cw, cw, 0.24 * SCALE), CHIP_BASE,
                        roughness=0.45, bevel=0.012 * SCALE)
        die = self.box("chip_die", (FIN_X + 0.95, ASSY_Y, 0.24 * SCALE + 0.03),
                       (0.34 * SCALE, 0.34 * SCALE, 0.06 * SCALE), DIE,
                       metallic=0.35, roughness=0.20,
                       emission=style.PURPLE, es=0.20, bevel=0.006 * SCALE)
        lid = self.box("chip_lid", (FIN_X + 0.95, ASSY_Y,
                                    0.24 * SCALE + 0.06 * SCALE + 0.05),
                       (0.58 * SCALE, 0.58 * SCALE, 0.10 * SCALE), LID,
                       metallic=0.90, roughness=0.20, bevel=0.014 * SCALE)
        for ob in (base, die, lid):
            self.enter(ob, F_CHIP, 22)
        self.breathe(base, until=F_END, amount=0.016, period=38)
        self.breathe(die, until=F_END, amount=0.035, period=32)
        self.breathe(lid, until=F_END, amount=0.012, period=38)

        # 箭头（从页面指向芯片）
        # ⚠ 箭头必须指向**芯片**（+x 方向），不是 -y（V1 的锥头默认朝 -y，
        #   渲出来是一支指向画面深处的箭，与「从页面指向芯片」相反）。
        shaft = self.box("arrow_shaft", (FIN_X - 0.02, ASSY_Y, 0.02),
                         (0.62 * SCALE, 0.13 * SCALE, 0.026 * SCALE), ARROW,
                         metallic=0.5, roughness=0.30)
        self.enter(shaft, F_CHIP + 18, 20)
        bpy.ops.mesh.primitive_cone_add(
            vertices=3, radius1=0.22 * SCALE, radius2=0.0, depth=0.26 * SCALE,
            location=(FIN_X + 0.40, ASSY_Y, 0.02),
            rotation=(0.0, math.pi / 2, 0.0))
        head = bpy.context.active_object
        head.name = "arrow_head"
        head.data.name = "arrow_head"
        head.data.materials.append(
            style.principled("arrow_head_mat", ARROW, 0.3, 0.5))
        head["vc_base_scale"] = (1.0, 1.0, 1.0)
        self.enter(head, F_CHIP + 26, 16)
        self.breathe(shaft, until=F_END, amount=0.014, period=38)
        self.breathe(head, until=F_END, amount=0.02, period=38)

        # ================= 后段文字 =================
        b1 = self.caption("晶体管 × 86 万", name="big_trans", px=1092, py=180,
                          ink=52, color=style.WHITE,
                          emission=style.PURPLE, emission_strength=0.22,
                          align_x="RIGHT")
        self.enter(b1, F_TRANS, 20)
        self.breathe(b1, until=F_CONCL - 10, amount=0.016, period=38)
        self.fade(b1, F_CONCL - 8, 12)

        b2 = self.caption("频率 × 1,200", name="big_freq", px=1092, py=256,
                          ink=52, color=style.WHITE,
                          emission=style.WHITE, emission_strength=0.45,
                          align_x="RIGHT")
        self.enter(b2, F_FREQ, 20)
        self.breathe(b2, until=F_CONCL - 10, amount=0.016, period=38)
        self.fade(b2, F_CONCL - 8, 12)

        # f6648 芯片脉冲
        self.emis(die, [(F_CHIP, 0.20), (F_CHIP + 16, 0.34), (F_CHIP + 40, 0.20)])
        self.emis(lid, [(F_CHIP, 0.0), (F_CHIP + 16, 0.32), (F_CHIP + 40, 0.0)])

        # ================= S54：结论大字 =================
        # 「不让任何一步闲着」：白字 + 紫边（紫底紫字的同色描边）
        # ⚠ py 不能太低：caption 的广告牌深度会被「不穿地面」夹住，
        #   贴地时地面从透视方向切过文字、横向削掉几行（实测 f6970：
        #   结论大字读成「不让任何一步 止迴着」）。
        concl = self.caption("不让任何一步闲着", name="conclusion", px=640,
                             py=470, ink=74, color=style.WHITE,
                             emission=style.PURPLE, emission_strength=0.25)
        self.enter(concl, F_CONCL + 8, 22)
        self.breathe(concl, until=F_END, amount=0.014, period=38)

        # 全片唯一一次扫光：结论大字上滚过一道白带（12 帧内完成）
        # ⚠ 扫光必须等入场**结束**（enter 占 22 帧，6913 才满尺寸）。
        #   早于入场完成时幽灵是满尺寸、结论大字还在 0.13/0.43 缩放，
        #   窄带宽出字两倍，读成「字上方另有一行碎杠」（实测 f6896/f6901）。
        self._sweep(concl, F_CONCL + 34, 12)

        # ---- 运镜（最后调）：后段推近收尾 ----

    def _sweep(self, ob, f0, frames):
        """结论大字上滚过一道白带（全片唯一的一次扫光）。

        实现：复制一份同尺寸的白色文字，向下平移一个墨迹高度再移回，
        用 emission 强度做「白闪」。比整块闪烁更像「扫过」。
        """
        src = ob.data
        ghost = self.text(src.body, name=ob.name + "_sweep", loc=(0, 0, 0),
                          size=src.size, color=style.WHITE,
                          emission=style.WHITE, emission_strength=0.85,
                          align_x=src.align_x, align_y=src.align_y)
        ghost.parent = ob.parent
        ghost.matrix_parent_inverse.identity()
        ghost.location = ob.location
        ghost.rotation_euler = ob.rotation_euler
        ghost["vc_base_scale"] = (1.0, 1.0, 1.0)
        fs = self.to_scene_frame(f0)
        base = tuple(ghost.location)
        # ⚠ **frame 1 必须先给 scale=0**：Blender 的关键帧在首帧之前是
        #   **常量外插**（返回第一个关键帧的值）。只从 fs 开始打 1.0 的
        #   关键帧 → 幽灵从第 1 帧起就以满尺寸挂在结论大字的位置上
        #   （实测 f6500：前段还没到 S54，「不让任何一步闲着」已经出现）。
        # ⚠ 幽灵的可见性必须**全程**用 scale 关键帧控制，且**每帧都打**：
        #   只在首帧打 0、在扫光段打 1，Blender 的常量外插会把 1.0 保持到
        #   最后一个关键帧之后 —— 实测 f6800：扫光早就结束了，幽灵仍以
        #   满尺寸挂在画面正中（读成「不让任何一步 止迴着」）。
        #   做法：首帧 0 → 扫光前 0 → 扫光段每帧 1 → 结束帧 0。
        # ⚠ 方向必须**向上**。向下平移会把幽灵送进地面：结论大字 py=470 已贴近
        #   地平线，幽灵下移 0.41 世界单位后地面从透视方向横切过它，只余几道
        #   笔画碎片（实测 f6900：一行断续亮杠横在结论大字下方，读成乱码）。
        #   向上 0.30 个单位翻过墨迹高度（74px），全程在地平线之上。
        # ⚠ 三条实测约束（全部踩过）：
        #   1) 幽灵必须**压成窄带**（局部 y = 屏幕竖直 → 0.09）。原样复制整段文字
        #      会渲出「一行完整可读的小字」在结论大字旁滚动（实测 f6903 小字
        #      「不让任何一步闲着」清晰独立可读），读成重影垃圾而不是扫光。
        #   2) 行程必须**跨过整块墨迹**：结论大字占 row 431-495，窄带 dy=+0.30
        #      时已到 row≈410（整段在字上方掠过，实测三帧都没碰字）。
        #      实测 dy→行号：−0.20→503 / −0.12→492 / 0→468 / +0.12→444 / +0.20→428。
        #      取 dy ∈ [−0.22, +0.22] 正好从字下缘扫到字上缘。
        #   3) 幽灵要压在字**前面**（局部 z +0.01），否则与字共面 z-fighting。
        for i in range(frames + 1):
            t = i / frames
            ghost.scale = (1.0, 0.09, 1.0)
            ghost.location = (base[0], base[1] - 0.18 + 0.36 * t, base[2] + 0.01)
            ghost.keyframe_insert(data_path="location", frame=fs + i)
            ghost.keyframe_insert(data_path="scale", frame=fs + i)
        # 扫光开始前保持 0（frame 1 与 fs-1）
        self._set_scaled(ghost, 0.0, 1, smooth=False)
        self._set_scaled(ghost, 0.0, fs - 1, smooth=False)
        # 扫光结束后归 0
        self._set_scaled(ghost, 0.0, fs + frames + 1, smooth=False)
        # 最后清掉 fs..fs+frames 之外的所有 scale 键，只留「可见窗口」
        self._drop_keys_after(ghost, "scale", fs + frames + 1)

if __name__ == "__main__":
    OB14().render()
