"""OB12  主存太远 + 64 字节一行（f5664-5977，314 帧）

⚠ **本镜头按解说词写，不按分镜表那一栏**（coordinator 已批准，msg_7a6a851b）：
   分镜表 OB12 写的是「乱序执行与按序提交」，但该帧区间实际播的是 S43-S45：
   为什么分层 / 主存太远 / 一次搬 64 字节 / 隔壁也要。分镜表那一栏的内容
   整体错位一幕。解说词是 TTS 真产出的音频，是观众的听觉真相。
   → 本镜头用分镜表**原给 OB11 的物体**（dram / line / prefetcher / 64 B），
     一件不浪费，只是后移一幕。

节拍（全片绝对帧号）：
  S43 f5664 「为什么要分这么多层？因为主存太远了」
      5664-5718 为什么要分这么多层？  →  标题；三层小环缩到画面左侧
      5719-5757 因为主存太远了          →  f5719 DRAM 大仓库从右侧远处滑入
  S44 f5768 「而且核不是按字节取的，一次搬整整 64 字节」
      5792-5831 不是按字节取的          →  f5792 `64 B` 大字
      5850-5891 整整 64 字节             →  f5850 cache line 八格整体搬向 L3
  S45 f5902 「要了这一字节，隔壁很可能也要」
      f5902 相邻两格高亮 + 预取器脉冲（「隔壁也要」＝局部性）

事实核验（调研 §3.7 / N11 + Intel 手册）：
  · Cache line = 64 字节（AMD #57647 + Intel 手册，★★★）
  · 硬件预取器：CPU 自己猜下一步要哪几行，提前搬来（调研 §3.7，AMD #57647）
  · 主存 DRAM：**只画「远处的大片」，不标任何延迟数字**
    （调研 §3.5 把 DRAM 延迟列为「约 60-100 ns 量级【待核】」，禁止上画面）
  · 8 格 × 8 字节 = 64 字节：分镜表自建算例 #7 明确要求「8 个方块连排示意，
    不标 8×8=64 的算式」，避免与真实字节分组方式混淆 → 画面只有 8 个格子，
    不写每格多少字节

版面（屏幕行 90-630，字幕带 637-690）：
    row 152  标题（96px）
    row 300  DRAM 大仓库（右半）  /  f5719 起
    row 300  三层小环（左半，承 OB10/OB11 的 L1/L2/L3）
    row 430  cache line 八格（中下）
    row 560  `64 B` 大字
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

ROW_TITLE = 150           # 88px 墨迹 → 106-194（>100 判据）；L1 环顶 216
ROW_CACHE = 368              # 环心：L3 上缘 216，标题墨迹底 194，留 22px
COL_L3 = 340                 # L3 小环中心列（半径 152 → 188-492）
COL_DRAM = 1000              # DRAM 中心列
ROW_LINE = 570               # cache line 行（环下缘 520 之下、字幕带 637 之上）
ROW_64B = 318
LINE_CELLS = 8
LINE_CELL_PX = 46
LINE_GAP_PX = 6


class OB12(TimedScene):
    span = ["S43", "S44", "S45"]


    def _ring(self, name, radius_px, col, row, strength=0.25):
        p = self.proj()
        ppu = p.px_per_unit(0.0)
        x, _, z = p.to_world(col, row)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=radius_px / ppu, minor_radius=4.0 / ppu,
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
        f_why = tl.frame_of("S43")            # 5664 为什么要分这么多层
        f_far = tl.frame_of("S43.c3")         # 5719 因为主存太远了
        f_bytes = tl.frame_of("S44.c2")       # 5832 一次搬
        f_move = tl.frame_of("S44.c4")        # 5850 整整 64 字节
        f_next = tl.frame_of("S45")           # 5902 要了这一字节
        f_end = tl.end_of("S45")              # 5977

        # ---- 标题 ----
        title = self.caption("为什么要分这么多层？", name="title",
                            px=640, py=ROW_TITLE, ink=88)
        # 本镜首帧就是 S43 起点（前面无同镜内容），故标题/环/核心
        # 首帧即满尺寸在位，不做入场缩放。
        self.breathe(title, until=f_end, amount=0.012, period=70)

        # ---- 左侧：三层小环（承接 OB10/OB11 的 L1/L2/L3）----
        rings = []
        for i, (nm, r) in enumerate((("s_l1", 64), ("s_l2", 108), ("s_l3", 152))):
            ob = self._ring(nm, r, COL_L3, ROW_CACHE, strength=0.22)
            pass   # 首帧即在位
            self.breathe(ob, until=f_move - 6, amount=0.012, period=80)
            rings.append(ob)
        core = self.plate("s_core", px=COL_L3, py=ROW_CACHE, w_px=52, h_px=52,
                          thickness=0.08, emission=style.PURPLE,
                          emission_strength=0.8)

        self.breathe(core, until=f_move - 6, amount=0.03, period=50)

        # ---- f5719 DRAM 大仓库：从右侧远处滑入（慢，示「远」）----
        dram = self.plate("dram", px=COL_DRAM, py=ROW_CACHE - 20,
                          w_px=300, h_px=150, thickness=0.10,
                          color=style.DIM, emission=style.DIM,
                          emission_strength=0.10)
        dram_x = dram.location[0]
        # 起点再右 300px（画面外），40 帧滑入
        far_x = p.to_world(COL_DRAM + 520, ROW_CACHE)[0]
        base = self._base_scale(dram)
        f0 = self.to_scene_frame(f_far)
        dram.location = (far_x, dram.location[1], dram.location[2])
        dram.keyframe_insert(data_path="location", frame=f0)
        dram.scale = tuple(b * 0.55 for b in base)
        dram.keyframe_insert(data_path="scale", frame=f0)
        dram.location = (dram_x, dram.location[1], dram.location[2])
        dram.keyframe_insert(data_path="location", frame=f0 + 40)
        dram.scale = tuple(base)
        dram.keyframe_insert(data_path="scale", frame=f0 + 40)
        self._smooth(dram, "location", f0 + 40)
        self._smooth(dram, "scale", f0 + 40)
        self._set_tail(dram, f0 + 40)
        self.breathe(dram, until=f_end, amount=0.010, period=90)

        # ⚠ 标签不能放 DRAM 板上：板是 style.DIM 灰，DIM 字压在同色板上等于隐形
        #    （实测 f5860 该行有墨迹但读不出来）。改放板下方、并用紫色强调。
        # DRAM 内部的存储行（3 道横线）：纯灰方块读成「一块砖」，加了行线才读成
        # 「一片一片的存储阵列」。分镜表要求「远处的大仓库」，不标任何行数/容量。
        for i in range(3):
            ln = self.plate(f"dram_row_{i}", px=COL_DRAM,
                            py=ROW_CACHE - 36 + i * 36, w_px=282, h_px=3,
                            thickness=0.06, color=style.BLACK,
                            emission=style.BLACK, emission_strength=0.0,
                            depth_y=-0.10)
            ln.visible_shadow = False
            self.enter(ln, f_far + 30, 12)

        dram_lbl = self.caption("主存 DRAM", name="lbl_dram", px=COL_DRAM,
                                py=ROW_CACHE - 128, ink=style.INK_SMALL,
                                color=style.PURPLE, emission=style.PURPLE,
                                emission_strength=0.20)
        self.enter(dram_lbl, f_far + 30, 18)
        self.breathe(dram_lbl, until=f_end, amount=0.015, period=65)

        # 环标签 L1/L2/L3：`为什么要分这么多层` 这句话，画面必须让「三层」可读
        # （三环本身只有同心圆，不标注读不出是 L1/L2/L3）。放环外右侧一列。
        # 环标签：环外右侧一竖列 + 顶部一行「由内到外」。
        # ⚠ 三环同心，任何「按半径散开」的尝试都会让标签压在环体上（实测 L1/L2/L3
        #   叠成一团、或被白线穿字）。同心环的层级只能靠**有序列表**表达。
        head = self.caption("由内到外", name="lbl_layers_head", px=580, py=262,
                            ink=26, color=style.DIM)
        self.breathe(head, until=f_end, amount=0.012, period=70)
        for i, txt in enumerate(("L1", "L2", "L3")):
            lb = self.caption(txt, name=f"lbl_layer_{i}", px=574,
                              py=318 + i * 64, ink=38, color=style.DIM)
            self.breathe(lb, until=f_end, amount=0.012, period=70)

        # ---- f5832 `64 B` 大字 ----
        big64 = self.caption("64 B", name="big_64b", px=548, py=ROW_LINE,
                             ink=60, color=style.WHITE,
                             emission=style.PURPLE, emission_strength=0.5)
        # 首帧（5664）画面偏空（实测墨迹 5.00% 贴判据线）：64 B 从 40% 起淡入，
        # 到 S44「一次搬 20 帧」正好满格 —— 先立住「64 字节」这个概念，
        # S44 再来解释它怎么搬，语义上更顺。
        self.breathe(big64, until=f_end, amount=0.012, period=60)
        self.breathe(big64, until=f_end, amount=0.012, period=60)

        # ---- f5850 cache line：八格整体从 DRAM 搬向 L3 ----
        cells = []
        total_w = LINE_CELLS * LINE_CELL_PX + (LINE_CELLS - 1) * LINE_GAP_PX
        x_start = COL_DRAM - total_w / 2 + LINE_CELL_PX / 2
        for i in range(LINE_CELLS):
            cxp = x_start + i * (LINE_CELL_PX + LINE_GAP_PX)
            # 8 格首帧就在位：右半画面若空着等 DRAM 入场，首帧只剩左侧三个环
            # （实测墨迹 2.67% ≪ 5%）。一行 cache line 本来就是缓存的既存物，
            # 不是「等到 64 字节那句话才出现」。
            cell = self.plate(f"line_{i}", px=cxp, py=ROW_LINE,
                              w_px=LINE_CELL_PX, h_px=LINE_CELL_PX,
                              thickness=0.07, color=style.WHITE,
                              emission=style.PURPLE,
                              emission_strength=0.55)
            cells.append(cell)

        # 整体位移：从 DRAM 列搬到 **L3 环内**（40 帧，「一次搬 64 字节」）。
        # ⚠ 只横向搬到同一行（row 556）会落在环**下方**，读成「一行方块往左挪了」，
        #   没有「进缓存」的意思。目标必须是环心行，并同时缩到 0.55，让整行
        #   （424px → 233px）能装进 L3 环（内径 248px）。
        # ⚠ 偏移必须在改写任何 cell.location **之前**算好：循环里若先改 cells[3]，
        #   后面的 cell 拿到的参考点已经变成目标位置，整行会撕裂成两截（实测）。
        # 落点：整行搬到**环下方正中**（col 640, row 556），并缩到 0.62（263px 宽）。
        # ⚠ 不把整行塞进 r=124 的环里：一字排开 424px 的长条无论怎么缩都会压穿
        #   环体（实测压成 2×4 又撞上 L1/L2 内环，画面读成一团白块）。
        #   让整行停在环下方、由 L3 环脉冲表示「被它收下了」，语义同样成立且干净。
        # 整行从 DRAM 下方搬到 L3 环下方（col 340），缩到 0.5。
        # ⚠ 只把每格 scale 减半不够：格心不动，行距仍是 52px，缩完就变成一串
        #   「虚线点」（实测 f5977 读成一条虚线而不是一行 8 格）。位移与间距必须
        #   一起减半：tgt = mid_new + offset * 0.5。
        offs = [c.location[0] - cells[3].location[0] for c in cells]
        mid_new = p.to_world(COL_L3, ROW_LINE)[0]
        for cell, off in zip(cells, offs):
            fx = self.to_scene_frame(f_move)
            cell.keyframe_insert(data_path="location", frame=fx)
            cell.location = (mid_new + off * 0.5, cell.location[1],
                             cell.location[2])
            cell.keyframe_insert(data_path="location", frame=fx + 40)
            self._smooth(cell, "location", fx + 40)
            self._set_scaled(cell, 1.0, fx, smooth=False)
            self._set_scaled(cell, 0.5, fx + 40)
            self._set_tail(cell, fx + 40)

        # 64 B 跟随整行搬到 L3 下方左侧（不跟随会留在原地变成孤立残字，实测 f5977）
        f64 = self.to_scene_frame(f_move)
        big64.keyframe_insert(data_path="location", frame=f64)
        big64.location = p.to_world(110, ROW_LINE)
        big64.keyframe_insert(data_path="location", frame=f64 + 40)
        self._smooth(big64, "location", f64 + 40)
        self._set_scaled(big64, 1.0, f64, smooth=False)
        self._set_scaled(big64, 0.66, f64 + 40)
        self._set_tail(big64, f64 + 40)

        # 搬完后 L3 环脉冲（「落进 L3」）
        self.emis(rings[2], [(f_move + 40, 0.22), (f_move + 52, 1.30),
                             (f_move + 74, 0.22)])

        # ---- f5902 「要了这一字节，隔壁很可能也要」----
        # 第 3、4 格高亮（相邻两格），预取器脉冲
        # ⚠ 白块提高白 emission 看不出区别（早已削顶 255）。必须改 Base Color。
        for idx in (6, 7):
            ob = cells[idx]
            bsdf = style._bsdf(ob.data.materials[0])
            fr = self.to_scene_frame(f_next)
            for nm, a, b in (("Base Color", style.WHITE, style.PURPLE),
                             ("Emission Color", style.WHITE, style.PURPLE)):
                bsdf.inputs[nm].default_value = a
                bsdf.inputs[nm].keyframe_insert(data_path="default_value", frame=fr)
                bsdf.inputs[nm].default_value = b
                bsdf.inputs[nm].keyframe_insert(data_path="default_value", frame=fr + 10)
        pref = self.plate("prefetcher", px=520, py=ROW_LINE,
                          w_px=58, h_px=58, thickness=0.08,
                          emission=style.PURPLE, emission_strength=1.0)
        self.enter(pref, f_next - 24, 16)
        self.emis(pref, [(f_next, 1.0), (f_next + 16, 1.8), (f_next + 40, 1.0)])
        self.breathe(pref, until=f_end, amount=0.05, period=45)
        # 预取器 → 第 5 格（idx 4）的连线：让「它就是替隔壁那一行提前备料」可见。
        link = self.plate("pref_link", px=470, py=ROW_LINE, w_px=34, h_px=4,
                          thickness=0.05, color=style.PURPLE,
                          emission=style.PURPLE, emission_strength=0.5,
                          depth_y=-0.10)
        link.visible_shadow = False
        self.enter(link, f_next - 10, 12)
        pref_lbl = self.caption("预取器", name="lbl_pref", px=650,
                                py=ROW_LINE, ink=36,
                                color=style.PURPLE, emission=style.PURPLE,
                                emission_strength=0.20)
        self.enter(pref_lbl, f_next - 16, 16)
        self.breathe(pref_lbl, until=f_end, amount=0.02, period=55)


if __name__ == "__main__":
    OB12().render()
