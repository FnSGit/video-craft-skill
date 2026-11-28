"""OB10 三层架子：L1 / L2 / L3（分镜表 OB10，f4567-5163，597 帧）。

第 4 章「等待的代价」开篇。节拍（全片绝对帧号，从 timeline 取）：
  S35 f4567 标题「很大一块面积是用来存的」
  S36 f4699 三个环由内而外逐个入场（每个 16 帧）
  S37 f4823 book 从 L1 环取到 core（24 帧）+ L1 环 emission 脉冲
      f4883 标签 `4-5 周期`（紫）
  S38 f5011 book 改从 L2 环取（40 帧，明显更慢）+ L2 环脉冲
      f5091 标签 `≥14 周期`（紫）

事实核验（调研 §3.5 / N9 / N10 / N11）：
  · L1 数据缓存 32 KB/核（Zen 4，AMD #57647）★★★
  · L2 1 MB/核（Zen 4，#57647）★★★
  · L3 32 MB/CCD，8 核共享（Zen 4，#57647 + Hot Chips 35）★★★
  · 4-5 周期 = Zen 4 L1 数据缓存 load-to-use（AMD #57647）★★★
  · ≥14 周期 = Zen 5 L2 load-to-use（AMD #58455）★★★
  ⚠ 本镜头同时引用 Zen 4（L1/L3 容量）与 Zen 5（L2 延迟）两代口径——
    分镜表与解说词都这么写（S39「Zen 5 的官方口径」），沿用。画面只有
    L1/L2/L3 + 容量 + 周期，不标代次，代次由解说词承担。

版面（屏幕像素，公共层 projection 口径；内容安全区 90-630）：
    row  138   标题（96px 墨迹中心行，caption 断言下限）
    row  420   同心环圆心（三环共用）
    半 101/154/207  L1/L2/L3 环半径 —— 竖直方向是硬约束：
                    环心 420 时 r_max = min(420-90, 630-420) = 210
    col 1015   三行环标签（L3 外缘 col=640+207=847 之外）
    col  262   两个周期标签（L3 左缘 col=640-207=433 之外）

偏离分镜表（详见 BUILD_NOTES.md「OB10」节）：
  1. 环半径「1.0 / 1.6 / 2.2 世界单位」→ 按竖直可行域缩成 101/154/207 px
     （1 : 1.52 : 2.05）。照抄世界单位会溢出画面：r=2.2 世界单位 = 540px，
     环心在第 420 行时下沿到 960 行，整环看不见。
  2. 分镜表「安全区 y ∈ [+2.40, -3.00]」把景深当竖直轴（全局 G2），
     本文件一律按屏幕行摆位。
  3. f4975-5000 book 从 core 退回 L2 环（分镜表未写）：否则 f5011 从 core
     跳回 L2 是一次瞬移。退回 25 帧 + 取回 40 帧，正好把「L2 更远也更慢」
     演成两段位移的时长差。
"""
import math
import os
import sys

# ⚠ 必须在所有 `from common...` 之前（Blender 5.x 清空 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402

# ---- 版面（全部屏幕像素）----
ROW_TITLE = 152     # 80px 墨迹 → 112-192 行，避开 QC 的 100 行上界
ROW_CORE = 418
RADIUS = (88, 135, 186)         # L1 / L2 / L3 环半径（px，1 : 1.53 : 2.11）
                                # 框内竖直可行域 232-606，r_max = 188
RING_MINOR_PX = 5.0
ROW_LBL = (330, 420, 510)       # 三行环标签
COL_LBL = 1080         # 底板右缘 920 之外（40px 标签左缘 ≈ 985）
ROW_PERIOD = (330, 450)
COL_PERIOD = 168         # 底板左缘 360 之外（80px 标签右缘 ≈ 308）
BOOK_W, BOOK_H = 30, 72

class OB10(TimedScene):
    span = ["S35", "S36", "S37", "S38"]

    def setup(self):
        self.clear_scene()                                  # ⚠ 第一行
        self.make_camera()                                  # 默认机位，不运镜
        self.make_area_light()                              # 主面光 e800
        self.make_area_light(loc=(-3.0, -2.0, 3.0), energy=300)   # 副面光




    # ---- 圆环：按屏幕像素半径，躺在 XZ 平面正对相机 ----
    def _ring(self, name, radius_px, row, strength=0.20):
        p = self.proj()
        ppu = p.px_per_unit(0.0)
        _, _, z = p.to_world(640, row)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=radius_px / ppu, minor_radius=RING_MINOR_PX / ppu,
            major_segments=96, minor_segments=8, location=(0.0, 0.0, z))
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.rotation_euler = (math.pi / 2, 0.0, 0.0)     # XY → XZ，面向相机
        ob.data.materials.append(
            style.principled(name + "_mat", style.WHITE, 0.4, 0.0,
                             style.WHITE, strength))
        return ob

    def construct(self):
        tl = self.timeline()
        p = self.proj()
        f_title = tl.frame_of("S35")        # 4567
        f_rings = tl.frame_of("S36")        # 4699
        f_l1 = tl.frame_of("S37")           # 4823
        f_period1 = f_l1 + 60               # 4883
        f_l2 = tl.frame_of("S38")           # 5011
        f_period2 = f_l2 + 80               # 5091
        f_end = tl.end_of("S38")            # 5163

        # ---- 标题（96px，墨迹中心 138 行）----
        # 12 字标题：96px 时横向 1136px，左右只余 70/74（实测贴边）。缩到 80px → ≈946px。
        title = self.caption("很大一块面积是用来存的", name="title",
                             px=640, py=ROW_TITLE, ink=style.INK_LABEL)
        self.breathe(title, until=f_end, amount=0.012, period=70)

        # ---- S35 段：硅片底面（S35「芯片上有很大一块面积不是用来算的」）----
        # ⚠ 不用实心灰板：本片是「黑底 + 白/紫线画」的语汇，一块浅灰填充矩形
        #   既不协调，又会把标题下沿压住（实测 f4567 底板顶到 216 行、压标题
        #   墨迹到 200 的部分）。改成**细线框 + 分区网格**，与 OB13 的车道同语言。
        # 尺寸：560×400（三环最大直径 390 完整落在框内）。
        chip_frame = []
        for nm, px, py, w, h in (
                ("cb_t", 640, 228, 560, 4), ("cb_b", 640, 608, 560, 4),
                ("cb_l", 360, 408, 4, 400), ("cb_r", 920, 408, 4, 400)):
            bar = self.plate(nm, px=px, py=py, w_px=w, h_px=h, thickness=0.05,
                             color=style.DIM, emission=style.DIM,
                             emission_strength=0.20)
            chip_frame.append(bar)
        for i in range(4):                       # 3 竖分区线
            chip_frame.append(self.plate(
                f"cg_v_{i}", px=500 + i * 100, py=418, w_px=2, h_px=376,
                thickness=0.05, color=style.DIM, emission=style.DIM,
                emission_strength=0.13))
        for i in range(2):                       # 2 横分区线
            chip_frame.append(self.plate(
                f"cg_h_{i}", px=640, py=342 + i * 132, w_px=556, h_px=2,
                thickness=0.05, color=style.DIM, emission=style.DIM,
                emission_strength=0.13))
        for ob in chip_frame:
            ob.visible_shadow = False
            self.breathe(ob, until=f_end, amount=0.008, period=90)

        # ---- 三环：由内而外逐个入场，每个 16 帧 ----
        rings = {}
        for i, (nm, rpx) in enumerate(zip(("l1_ring", "l2_ring", "l3_ring"),
                                         RADIUS)):
            ob = self._ring(nm, rpx, ROW_CORE)
            # S36 起点（4699）三环必须已满：错峰入场从 4643 起，最后一个 4699 落定。
            self.enter(ob, f_rings - 56 + i * 16, 16)
            self.breathe(ob, until=f_end, amount=0.010, period=80)
            rings[nm] = ob

        # ---- 核心方块（white + 紫 emission 0.8，边长 110px）----
        core = self.plate("core", px=640, py=ROW_CORE, w_px=110, h_px=110,
                          thickness=0.10, emission=style.PURPLE,
                          emission_strength=0.8)
        # 核心块比三环早 68 帧出现（f4615）：分镜表只写「f4699 三环逐个 show」，
        # 但 S36 开场（f4699-4721「核心手边」）若画面只有标题则整段空。
        # 核心是「核心手边有三层架子」这句话的主语，先立住它再说架子。

        # 核心首帧即在位（不做入场）：首帧是本镜第一帧，入场会被 clamp 到第 1 帧。
        self.breathe(core, until=f_end, amount=0.030, period=50)

        # ---- 三行环标签 ----
        for i, (txt, row) in enumerate((("L1  32 KB", ROW_LBL[0]),
                                        ("L2  1 MB", ROW_LBL[1]),
                                        ("L3  32 MB", ROW_LBL[2]))):
            lb = self.caption(txt, name=f"lbl_ring_{i}", px=COL_LBL, py=row,
                              ink=40)
            self.enter(lb, f_rings + 56 + i * 12, 16)
            self.breathe(lb, until=f_end, amount=0.015, period=65)

        # ---- 数据书（窄高薄板，有方向性）----
        book = self.plate("book", px=640 - RADIUS[0], py=ROW_CORE,
                          w_px=BOOK_W, h_px=BOOK_H, thickness=0.06,
                          emission=style.PURPLE, emission_strength=1.2)
        # ⚠ 首帧（scene frame 1）必须给 (0,0,0)：若在那里打满尺寸关键帧，
        #   book 会从 S35 一开始就出现在环左缘（实测 f4567 左侧那条孤立白条）。
        ppu = p.px_per_unit(0.0)
        f_appear = f_l1 - 53                # f4770 出现
        fs = self.to_scene_frame(f_appear)
        book.scale = (0.0, 0.0, 0.0)
        book.keyframe_insert(data_path="scale", frame=1)
        book.keyframe_insert(data_path="scale", frame=fs)
        book.scale = (BOOK_W / ppu, 0.06, BOOK_H / ppu)
        book.keyframe_insert(data_path="scale", frame=fs + 16)
        self._smooth(book, "scale", fs + 16)
        self._set_tail(book, fs + 16)

        # ---- f4823 L1 取数：book 从 L1 环左缘 → 圆心（24 帧）----
        self.move(book, to=p.to_world(640, ROW_CORE), until=f_l1 + 24, frames=24)
        self.emis(rings["l1_ring"],
                  [(f_l1, 0.20), (f_l1 + 10, 1.30), (f_l1 + 30, 0.20)])

        # f4883 `4-5 周期`
        p1 = self.caption("4-5 周期", name="period_l1", px=COL_PERIOD,
                          py=ROW_PERIOD[0], ink=style.INK_LABEL,
                          color=style.PURPLE, emission=style.PURPLE,
                          emission_strength=0.20)
        self.enter(p1, f_period1, 20)
        self.breathe(p1, until=f_end, amount=0.020, period=55)

        # ---- f4975 退回 L2 环（偏离 3：消除瞬移）----
        self.move(book, to=p.to_world(640 - RADIUS[1], ROW_CORE),
                  until=f_l2 - 36, frames=25)

        # ---- f5011 L2 取数：40 帧（「更远也更慢」）----
        self.move(book, to=p.to_world(640, ROW_CORE), until=f_l2 + 40, frames=40)
        self.emis(rings["l2_ring"],
                  [(f_l2, 0.20), (f_l2 + 14, 1.30), (f_l2 + 40, 0.20)])

        # f5091 `≥14 周期`
        p2 = self.caption("≥14 周期", name="period_l2", px=COL_PERIOD,
                          py=ROW_PERIOD[1], ink=style.INK_LABEL,
                          color=style.PURPLE, emission=style.PURPLE,
                          emission_strength=0.20)
        self.enter(p2, f_period2, 20)
        self.breathe(p2, until=f_end, amount=0.020, period=55)

        # ---- 收尾：book 落在圆心后保持呼吸 ----
        self.breathe(book, until=f_end, amount=0.05, period=45)


if __name__ == "__main__":
    OB10().render()
