"""OB04  核心排：24 个车间，两种活法

分镜：f1769-2371（603 帧）。物体 die_big / p_cores（8） / e_cores（16） /
power_bar / 三个标签。

⚠ 分镜注意「P 核 / E 核只用颜色与自发光区分，不用形状区分」——两者同 plate()
   同尺寸，只有材质不同。

版面（屏幕像素，内容区 90–630、字幕带 637–690）：
   py 150       标题
   py 186–522   大裸片基板（900×336）
   py ~270      P 核 8 个（74px）
   py ~330/380  组标签（基板内上下排之间的空档）
   py ~470      E 核 16 个（42px）
   py 566       总功率条（14px 高）
   py 606       频率标签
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

PURPLE_BODY = (0.15, 0.10, 0.30, 1.0)
CORE_GREY = (0.30, 0.32, 0.38, 1.0)     # E 核底（DIM 与基板太接近，分不出层次）


class OB04(TimedScene):
    span = ["S14", "S15", "S16", "S17"]

    # ---------- 动作薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走 `_set_scaled` 保非等比；直接写 scale=(v,v,v) 会撑掉 plate 比例。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def front(self, body, name, px, py, ink, depth_y=-0.30, **kw):
        """贴在基板**前方**的文字。

        ⚠ 深度公式 d=(y−CAM_Y)·sinθ − (z−CAM_Z)·cosθ：**y 越正越远**。
        基板占 y∈±0.08，文字在 depth_y=0 时被整片遮死（实测对象在、scale=1、
        hide=False，画面里完全看不到）。必须给 depth_y < −0.16 才挡得住。
        """
        ob = self.caption(body, name=name, px=px, py=py, ink=ink,
                          depth_y=depth_y, **kw)
        # ⚠ 文字**不能投影**：面光在 (3,-2,5)，文字在基板前方（y=-0.30）时，
        #   它会在基板上投出一份**字形形状的阴影**，读成「叠了两层字」
        #   （实测 f2027「8 个干重活」的影子落在 E 核那排，像脏污）。
        ob.visible_shadow = False
        return ob

    def grow_x(self, ob, f0, dur):
        """沿 +X 从 0 长到全长（网格原点须在左端），保留非等比。

        ⚠ 起点前一帧必须**三轴全收成 0**：只收 X 时 y/z 仍是满高，零宽度网格
          在画面上留一条 1–2px 竖条（实测 OB02/OB04 首帧 x194 处那条紫线，
          就是「还没对话」的 power_bar）。
        """
        base = tuple(ob["vc_base_scale"])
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
        f14 = F("S14")     # 1769 标题「没有花在更快上」
        f15 = F("S15")     # 1851 die_big + P 核逐列
        f16 = F("S16")     # 1963 E 核逐列
        f17 = F("S17")     # 2190 脉冲 + power_bar
        end = tl.end_of("S17")     # 2371
        p = self.proj()

        # --- 标题 ---
        # ⚠ py 从 150 上移到 132：ink=80 时下界 = 132+40 = 172，
        #   die_big 上界 186 → 留 14px。实测 py=150 时下界 190.4 压入 4.4px。
        title = self.caption("没有花在更快上", name="title", px=640, py=132,
                             ink=style.INK_LABEL, emission=style.WHITE,
                             emission_strength=1.0)
        # ⚠ 首帧必须可见：offset=1768 ⇒ f14=1，入场起点只能跨在首帧之前
        #   （公共层已去掉 to_scene_frame 的 max(1,…) 钳制，负帧可正常求值）。
        #   这里 f14−8 起 0.72 → f14 落定 1.0，实测首帧占比 31%。
        self.key(title, [(f14 - 8, 0.72), (f14, 1.0)])
        self.breathe(title, until=end, amount=0.02, period=70)

        # --- 大裸片基板（900×336，py 186–522）---
        DB_L, DB_R, DB_T, DB_B = 190, 1090, 186, 522
        die = self.plate("die_big", px=640, py=(DB_T + DB_B) / 2,
                         w_px=DB_R - DB_L, h_px=DB_B - DB_T, thickness=0.16,
                         color=(0.34, 0.36, 0.42, 1.0))
        self.key(die, [(f14 - 30, 0.86), (f14, 1.0)])
        self.breathe(die, until=end, amount=0.012, period=90)

        # --- 8 个 P 核（上排，紫强调）---
        PW, GAP = 74, 22
        py_p = (DB_T + DB_B) / 2 - 84
        p_cores = []
        for i in range(8):
            ob = self.plate(f"p_core_{i}", px=DB_L + 78 + i * (PW + GAP),
                            py=py_p, w_px=PW, h_px=PW, thickness=0.22,
                            color=PURPLE_BODY, emission=style.PURPLE,
                            emission_strength=0.9)
            p_cores.append(ob)

        # --- 16 个 E 核（下排，同尺寸同类形状，只差颜色与自发光）---
        # ⚠ 16 个 E 核必须收进基板内（die x 186-1094，可用 264..1084 = 820px）。
        #   原 EW=42/EGAP=12 → 总宽 852，右界 1116，超出 22px。
        #   保持 EGAP=12（这个间距渲出来有清晰缝隙），把 EW 缩到 40：
        #   16*40 + 15*12 = 820，右界正好 1084。
        #   （别用 EGAP=5~8：plate 的 bound_box 含厚度与 3.7° 倾斜，投影比名义
        #     宽 6px，间距小于 8px 时渲出来相邻方块会粘连成一片。）
        EW, EGAP = 40, 12
        py_e = (DB_T + DB_B) / 2 + 88
        e_cores = []
        for i in range(16):
            ob = self.plate(f"e_core_{i}", px=DB_L + 74 + i * (EW + EGAP),
                            py=py_e, w_px=EW, h_px=EW, thickness=0.22,
                            color=CORE_GREY)
            e_cores.append(ob)

        for i, ob in enumerate(p_cores):          # P 核逐列（每列 4 帧）
            self.key(ob, [(f15 + i * 4, 0.0), (f15 + i * 4 + 12, 1.0)])
            self.breathe(ob, until=end, amount=0.03, period=60)
        for i, ob in enumerate(e_cores):          # E 核逐列（每列 3 帧）
            self.key(ob, [(f16 + i * 3, 0.0), (f16 + i * 3 + 10, 1.0)])
            self.breathe(ob, until=end, amount=0.03, period=60)

        # --- 组标签：放基板内部 P/E 两排之间的空档，并向相机前移 ---
        lab_p = self.front("8 个干重活", "lab_p", px=640, py=330,
                           ink=style.INK_SMALL, color=style.PURPLE,
                           emission=style.PURPLE, emission_strength=0.55)
        self.key(lab_p, [(f16, 0.0), (f16 + 18, 1.0)])
        self.breathe(lab_p, until=end, amount=0.03, period=65)

        lab_e = self.front("16 个干轻活", "lab_e", px=640, py=380,
                           ink=style.INK_SMALL, emission=style.WHITE,
                           emission_strength=1.0)
        self.key(lab_e, [(f16 + 6, 0.0), (f16 + 24, 1.0)])
        self.breathe(lab_e, until=end, amount=0.03, period=65)

        # ⚠ py 606 时实测墨迹到第 625 行，正好压在「字幕带上方 5px 守卫线」
        #   （625-636）上；名义 ink 47 的中心本应到 629.5，拉丁字形墨迹比 CJK
        #   矮（G9），实际只到 625。上移 6px 留出干净间隙（实测 584-619）。
        lab_ghz = self.caption("4.06 GHz / 2.75 GHz", name="lab_ghz", px=640,
                               py=600, ink=style.INK_SMALL,
                               emission=style.WHITE, emission_strength=1.0)
        self.key(lab_ghz, [(f16 + 30, 0.0), (f16 + 48, 1.0)])
        self.breathe(lab_ghz, until=end, amount=0.02, period=70)

        # --- f2190：P 核 emission 0.9→1.6 脉冲（30 帧），E 核 0→0.3 ---
        for ob in p_cores:
            self.emis(ob, [(f17 - 1, 0.9), (f17 + 15, 1.6), (f17 + 30, 0.9)])
        for ob in e_cores:
            self.emis(ob, [(f17 - 1, 0.0), (f17 + 15, 0.0), (f17 + 30, 0.3)])

        # --- f2190+40：power_bar 长度 0→满（40 帧 draw-on）---
        PB_L, PB_R, PB_PY, PB_H = DB_L + 12, DB_R - 12, 566, 14
        bar = self.plate("power_bar", px=(PB_L + PB_R) / 2, py=PB_PY,
                         w_px=PB_R - PB_L, h_px=PB_H, thickness=0.22,
                         color=PURPLE_BODY, emission=style.PURPLE,
                         emission_strength=1.0)
        # ⚠ plate() 是「size=1.0 立方体 + ob.scale 撑到目标像素」，
        #   所以网格局部坐标是 ±0.5。draw-on 只需把左面挪到对象原点：
        #   平移 +0.5（局部），不是平移 halfwidth_px/ppu（那会再被 scale 乘一遍，
        #   实测 power_bar 被推到世界 x≈−1.8 之外、画面里只剩一条黑缝）。
        bar.data.transform(Matrix.Translation((0.5, 0, 0)))
        bar.location = p.to_world(PB_L, PB_PY)
        self.grow_x(bar, f17 + 40, 40)
        self.breathe(bar, until=end, amount=0.02, period=70)


if __name__ == "__main__":
    OB04().render()
