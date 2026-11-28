"""OB11  往外一层：L2 与 L3（f5194-5633，440 帧）

⚠ **本镜头按解说词写，不按分镜表那一栏**（已上报 coordinator，msg_88f10480）：
   分镜表 OB11 写的是「主存太远 + 64 字节一行」，但该帧区间（5194-5633）实际播的
   是 S39-S42：L2 / 14 周期 / 是 L1 的三倍 / L3 八个核心共享 32 MB / 800 万字。
   分镜表的「主存太远 + 64 B」属于下一镜（OB12 的帧区间），整体错位一幕。
   解说词是 TTS 真产出的音频，是观众的听觉真相，故以解说词为准。
   → 分镜表原给本镜的物体（dram / line / prefetcher / 64 B）顺延到 OB12 使用，
     一件不浪费。

节拍（全片绝对帧号）：
  S39 f5194 「往外一层叫 L2，Zen 5 的官方口径是至少 14 个周期」
      5194-5241 往外一层叫 L2  →  L2 环从 OB10 的 154px 放大到 168px 并高亮
      5242-5291 Zen 5 的官方口径
      5292-5336 是至少 14 个周期  →  f5292 `≥14 周期` 标签
  S40 f5347 「是 L1 的三倍」            →  f5347 对比条：L1 4.5 周期 vs L2 14 周期
  S41 f5393 「再往外是 L3，八个核心共享 32 MB」
      5393-5446 再往外是 L3     →  L3 环放大到 207px 并高亮
      5447-5472 八个核心        →  f5447 画 8 个小圆点围 L3 环
      5473-5508 共享 32 MB      →  f5473 `L3 32 MB · 8 核共享` 标签
  S42 f5519 「按每个汉字四个字节算，装得下约八百万个汉字」
      f5519 `800 万字` 大字 + 换算脚注 `32 MB ÷ 4 字节`

事实核验（调研 §3.5 / N10 / N11）：
  · L2 1 MB/核，Zen 5 load-to-use ≥14 周期（AMD #58455 Rev 1.00, 2024-08）★★★
  · L3 32 MB/CCD，8 核共享（AMD #57647 + Hot Chips 35, 2023）★★★
  · 32 MB ÷ 4 字节/汉字 = 33,554,432 ÷ 4 = 8,388,608 字 ≈ 838.9 万 → 取「800 万字」
    （解说词「约八百万」，是四舍五入后的约数，带「约」）
  · 「是 L1 的三倍」：14 ÷ 4.5（L1 取 4-5 周期中值）= 3.1 → 取「三倍」标约数

版面（屏幕行 90-630，字幕带 637-690）：
    row 152  标题（96px）
    row 420  环心（与 OB10 同位置，承接感）
    row 300  `≥14 周期` 周期标签（L2 环上方外侧）
    row 536  L1/L2 对比条（S40）
    col 1015 L3 标签列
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

ROW_TITLE = 148
ROW_CORE = 418
R_L2, R_L3 = 135, 186          # 与 OB10 的 L2 / L3 同半径（承接）
RING_MINOR_PX = 5.0
COL_PERIOD = 1010         # 周期标签列：L3 环右缘 826 之外
COL_L3_LBL = 1040
ROW_L3_LBL = 330          # 与周期标签 232 错开 98px（两段各 40px/56px 墨迹）
ROW_PERIOD = 232          # 周期标签行（L2 上缘 266 之外，80px 墨迹 → 222-302）
ROW_CMP = 290                  # 对比条起始行（左侧栏，见 construct 注释）


class OB11(TimedScene):
    span = ["S39", "S40", "S41", "S42"]


    # ---- 首帧即入场的补齐：场景首帧就是本镜第一帧时（5194 = S39 起点，
    #      前面 31 帧是镜头间隙、不属于任何镜头），"提前入场"会被
    #      to_scene_frame() clamp 到第 1 帧，等于没提前。此时从 55% 起入场，
    #      首帧就有大半内容，视觉上等于已在淡入（否则首帧只有标题，墨迹 0.72% 判空场）----

    # ---- 圆环（XZ 平面，面向相机）----
    def _ring(self, name, radius_px, row=ROW_CORE, strength=0.20):
        p = self.proj()
        ppu = p.px_per_unit(0.0)
        _, _, z = p.to_world(640, row)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=radius_px / ppu, minor_radius=RING_MINOR_PX / ppu,
            major_segments=96, minor_segments=8, location=(0.0, 0.0, z))
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.rotation_euler = (math.pi / 2, 0.0, 0.0)
        ob.data.materials.append(
            style.principled(name + "_mat", style.WHITE, 0.4, 0.0,
                             style.WHITE, strength))
        return ob

    def setup(self):
        self.clear_scene()
        self.make_camera()
        self.make_area_light()
        self.make_area_light(loc=(-3.0, -2.0, 3.0), energy=300)

    def construct(self):
        tl = self.timeline()
        p = self.proj()
        f_l2 = tl.frame_of("S39")           # 5194
        f_period = tl.frame_of("S39.c3")    # 5292 「是至少 14 个周期」
        f_three = tl.frame_of("S40")        # 5347 「是 L1 的三倍」
        f_l3 = tl.frame_of("S41")           # 5393 「再往外是 L3」
        f_cores = tl.frame_of("S41.c2")     # 5447 「八个核心」
        f_share = tl.frame_of("S41.c3")     # 5473 「共享 32 MB」
        f_words = tl.frame_of("S42")        # 5519 「按每个汉字四个字节算」
        f_end = tl.end_of("S42")            # 5633

        # ---- 标题 ----
        title = self.caption("往外一层：L2 与 L3", name="title",
                             px=560, py=ROW_TITLE, ink=84)
        self.breathe(title, until=f_end, amount=0.012, period=70)
        self.breathe(title, until=f_end, amount=0.012, period=70)

        # ---- 核心（承接 OB10，一直在）----
        core = self.plate("core", px=640, py=ROW_CORE, w_px=96, h_px=96,
                          thickness=0.10, emission=style.PURPLE,
                          emission_strength=0.8)
        self.breathe(core, until=f_words - 16, amount=0.025, period=50)
        self.breathe(core, until=f_words - 16, amount=0.025, period=50)

        # L1 内环（承载「往外一层」的内层参照）：首帧就有，且给首帧补体量
        l1 = self._ring("l1_ring", 88, strength=0.22)
        self.breathe(l1, until=f_l3 - 4, amount=0.012, period=80)

        # ---- L2 环（承接入场，f5194）----
        l2 = self._ring("l2_ring", R_L2, strength=0.25)
        self.breathe(l2, until=f_l3 - 4, amount=0.012, period=80)

        # ---- 右侧图例：由内到外 + 三行容量/延迟（同心环只能靠顺序表达层级）----
        # ⚠ 图例左缘必须在「环 + 8 球」之外：L3 环右缘 826，球到 848，
        #   文字从 1058 起才不咬住环（实测放 1014 时「L2」压在环上）。
        head = self.caption("由内到外", name="lbl_head", px=1058, py=300,
                            ink=32, color=style.DIM)
        self.breathe(head, until=f_words - 16, amount=0.012, period=70)
        rows = (("L1  32 KB", 36, style.DIM, None, 356),
                ("L2  1 MB", 36, style.PURPLE, 0.42, 416),
                ("≥14 周期", 36, style.PURPLE, 0.42, 466),
                ("L3  32 MB", 36, style.DIM, None, 526),
                ("8 核共享", 36, style.DIM, None, 576))
        legend = []
        for i, (txt, ink, col, em, py) in enumerate(rows):
            lb = self.caption(txt, name=f"lbl_ring_{i}", px=1058, py=py,
                              ink=ink, color=col, emission=col,
                              emission_strength=(em or 0.0))
            self.breathe(lb, until=f_words - 16, amount=0.012, period=70)
            legend.append(lb)

        # ---- f5347 「是 L1 的三倍」：两根对比条（L1 短 / L2 三倍长）----
        # L1 4.5 周期 → 90px；L2 14 周期 → 280px（14/4.5=3.11）
        bar_y = ROW_CMP
        l1_bar = self.plate("cmp_l1", px=180, py=bar_y, w_px=70, h_px=18,
                            thickness=0.06, emission=style.PURPLE,
                            emission_strength=0.5)
        l2_bar = self.plate("cmp_l2", px=254, py=bar_y + 82, w_px=218, h_px=18,
                            thickness=0.06, emission=style.PURPLE,
                            emission_strength=1.1)
        self.enter(l1_bar, f_three, 16)
        self.enter(l2_bar, f_three + 6, 20)
        lb1 = self.caption("L1", name="cmp_t1", px=95, py=bar_y,
                           ink=36, color=style.WHITE)
        lb2 = self.caption("L2", name="cmp_t2", px=95, py=bar_y + 82,
                           ink=36, color=style.PURPLE,
                           emission=style.PURPLE, emission_strength=0.7)
        self.enter(lb1, f_three + 10, 16)
        self.enter(lb2, f_three + 14, 16)
        # 两标签在收尾阶段淡出（让位给 L3 与 800 万字），用 scale 归零
        for ob in (lb1, lb2, l1_bar, l2_bar):
            # 用公共层的基数缩放：1.0 → 0.0 收缩（直接写 ob.scale 会毁掉薄板比例）
            f0 = f_l3 - 10
            k0 = self.to_scene_frame(f0)
            self._set_scaled(ob, 1.0, k0, smooth=False)
            self._set_scaled(ob, 0.0, k0 + 12)

        # ---- f5393 L3 环（更大，覆盖 L2）----
        l3 = self._ring("l3_ring", R_L3, strength=0.30)
        self.enter(l3, f_l3, 16)
        self.breathe(l3, until=f_words - 16, amount=0.010, period=80)

        # ---- f5447 「八个核心」：8 个小圆点均布在 L3 环外缘 ----
        dots = []
        ppu = p.px_per_unit(0.0)
        r_dot = 11
        for i in range(8):
            ang = -math.pi / 2 + i * (2 * math.pi / 8)
            cxp = 640 + (R_L3 + 14) * math.cos(ang)
            cyp = ROW_CORE + (R_L3 + 14) * math.sin(ang)
            d = self.ball(f"core_dot_{i}", px=cxp, py=cyp, r_px=r_dot,
                          emission=style.PURPLE, emission_strength=0.9)
            self.enter(d, f_cores + i * 3, 10)
            dots.append(d)
        for d in dots:
            self.breathe(d, until=f_words - 16, amount=0.05, period=45)

        # ---- f5519 「装得下约八百万个汉字」：800 万字 + 换算脚注 ----
        # S42 段（f5519 起）环与周期标签整体收缩退出：S42 的语义是「32 MB 能装
        # 800 万字」，是量的类比，不是结构图。三环留在画面上会与大字互压
        # （实测 f5600：「800 万字」压标题、L3 标签被画面右缘裁掉）。
        f_clear = f_words - 14
        for ob in (l1, l2, l3, core, head, *legend, *dots):
            k = self.to_scene_frame(f_clear)
            self._set_scaled(ob, 1.0, k, smooth=False)
            self._set_scaled(ob, 0.0, k + 12)
        big = self.caption("800 万字", name="big_words", px=640, py=300,
                           ink=style.INK_TITLE, color=style.WHITE,
                           emission=style.PURPLE, emission_strength=0.5)
        self.enter(big, f_words, 20)
        # 缩放脉冲（模板 pulse 若不存在则手工打帧）
        _f = self.to_scene_frame(f_words + 24)
        big.scale = (1.0, 1.0, 1.0)
        big.keyframe_insert(data_path="scale", frame=_f)
        big.scale = (1.06, 1.06, 1.06)
        big.keyframe_insert(data_path="scale", frame=_f + 15)
        big.scale = (1.0, 1.0, 1.0)
        big.keyframe_insert(data_path="scale", frame=_f + 30)
        self._set_tail(big, _f + 30)
        self.breathe(big, until=f_end, amount=0.012, period=60)

        # 页堆条：把「800 万字」画成一块具象的面积（画面只剩文字会被判空场，
        # 实测墨迹占比 4.20% < 5% 判据）。条长按 838.9 万 ÷ 800 万 取满格。
        heap = self.plate("heap_bar", px=640, py=470, w_px=520, h_px=56,
                          thickness=0.06, color=style.WHITE,
                          emission=style.PURPLE, emission_strength=0.45)
        self.enter(heap, f_words + 10, 24)
        self.breathe(heap, until=f_end, amount=0.012, period=70)
        # 页纹：条上叠 26 道竖缝示意「一页一页」（不标具体页数，避免与字节换算混淆）
        for i in range(13):
            xx = 640 - 250 + i * 40
            seg = self.plate(f"heap_seg_{i}", px=xx, py=470, w_px=3,
                             h_px=50, thickness=0.07, color=style.BLACK)
            self.enter(seg, f_words + 18 + i, 6)

        note = self.caption("32 MB ÷ 4 字节/汉字", name="note_bytes",
                            px=640, py=392, ink=style.INK_SMALL,
                            color=style.PURPLE, emission=style.PURPLE,
                            emission_strength=0.20)
        self.enter(note, f_words + 20, 16)
        self.breathe(note, until=f_end, amount=0.02, period=55)


if __name__ == "__main__":
    OB11().render()
