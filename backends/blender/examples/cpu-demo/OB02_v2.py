"""OB02  封装与引脚：金属盖下面是什么（V2 真 3D）

分镜：f471-805（335 帧）。物体 package / metal_lid / die / pins / 两个标签。

V1 的病灶（实测，不是感觉）：
  · 机位俯角 3.66° → 侧/顶面投影率 sin(3.66)=6.4%，等于正面正交投影
  · plate 厚 0.02 世界单位 = 屏上 4.9px，可见侧面只有 0.31px（亚像素）
  · 无地面 → 物体悬空、没有接地阴影
  · 无景深、单光源 → 面内几乎常数色
  合起来就是「贴在镜头前的一张卡片」，也就是 PPT。

V2 的处方（四条同时生效才有效果，少一条都回到 PPT）：
  ① 3/4 机位：俯 20° + 偏 22°（侧面投影率 34%，且能看到两个面）
  ② 组件在**局部世界坐标**里真实组装，整体挂 rig 搬到地面落点
     （合页图元 plate 是逐物体按像素定位，斜机位下会四散 —— 实测引脚悬空）
  ③ 真实厚度 + 倒角 + 金属/介质材质分开
  ④ 可见地面 + 三点光 + 景深 f/1.8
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

PCB  = (0.045, 0.130, 0.065, 1.0)      # 深绿基板
SIL  = (0.20, 0.12, 0.55, 1.0)         # 紫硅
LID  = (0.42, 0.44, 0.48, 1.0)         # 冷灰金属
GOLD = (0.86, 0.70, 0.34, 1.0)         # 镀金引脚

B_T, D_T, L_T = 0.26, 0.09, 0.20       # 基板 / 裸片 / 金属盖的真实厚度（世界单位）


class OB02(TimedScene):
    span = ["S05", "S06", "S07"]

    def setup(self):
        super().setup()
        # 地面必须**可见**（中灰）——纯黑地面等于没有地面，阴影看不见
        self.stage(size=26.0, y0=0.0, color=(0.030, 0.030, 0.034, 1.0), roughness=0.9)
        # ⚠ rgb_lights 的模板主光是 800W 面光（远处），本片主角只有 2.6 单位宽，
        #   用 900/120 会整体欠曝、地面变成一块死灰。实测要 1500/700/900 才有
        #   「金属有高光、地面有渐变」的层次。
        # 单盏主光 + 弱补光：地面只有主体周围被照亮，远处自然沉黑（体积感的来源之一）
        self.rgb_lights(key=620, fill=90, rim=180)
        # ⚠ 机位偏航与装配体偏航**同号会相互抵消**：cam yaw 22° + rig yaw 18°
        #   等于让物体正对镜头（实测渲染出来仍是正面，与 3.66° 一模一样）。
        #   正确做法是只让**相机**偏航，物体保持 0°（或反号），相对夹角才是偏航角。
        self.camera_34(pitch_deg=20.0, yaw_deg=24.0, dist=6.4,
                       target=(0.0, 0.0, 0.26), focal=36.0, dof_fstop=4.0)

    # ---------- 动作薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走 `_set_scaled`（按 vc_base_scale 乘标量），直接写 scale 会毁比例。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def alpha(self, ob, frames_vals):
        """金属盖渐隐。⚠ EEVEE Next 只认 surface_render_method="BLENDED"。"""
        mat = ob.data.materials[0]
        mat.blend_method = "BLEND"
        mat.surface_render_method = "BLENDED"
        mat.show_transparent_back = False
        inp = style._bsdf(mat).inputs["Alpha"]
        for f, v in frames_vals:
            inp.default_value = v
            inp.keyframe_insert(data_path="default_value",
                                frame=self.to_scene_frame(f))

    def box(self, name, loc, size, color, metallic=0.0, roughness=0.45,
            emission=None, es=0.0, bevel=0.0):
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
        return ob

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f5, f6, f7 = F("S05"), F("S06"), F("S07")
        end = tl.end_of("S07")

        # 装配体：立在画面 (640, 352) 对应的地面点上
        # 主角物件放在世界原点、相机对准它 —— 这样「居中」是几何结果，
        # 不依赖像素换算（斜机位下 ground_point 会把不远处的东西甩到别的深度）。
        rig = self.rig("chip_rig", px=640, py=352, yaw_deg=0.0)
        rig.location = (0.0, 0.0, 0.0)

        # ① 基板（局部坐标，中心在原点）
        pkg = self.box("package", (0, 0, B_T / 2), (2.6, 2.6, B_T),
                       PCB, roughness=0.45, bevel=0.02)
        # ② 盖下的硅，叠在基板顶面
        # 紫硅：三点光下标定值（base 0.20/0.12/0.55 + es 0.20 → B−R +62）
        # V1 的 es=0.45 在三点光下只有 +16；这里 0.20 才保得住紫
        die = self.box("die", (0, 0, B_T + D_T / 2 + 0.005), (1.05, 1.05, D_T),
                       SIL, metallic=0.25, roughness=0.18, bevel=0.006,
                       emission=style.PURPLE, es=0.20)
        # ③ 金属盖，叠在硅上方
        lid = self.box("lid", (0, 0, B_T + D_T + L_T / 2 + 0.02), (1.86, 1.86, L_T),
                       LID, metallic=0.92, roughness=0.22, bevel=0.018)

        # ④ 引脚：贴着基板四边向外伸出（局部坐标相对**真实边缘**）
        NL, NW, NH = 0.14, 0.026, 0.075
        pins = []
        for i in range(17):
            t = (i - 8) / 8.0
            for side, sgn in (("b", -1), ("t", 1)):
                ob = self.box(f"pin_{side}{i}",
                              (t * 1.14, sgn * (1.30 + NL / 2), B_T / 2),
                              (NW, NL, NH), GOLD, metallic=1.0, roughness=0.24)
                pins.append((ob, i))
        for i in range(10):
            t = (i - 4.5) / 4.5
            for side, sgn in (("l", -1), ("r", 1)):
                ob = self.box(f"pin_{side}{i}",
                              (sgn * (1.30 + NL / 2), t * 1.09, B_T / 2),
                              (NL, NW, NH), GOLD, metallic=1.0, roughness=0.24)
                pins.append((ob, i))

        self.attach(rig, pkg, die, lid, *[o for o, _ in pins])

        # ---- 动作 ----
        self.key(pkg, [(f5 - 8, 0.72), (f5, 1.0)])
        self.key(die, [(f5 + 4, 0.0), (f6 + 76, 0.0), (f6 + 108, 1.0)])
        self._tails["die"] = f6 + 108
        self.breathe(die, until=end, amount=0.02, period=80)

        self.key(lid, [(f5 - 8, 0.72), (f5, 1.0)])
        self.alpha(lid, [(f6 + 78, 1.0), (f6 + 108, 0.10)])
        self.breathe(lid, until=end, amount=0.012, period=100)

        for ob, i in pins:
            self.key(ob, [(f5 - 8, 0.72), (f5, 1.0)])
            t0 = f6 + i * 6
            self.emis(ob, [(f5, 0.0), (t0, 0.0), (t0 + 6, 0.45)])
            self.breathe(ob, until=end, amount=0.03, period=60)

        self.breathe(pkg, until=end, amount=0.018, period=34)

        # ---- 标签（挂相机的广告牌，像素排版不受机位影响）----
        lab_pins = self.caption("1,700 个引脚", name="lab_pins", px=640, py=566,
                                ink=style.INK_SMALL, color=style.PURPLE,
                                emission=style.PURPLE, emission_strength=0.55)
        self.pop(lab_pins, f7, 20)
        self.breathe(lab_pins, until=end, amount=0.03, period=65)

        lab_piano = self.caption("一台钢琴才 88 个琴键", name="lab_piano",
                                 px=640, py=150, ink=style.INK_TEXT,
                                 emission=style.WHITE, emission_strength=1.0)
        self.pop(lab_piano, f7 + 8, 20)
        self.breathe(lab_piano, until=end, amount=0.02, period=70)


if __name__ == "__main__":
    OB02().render()
