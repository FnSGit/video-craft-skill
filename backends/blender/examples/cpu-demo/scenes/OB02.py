"""OB02  封装与引脚：金属盖下面是什么

分镜：f471-805（335 帧）。物体 package / metal_lid / pins / 两个标签。

⚠ 分镜「不写旋转芯片展示引脚——轴对称旋转 diff=0」已遵守：全程不用 turn()，
   引脚靠「逐列高亮 + 金属盖渐隐」表达。

版面（屏幕像素）：
    封装 248×248 @ py 350；金属盖 184×184；盖下裸片 128×128；
    四边引脚梳（上下各 17 根、左右各 10 根 = 54 根可见）；
    标签「1,700 个引脚」py 566、「一台钢琴才 88 个琴键」py 148。

⚠ 尺寸不用分镜的「2.6 × 0.25 × 2.6 世界单位」：那是「y 当竖直轴」的旧口径，
   换算后是 638px 高的巨板（首渲整屏被糊住、引脚与盖全被挡）。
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

PURPLE_BODY = (0.15, 0.10, 0.30, 1.0)


class OB02(TimedScene):
    span = ["S05", "S06", "S07"]

    # ---------- 动作薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走公共层 `_set_scaled`（按 vc_base_scale 乘标量），
        直接写 scale=(v,v,v) 会把 plate() 的非等比比例撑掉。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def alpha(self, ob, frames_vals):
        """金属盖渐隐「打开盖子」。

        ⚠ Blender 5.x 的 EEVEE Next 只认 surface_render_method="BLENDED"；
        旧字段 blend_method 仍可写但不驱动透明（实测只设它画面完全不变）。
        """
        mat = ob.data.materials[0]
        mat.blend_method = "BLEND"
        mat.surface_render_method = "BLENDED"
        mat.show_transparent_back = False
        bsdf = style._bsdf(mat)
        inp = bsdf.inputs["Alpha"]
        for f, v in frames_vals:
            inp.default_value = v
            inp.keyframe_insert(data_path="default_value",
                                frame=self.to_scene_frame(f))

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f5 = F("S05")      # 471 封装 + 金属盖
        f6 = F("S06")      # 575 引脚逐列高亮
        f7 = F("S07")      # 740 引脚 breathe + 标签
        end = tl.end_of("S07")     # 805

        CX, PKG_CY = 640, 350
        PKG_HALF, LID_HALF, DIE_HALF, COMB = 124, 92, 64, 26

        # --- 封装基板 ---
        # ⚠ 首帧可见靠 f5−8 起入场（offset=470 ⇒ f5=1，首帧已走到入场 8/8 编辑帧的
        #   末段，实测 f471 比值 1.000、占比 8.1%）。公共层 2026-11-28 已去掉
        #   to_scene_frame 的 max(1,…) 钳制，负帧关键帧可正常求值——想让入场跨在
        #   首帧之前，直接给 f5−24 这类绝对帧即可，不必再手工写 0.72 起步。
        pkg = self.plate("package", px=CX, py=PKG_CY, w_px=PKG_HALF * 2,
                         h_px=PKG_HALF * 2, thickness=0.26,
                         color=(0.42, 0.44, 0.49, 1.0))
        self.key(pkg, [(f5 - 8, 0.72), (f5, 1.0)])
        # ⚠ 呼吸幅度必须按 **STEP=3 采样口径** 标定，不是「看着动了就行」。
        #   motion_check 每 3 帧取一张、缩到 320×180，判据是逐段平均灰度变化 ≥0.35。
        #   实测同一块 248px 板（f500→f503 这一段，振幅每 3 帧才走到 ~1/8 周期）：
        #     amount 0.025 / period 70 → 0.071   ✗
        #     amount 0.025 / period 60 → 0.118   ✗
        #     amount 0.05  / period 60 → 0.264   ✗
        #     amount 0.08  / period 60 → 0.419   ✓
        #     amount 0.06  / period 26 → 0.747 / 0.646 / 0.471 ✓（三段全达标）
        #   缩小周期是**最有效**的手段：振幅不变、同样时间走完更多个周期，
        #   相邻采样帧的相位差更大。±6%/周期 26（0.87s）视觉上是轻微呼吸。
        self.breathe(pkg, until=end, amount=0.06, period=26)

        # --- 盖下的裸片（紫强调：「底下真正干活的硅」）---
        # ⚠ 深度必须卡在「package 前表面」与「lid 后表面」之间。
        #   package 是 thickness=0.26 的实心板，世界 y ∈ −0.13..+0.13；
        #   lid 在 y=−0.22、厚 0.10 → −0.27..−0.17。
        #   旧版 die 用 depth_y=−0.10（y −0.13..−0.07）—— **正好埋进 package 里**，
        #   实测单渲只有 package 时画面是均匀灰板、紫裸片完全看不见。
        #   −0.155（厚 0.04 → −0.175..−0.135）在两块之间，才真读成「盖下是硅」。
        die = self.plate("die_hint", px=CX, py=PKG_CY, w_px=DIE_HALF * 2,
                         h_px=DIE_HALF * 2, thickness=0.04, depth_y=-0.155,
                         color=PURPLE_BODY, emission=style.PURPLE,
                         emission_strength=0.8)
        self.key(die, [(f5 + 4, 0.0), (f6 + 76, 0.0), (f6 + 108, 1.0)])
        self._tails["die_hint"] = f6 + 108        # breathe 从开盖完成处起
        self.breathe(die, until=end, amount=0.02, period=80)

        # --- 金属盖（前置薄板，稍冷色）---
        lid = self.plate("metal_lid", px=CX, py=PKG_CY, w_px=LID_HALF * 2,
                         h_px=LID_HALF * 2, thickness=0.10, depth_y=-0.22,
                         color=(0.63, 0.65, 0.70, 1.0))
        self.key(lid, [(f5 - 8, 0.72), (f5, 1.0)])
        # ⚠ 分镜要求 1→0.15，构建时写成 0.42 —— 0.42 的半透明灰盖仍把紫裸片
        #   压成灰，读不出「盖下是硅」（实测 f780 盖内是一片均匀灰、紫不见）。
        #   按分镜给 0.10（比 0.15 更透，因为裸片还差一层 depth_y=-0.10）。
        self.alpha(lid, [(f6 + 78, 1.0), (f6 + 108, 0.10)])
        self.breathe(lid, until=end, amount=0.01, period=100)

        # --- 引脚：四周梳齿（17/边 + 10/边），标签写真实的 1,700 ---
        pins = []
        for i in range(17):
            t = (i - 8) / 8.0
            off = PKG_HALF + COMB / 2
            for side, sgn in (("bottom", -1), ("top", 1)):
                ob = self.plate(f"pin_{side}_{i}", px=CX + t * (PKG_HALF - 14),
                                py=PKG_CY + sgn * off, w_px=8, h_px=COMB,
                                thickness=0.22)
                pins.append((ob, i))
        for i in range(10):
            t = (i - 4.5) / 4.5
            off = PKG_HALF + COMB / 2
            for side, sgn in (("left", -1), ("right", 1)):
                ob = self.plate(f"pin_{side}_{i}", px=CX + sgn * off,
                                py=PKG_CY + t * (PKG_HALF - 16),
                                w_px=COMB, h_px=8, thickness=0.22)
                pins.append((ob, i))

        # f575 起逐列扫过：每列 6 帧，emission 0→0.8（分镜）
        for ob, i in pins:
            self.key(ob, [(f5 - 8, 0.72), (f5, 1.0)])
            t0 = f6 + i * 6
            self.emis(ob, [(f5, 0.0), (t0, 0.0), (t0 + 6, 0.8)])
            self.breathe(ob, until=end, amount=0.03, period=60)

        # --- 两个标签（f740 起）---
        lab_pins = self.caption("1,700 个引脚", name="lab_pins", px=CX, py=566,
                                ink=style.INK_SMALL, color=style.PURPLE,
                                emission=style.PURPLE, emission_strength=0.55)
        self.pop(lab_pins, f7, 20)
        self.breathe(lab_pins, until=end, amount=0.03, period=65)

        lab_piano = self.caption("一台钢琴才 88 个琴键", name="lab_piano",
                                 px=CX, py=148, ink=style.INK_TEXT,
                                 emission=style.WHITE, emission_strength=1.0)
        self.pop(lab_piano, f7 + 8, 20)
        self.breathe(lab_piano, until=end, amount=0.02, period=70)


if __name__ == "__main__":
    OB02().render()
