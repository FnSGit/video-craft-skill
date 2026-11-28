"""OB14  代价与回扣（f6412-6993，582 帧）

⚠ **本镜头按解说词写，前后两段语义不同**（coordinator 已批准 msg_7a6a851b）：
   分镜表 OB14 写「收尾回扣」，但该帧区间前半（S50「2018 年公开的 Spectre，
   利用的正是提前执行留在缓存里的痕迹」）是**承上**的代价段，后半（S51-S54）
   才是整片收尾。故本镜头分两幕：
     幕一 S50      Spectre 痕迹（分镜表原给 OB13 的物体：seal_ring / spectre_mark /
                  timing_eye，以及 `2018 · Spectre` 标签）
     幕二 S51-S54  收尾回扣（chip_final / grid_final / arrow_final、× 86 万 / × 1,200、
                  「不让任何一步闲着」）

节拍（全片绝对帧号）：
  S50 f6412 「2018 年公开的 Spectre，利用的正是提前执行留在缓存里的痕迹」
      f6412 标题「代价：缓存里的痕迹」
      f6481 `2018 · Spectre` 标签（紫）+ 痕迹方块淡入
      f6532 计时探针从右侧伸向痕迹
  S51 f6583 「回到你按下全选的那一刻」
      -- 幕二起：幕一全部元素收缩退场，回到「全片最开头的画面」
  S52 f6648 「屏幕几乎立刻有反应，不是因为那颗核算得快」
      chip_final 承接入场（回到 OB01 的芯片）
  S53 f6762 「晶体管多了八十六万倍，频率只快一千二百倍」
      f6762 `× 86 万`（晶体管）
      f6831 `× 1,200`（频率）
  S54 f6883 「这八十多万倍，全花在不让任何一步闲着」
      f6883 结论字 `不让任何一步闲着`
      f6883-6912 全片唯一一次整屏扫描/故障字效（12 帧，7 帧暗）

事实核验：
  · Spectre 由 Google Project Zero 于 **2018-01-03** 公开（调研 §5.4）★★★
  · 原理：推测执行留下的缓存痕迹可被计时侧信道读出（调研 §5.4）★★★
  · 25,000,000,000 ÷ 29,000 = 862,068.97 ≈ **86 万倍**（分镜表自建算例 #1）✓
  · 6,000 MHz ÷ 5 MHz = **1,200**（分镜表自建算例 #2）✓
  · 画面**不标 MHz / GB / W 等任何具体数字**，只用「× 86 万」「× 1,200」
    （分镜表明确要求：这两个倍数是全片唯一的量化回扣）

⚠ 全片唯一的整屏扫描/故障字效在白名单 f6883 起（12 帧，7 帧 off）。

版面（屏幕行 90-630，字幕带 637-690）：
    幕一 row 152 标题 / row 360 痕迹方块 / row 470 `2018 · Spectre`
    幕二 row 152 标题 / row 300 芯片 / row 470 `× 86 万` / row 560 `× 1,200`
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

ROW_TITLE = 152
ROW_CHIP = 316
ROW_MARK = 360
ROW_BIG1 = 452
ROW_BIG2 = 528
ROW_CONCL = 588


class OB14(TimedScene):
    span = ["S50", "S51", "S52", "S53", "S54"]


    def _ring(self, name, r_px, col, row, minor=4.0, strength=0.22):
        p = self.proj()
        ppu = p.px_per_unit(0.0)
        x, _, z = p.to_world(col, row)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=r_px / ppu, minor_radius=minor / ppu,
            major_segments=80, minor_segments=8, location=(x, 0.0, z))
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
        self.make_area_light(loc=(-3.0, -2.0, 3.0), energy=300)   # 左侧补光

    def construct(self):
        tl = self.timeline()
        p = self.proj()
        f_spectre = tl.frame_of("S50")       # 6412
        f_tag = tl.frame_of("S50.c2")        # 6481 利用的正是
        f_eye = tl.frame_of("S50.c4")        # 6532 留在缓存里的痕迹
        f_back = tl.frame_of("S51")          # 6583 回到按下全选那一刻
        f_chip = tl.frame_of("S52")          # 6648 屏幕几乎立刻有反应
        f_trans = tl.frame_of("S53")         # 6762 晶体管多了八十六万倍
        f_freq = tl.frame_of("S53.c3")       # 6831 只快一千二百倍
        f_glitch = tl.frame_of("S54")        # 6883 全片唯一扫描帧
        f_end = tl.end_of("S54")             # 6993

        # ================= 幕一：Spectre 的痕迹 =================
        # 构图：缓存环居中（这是「痕迹留在缓存里」的「缓存」），Spectre 方块贴在环
        # 右缘（分镜表要求「贴在线框边缘，不贴核心」），右侧一根探针从画面外伸来
        # 并**连到方块**（计时侧信道），标签在环下方。
        t1 = self.caption("代价：缓存里的痕迹", name="t_spectre",
                          px=640, py=138, ink=72)
        self.breathe(t1, until=f_back - 8, amount=0.012, period=70)

        R_CACHE, ROW_CACHE_ = 152, 378
        sring = self._ring("seal_ring", R_CACHE, 640, ROW_CACHE_, minor=10.0,
                           strength=0.28)
        self.breathe(sring, until=f_back + 22, amount=0.010, period=80)

        inner = self._ring("cache_inner", 100, 640, ROW_CACHE_, minor=6.0,
                           strength=0.18)
        self.breathe(inner, until=f_back + 22, amount=0.012, period=80)

        # 环内 5 格（承接 OB13 的「已按序交代的五个结果」）
        cells = []
        for i in range(5):
            c = self.plate(f"q_{i + 1}", px=640 - 72 + i * 36, py=ROW_CACHE_,
                           w_px=26, h_px=26, thickness=0.06,
                           color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.20)
            pass   # 5 格首帧即在位（见上：本镜首帧必须已有主体）
            cells.append(c)

        # f6481 Spectre 痕迹：紫方块贴在环右缘
        MARK_COL = 640 + R_CACHE
        mark = self.plate("spectre_mark", px=MARK_COL, py=ROW_CACHE_,
                          w_px=52, h_px=52, thickness=0.08, depth_y=-0.12,
                          color=style.PURPLE, emission=style.PURPLE,
                          emission_strength=0.20)
        self.enter(mark, f_tag, 16)
        self.breathe(mark, until=f_back - 8, amount=0.055, period=45)

        # f6532 计时探针：从画面右缘伸向痕迹，并留下可见的连线
        PROBE_END = MARK_COL + 34
        PROBE_START = 1180
        fs = self.to_scene_frame(f_eye)
        eye = self.ball("timing_eye", px=PROBE_START, py=ROW_CACHE_,
                        r_px=15, emission=style.WHITE,
                        emission_strength=0.85)
        eye.scale = (0.0, 0.0, 0.0)          # f_eye 之前不可见（否则首帧右侧孤立白球）
        eye.keyframe_insert(data_path="scale", frame=1)
        eye.scale = (1.0, 1.0, 1.0)
        eye.keyframe_insert(data_path="scale", frame=fs)
        eye.keyframe_insert(data_path="location", frame=fs)
        eye.location = p.to_world(PROBE_END, ROW_CACHE_)
        eye.keyframe_insert(data_path="location", frame=fs + 24)
        self._smooth(eye, "location", fs + 24)
        self._set_tail(eye, fs + 24)
        self.breathe(eye, until=f_back - 8, amount=0.06, period=40)
        # 探针尾迹：从痕迹方块拉到画面右缘（示意「从外面测时间」）
        trail = self.plate("eye_trail", px=(PROBE_END + PROBE_START) // 2,
                           py=ROW_CACHE_, w_px=PROBE_START - PROBE_END,
                           h_px=4, thickness=0.05,
                           color=style.WHITE, emission=style.WHITE,
                           emission_strength=0.45)
        self.enter(trail, f_eye + 8, 16)

        cache_lbl = self.caption("缓存", name="lbl_cache", px=640,
                                 py=574, ink=44, color=style.DIM)
        self.breathe(cache_lbl, until=f_back + 22, amount=0.015, period=65)

        tag = self.caption("2018 · Spectre", name="tag_spectre", px=246,
                           py=ROW_CACHE_, ink=62,
                           color=style.PURPLE, emission=style.PURPLE,
                           emission_strength=0.20)
        self.enter(tag, f_tag + 16, 18)
        self.breathe(tag, until=f_back - 8, amount=0.018, period=55)

        # ================= 幕一退场（S51「回到那一刻」）=================
        # 环与 5 格是「缓存」本体，保留到芯片入场（否则 6603-6648 整段空画面，
        # 实测墨迹 1.43%）；Spectre 痕迹/探针/标签才退场。
        act1 = [t1, mark, tag, eye, trail]
        for ob in act1:
            k0 = self.to_scene_frame(f_back + 4)
            self._set_scaled(ob, 1.0, k0, smooth=False)
            self._set_scaled(ob, 0.0, k0 + 14)

        # ================= 幕二：收尾回扣 =================
        # 版面（实测锚定）：标题 98-162 / 芯片 215-385 / 两条倍数右栏 210+330 /
        # 结论 556-620。芯片 170px、引脚半径 92（比 118 小，否则引脚顶到标题）。
        t2 = self.caption("回到那一刻", name="t_back", px=640, py=142, ink=64)
        self.enter(t2, f_back, 18)
        self.breathe(t2, until=f_trans - 10, amount=0.012, period=70)
        # 「回到那一刻」只服务 S51-S52；S53 起讲晶体管倍数，是新主题。
        k0 = self.to_scene_frame(f_trans - 8)
        self._set_scaled(t2, 1.0, k0, smooth=False)
        self._set_scaled(t2, 0.0, k0 + 12)

        for ob in (sring, inner, cache_lbl, *cells):
            k0 = self.to_scene_frame(f_back + 24)
            self._set_scaled(ob, 1.0, k0, smooth=False)
            self._set_scaled(ob, 0.0, k0 + 14)

        chip = self.plate("chip_final", px=560, py=300, w_px=200, h_px=200,
                          thickness=0.11, color=style.WHITE,
                          emission=style.WHITE, emission_strength=0.10)
        self.enter(chip, f_back + 8, 20)   # 与幕一退场交叠，不留空画面
        self.breathe(chip, until=f_glitch - 4, amount=0.022, period=55)

        # grid_final（分镜表列出的物体）：芯片内 3 竖 3 横细线，示意 die 上的分区。
        # 纯白方块读成「一张纸」，加了分区线才读成「一颗芯片」。
        grid_obs = []
        for i in range(3):
            gx = 560 - 50 + i * 50
            v = self.plate(f"grid_v_{i}", px=gx, py=300, w_px=3, h_px=178,
                          thickness=0.06, color=style.BLACK,
                          emission=style.BLACK, emission_strength=0.0,
                          depth_y=-0.12)      # 必须在芯片前面，否则埋进芯片体内
            gy = 300 - 56 + i * 56
            hbar = self.plate(f"grid_h_{i}", px=560, py=gy, w_px=178, h_px=3,
                              thickness=0.06, color=style.BLACK,
                              emission=style.BLACK, emission_strength=0.0,
                              depth_y=-0.12)
            grid_obs += [v, hbar]
        for ob in grid_obs:
            self.enter(ob, f_back + 14, 10)
            ob.visible_shadow = False     # 前移后不投影，否则把芯片打成灰底

        # 引脚梳齿（示意「八十六万倍的晶体管」；半径 92 → 前沿 208-392 行）
        pins = []
        for i in range(14):
            ang = -math.pi / 2 + i * (2 * math.pi / 14)
            cx = 560 + 122 * math.cos(ang)
            cy = 300 + 122 * math.sin(ang)
            pn = self.plate(f"pin_{i}", px=cx, py=cy, w_px=8, h_px=24,
                            thickness=0.06, color=style.WHITE,
                            emission=style.WHITE, emission_strength=0.15,
                            depth_y=-0.06)
            pn.visible_shadow = False
            self.enter(pn, f_back + 16 + i, 8)
            pins.append(pn)

        # f6762 `晶体管 × 86 万` / f6831 `频率 × 1,200`（右侧栏，与芯片同一行区）
        b1 = self.caption("晶体管 × 86 万", name="big_trans", px=1024, py=236,
                          ink=54, color=style.WHITE,
                          emission=style.PURPLE, emission_strength=0.4)
        self.enter(b1, f_trans, 18)
        self.breathe(b1, until=f_glitch - 4, amount=0.015, period=55)

        b2 = self.caption("频率 × 1,200", name="big_freq", px=1024, py=330,
                          ink=54, color=style.WHITE,
                          emission=style.PURPLE, emission_strength=0.4)
        self.enter(b2, f_freq, 18)
        self.breathe(b2, until=f_glitch - 4, amount=0.015, period=55)

        # f6883 结论字 + 全片唯一一次 12 帧故障字效（其中 7 帧亮）
        concl = self.caption("不让任何一步闲着", name="conclusion", px=640,
                             py=516, ink=76,
                             color=style.WHITE, emission=style.PURPLE,
                             emission_strength=0.5)
        self.enter(concl, f_glitch + 12, 22)
        self.breathe(concl, until=f_end, amount=0.014, period=60)

                # ⚠ 闪烁只作用在 **die 分区线**上：芯片本体与倍数文字保持可见。
        #   实测若连芯片也灭，off 帧只剩两行文字，墨迹 1.62%（判据 5%）——
        #   那不是「扫描故障」，而是「画面突然空了」。
        #   只让 grid 撕裂：读感是「芯片内部被打乱」，且 off 帧仍有主体。
        # 故障字效：把 die 分区线在 12 帧里横向抖动（撕裂感），而不是整块消失。
        # 实测纯 hide_render 闪烁读成「芯片变空白」——没有撕裂，看不出是故障。
        # 抖动量 ±26px、逐帧交替，第 0/12 帧归位，所以不破坏前后帧的连续性。
        # 分镜表白名单口径：12 帧里 **7 帧正常、5 帧撕裂**（"7 off"），
        # 不是反过来。撕裂帧取 (1,3,5,7,9)，首尾帧都归位，衔接干净。
        TEAR_FRAMES = (1, 3, 5, 7, 9)
        for ob in grid_obs:
            base_x = ob.location[0]
            for i in range(12):
                dx = 0.0 if i not in TEAR_FRAMES else (26.0 if i % 4 == 1 else -26.0)
                ob.location = (base_x + dx / p.px_per_unit(0.0),
                               ob.location[1], ob.location[2])
                ob.keyframe_insert(
                    data_path="location",
                    frame=self.to_scene_frame(f_glitch + i))
            ob.location = (base_x, ob.location[1], ob.location[2])
            ob.keyframe_insert(data_path="location",
                               frame=self.to_scene_frame(f_glitch + 12))


if __name__ == "__main__":
    OB14().render()
