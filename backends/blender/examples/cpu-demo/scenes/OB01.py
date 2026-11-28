"""OB01  按下全选：屏幕几乎立刻有反应

分镜：f86-440（355 帧）。物体 chip / grid / arrow / 标签「1 GB 电子表格」。

本文件用公共层（2026-11-28 由主会话统一实现的唯一方案）：
    caption()  立起 + 按屏幕像素定位 + 按墨迹像素定字号（带越界断言）
    plate()    按屏幕像素宽高的正对相机薄板
    enter()    从指定帧缩放入场（错峰）
    emis()     材质自发光关键帧
    proj()     px ↔ 世界坐标 / px_per_unit

版面（屏幕像素，左上原点）：
    内容安全区 90–630、字幕带 637–690（公共层断言）。
    标题 py 165；栅格三行 py 398/455/512；芯片 py 458；
    栅格标签 py 580（栅格下沿 532 之后、字幕带 637 之前）。

⚠ 语义要点（分镜）：
    - 栅格是「页本来就在、逐行亮起来」，不是逐块入场。
    - 箭头必须有方向性（XZ 平面三角 + 杆），不能用对称块代替。
    - 紫色只给芯片这一处（配角不发光）。
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402
from mathutils import Matrix  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402

# 紫强调件：深基色 + 紫自发光（Standard 视图下 B−R≈19；白底会把紫冲淡到 6）
PURPLE_BODY = (0.15, 0.10, 0.30, 1.0)


class OB01(TimedScene):
    span = ["S01", "S02", "S03", "S04"]

    # ---------- 动作薄封装（公共层只给了 enter，剩下三种常用动作在此收口）----------
    def key(self, ob, frames_vals):
        """连续打 scale 关键帧并推进游标。

        ⚠ 必须走公共层的 `_set_scaled`（它按 `vc_base_scale` 乘标量），
        不能直接写 `key_at(scale=(v,v,v))`——那会把 `plate()` 摆好的
        非等比薄板撑成正方体（实测：128×128 的裸片被撑满整屏，盖板全被吞）。
        """
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def grow_x(self, ob, f0, dur):
        """沿 +X 从 0 长到全长（网格原点须在左端）。保留非等比，不动 y/z。

        ⚠ 起点前一帧必须**三轴全收成 0**：只收 X 时 y/z 仍是满高，零宽度网格
          在画面上留下一条 1–2px 竖线（实测 OB01 首帧 x576 处有一道划痕，
          那是「还没入场」的箭头杆）。
        """
        base = self._base_scale(ob)   # 箭头三角没有 vc_base_scale（非 plate），走 lazy 快照
        s0 = self.to_scene_frame(f0)
        ob.scale = (0.0, 0.0, 0.0)
        ob.keyframe_insert(data_path="scale", frame=s0 - 1)
        ob.scale = (0.0, base[1], base[2])      # draw-on：从零宽开始
        ob.keyframe_insert(data_path="scale", frame=s0)
        ob.scale = base
        ob.keyframe_insert(data_path="scale", frame=s0 + dur)
        self._smooth(ob, "scale", s0 + dur)
        self._set_tail(ob, s0 + dur)
        return ob

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f1, f2 = F("S01"), F("S02")     # 86 标题 / 173 箭头
        f4 = F("S04")                   # 339 emission 脉冲
        end = tl.end_of("S04")          # 440
        p = self.proj()

        # --- 标题 ---
        title = self.caption("一个全选请求", name="title", px=640, py=165,
                             ink=style.INK_TITLE, emission=style.WHITE,
                             emission_strength=1.0)
        self.pop(title, f1, 20)
        self.breathe(title, until=end, amount=0.02, period=70)

        # --- 数据页栅格 6×3 = 18 块（灰，配角不发光）---
        # 语义：「按下全选 → 屏幕几乎立刻有反应」= 页本来就在，逐行**亮起来**。
        COLS, ROWS = 6, 3
        c0, step_c, blk = 180, 76, 40
        row_py = (398, 455, 512)
        cells = []
        for r in range(ROWS):
            for c in range(COLS):
                ob = self.plate(f"grid_{r}{c}", px=c0 + c * step_c,
                                py=row_py[r], w_px=blk, h_px=blk,
                                thickness=0.12, color=style.DIM)
                cells.append((ob, r, c))
        for ob, r, c in cells:
            t0 = f1 + 2 + r * 10 + c * 2      # 行间隔 10 帧（分镜）
            self.emis(ob, [(f1, 0.0), (t0, 0.0), (t0 + 8, 2.2)])
            self.breathe(ob, until=end, amount=0.05, period=60 + 4 * c + 6 * r)

        # --- 栅格标签 ---
        glabel = self.caption("1 GB 电子表格", name="glabel", px=340, py=580,
                              ink=style.INK_SMALL, emission=style.WHITE,
                              emission_strength=1.0)
        self.pop(glabel, f1 + 46, 16)
        self.breathe(glabel, until=end, amount=0.03, period=65)

        # --- 主芯片（右，紫 emission 全片只此一处）---
        chip = self.plate("chip", px=900, py=458, w_px=200, h_px=200,
                          thickness=0.36, color=PURPLE_BODY,
                          emission=style.PURPLE, emission_strength=0.8)
        # 首帧不可空：芯片从 f1−30 起入场，f86 时已落定
        self.key(chip, [(f1 - 30, 0.0), (f1, 1.0)])
        self.breathe(chip, until=end, amount=0.04, period=50)
        # f339：emission 0.8→1.8→0.8（30 帧）——「翻过了一遍」
        self.emis(chip, [(f4 - 1, 0.8), (f4 + 14, 1.8), (f4 + 29, 0.8)])

        # --- 箭头（栅格 → 芯片）：杆 + XZ 平面三角（有方向性）---
        ay, x_tail, x_tip = 458, 585, 786
        head_w, head_l = 56, 46
        shaft_px = (x_tip - head_l) - x_tail
        shaft = self.plate("arrow_shaft", px=x_tail + shaft_px / 2, py=ay,
                           w_px=shaft_px, h_px=13, thickness=0.20)
        # 原点移到左端，才能从尾端 draw-on
        # ⚠ plate() = size 1.0 立方体 + ob.scale；局部 ±0.5。
        #   draw-on 只把左面挪到原点：局部平移 +0.5。
        ppu = p.px_per_unit(0.0)
        shaft.data.transform(Matrix.Translation((0.5, 0, 0)))
        shaft.location = p.to_world(x_tail, ay)

        # 三角头必须在 XZ 平面（法线 +Y，正对相机）；放 XY 平面会成一条刃线
        hw, hl = head_w / ppu / 2, head_l / ppu
        me = bpy.data.meshes.new("arrow_head")
        me.from_pydata([(0, 0, -hw), (0, 0, hw), (hl, 0, 0)], [], [(0, 1, 2)])
        me.update()
        tri = bpy.data.objects.new("arrow_head", me)
        self.scene.collection.objects.link(tri)
        sol = tri.modifiers.new("solid", "SOLIDIFY")
        sol.thickness, sol.offset = 0.20, 0.0
        tri.location = p.to_world(x_tip - head_l, ay)

        self.grow_x(shaft, f2, 24)
        self.grow_x(tri, f2 + 22, 8)


if __name__ == "__main__":
    OB01().render()
