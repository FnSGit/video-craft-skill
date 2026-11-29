"""OB01  按下全选：屏幕几乎立刻有反应（V2 真 3D）

分镜：f86-440（355 帧）。物体 page / grid / arrow / chip / 标签「1 GB 电子表格」。

V2 构图语言（与 V1 的根本差别）：
    ① **一切立在地面上**：数据页平铺在桌面、芯片立在桌面，不再贴屏幕平面
    ② **按像素给尺寸、按世界给相对关系**：`rig_at()` 返回该落点的 ppu，
       于是 `w_px / ppu` 就是世界宽度 —— 屏幕尺寸精确，组件之间真实相接
    ③ **斜机位 + 景深 + 三点光 + 可见地面**
    ④ 箭头是挤出实体（杆 + 三角头），不是平面贴图

版面（屏幕像素）：
    标题 py 152 · 数据页中心 (330, 470) · 芯片中心 (980, 440) · 页码标签 py 566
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

PURPLE_BODY = (0.30, 0.22, 0.72, 1.0)
PAPER = (0.42, 0.43, 0.46, 1.0)
CELL = (0.24, 0.25, 0.28, 1.0)
ARROW = (0.70, 0.72, 0.76, 1.0)
CHIP_METAL = (0.60, 0.62, 0.66, 1.0)
PCB = (0.07, 0.15, 0.09, 1.0)


class OB01(TimedScene):
    span = ["S01", "S02", "S03", "S04"]

    def setup(self):
        super().setup()
        self.stage(size=30.0, color=(0.012, 0.012, 0.014, 1.0), roughness=0.92)
        self.rgb_lights(key=520, fill=60, rim=180)
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=6.8,
                       target=(0.0, 0.0, 0.20), focal=38.0, dof_fstop=4.5)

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

    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f1, f2, f3, f4 = F("S01"), F("S02"), F("S03"), F("S04")
        end = tl.end_of("S04")

        # ================= 数据页（平铺在桌面） =================
        page_rig, P = self.rig_at("page_rig", 420, 520)
        PW, PH, PT = 330 / P, 235 / P, 0.030
        page = self.box("page", (0.0, 0.0, PT / 2), (PW, PH, PT),
                        PAPER, roughness=0.62, bevel=0.006, parent=page_rig)

        # 6×3 单元格：按页面真实尺寸均分（相对摆放，不各自按像素定深度）
        cells = []
        for row in range(3):
            for col in range(6):
                cw, ch = PW / 6 * 0.86, PH / 3 * 0.82
                x = (col - 2.5) * PW / 6
                y = (1 - row) * PH / 3
                c = self.box(f"cell_{row}{col}", (x, y, PT + 0.012),
                            (cw, ch, 0.024), CELL, roughness=0.55,
                            bevel=0.004, parent=page_rig)
                cells.append((c, row, col))

        # ================= 芯片（立在桌面） =================
        chip_rig, C = self.rig_at("chip_rig", 950, 415)
        bw, bh, bt = 215 / C, 215 / C, 0.24
        base = self.box("chip_base", (0, 0, bt / 2), (bw, bh, bt),
                        PCB, roughness=0.45, bevel=0.02, parent=chip_rig)
        dw, dt = 70 / C, 0.055
        die = self.box("chip_die", (0, 0, bt + dt / 2), (dw, dw, dt),
                      PURPLE_BODY, metallic=0.35, roughness=0.2,
                      emission=style.PURPLE, es=0.55, bevel=0.006,
                      parent=chip_rig)
        lw, lt = 115 / C, 0.10
        lid = self.box("chip_lid", (0, 0, bt + dt + lt / 2 + 0.012), (lw, lw, lt),
                      CHIP_METAL, metallic=0.9, roughness=0.2, bevel=0.014,
                      parent=chip_rig)

        # ================= 箭头（挤出实体，指向芯片） =================
        arrow_rig, A = self.rig_at("arrow_rig", 690, 360)
        shaft = self.box("arrow_shaft", (0.0, -60 / A, 0.012),
                         (26 / A, 130 / A, 0.026), ARROW,
                         metallic=0.5, roughness=0.3, parent=arrow_rig)
        bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=46 / A, radius2=0.0,
                                        depth=0.026, location=(0.0, 30 / A, 0.012))
        head = bpy.context.active_object
        head.name = "arrow_head"
        head.data.materials.clear()
        head.data.materials.append(style.principled("arrow_mat", ARROW, 0.3, 0.5))
        head["vc_base_scale"] = (1.0, 1.0, 1.0)
        head.parent = arrow_rig
        head.matrix_parent_inverse.identity()

        # ================= 动作 =================
        title = self.caption("一个全选请求", name="title", px=640, py=152,
                            ink=style.INK_TITLE, emission=style.WHITE,
                            emission_strength=0.45)
        self.pop(title, f1, 24)
        self.breathe(title, until=end, amount=0.015, period=70)

        self.enter(page, f1 - 12, 24)
        self.enter(base, f1 - 4, 24)
        self.enter(die, f1 + 2, 22)
        self.enter(lid, f1 + 8, 22)

        # 栅格逐行点亮（每行间隔 10 帧）
        for c, row, col in cells:
            self.enter(c, f1 + 4 + row * 10 + col, 4, final=1.0)
            t0 = f2 + row * 10 + col
            self.emis(c, [(t0, 0.0), (t0 + 8, 0.30), (t0 + 26, 0.12)])

        # f173 箭头入场（缩放）
        self.enter(shaft, f3, 20)
        self.enter(head, f3 + 6, 16)

        # f274 起持续动作
        self.breathe(page, until=end, amount=0.012, period=64)
        self.breathe(base, until=end, amount=0.02, period=42)
        self.breathe(die, until=end, amount=0.035, period=38)

        # f339 芯片脉冲（彩底紫光上限 0.70，用金属盖参与脉冲读数才明显）
        f4p = f4 + 65
        self.emis(lid, [(f4p, 0.0), (f4p + 15, 0.45), (f4p + 30, 0.0)])
        self.emis(die, [(f4p, 0.55), (f4p + 15, 0.70), (f4p + 30, 0.55)])

        lab = self.caption("1 GB 电子表格", name="lab_page", px=420, py=268,
                           ink=style.INK_SMALL, emission=style.WHITE,
                           emission_strength=0.4)
        self.pop(lab, f2, 20)
        self.breathe(lab, until=end, amount=0.03, period=65)


if __name__ == "__main__":
    OB01().render()
