"""OB13  乱序执行与按序提交（f6008-6381，374 帧）

⚠ **本镜头按解说词写**（coordinator 已批准 msg_7a6a851b）：分镜表 OB13 写的是
   「代价：Spectre 的痕迹」，但该帧区间实际播的是 S46-S49：更反直觉的是顺序 /
   核并不按你写的顺序做 / 但对外交代结果一定按原顺序盖章 / 这套办法也有代价。
   本镜头用分镜表**原给 OB12 的物体**（queue_in / scheduler / queue_out / seal）。

节拍（全片绝对帧号）：
  S46 f6008 「更反直觉的是顺序」
      6008-6048  →  标题；入队区 5 个编号方块就位
  S47 f6059 「核并不按你写的顺序做，彼此不依赖的指令它先做掉」
      f6114 彼此不依赖的指令  →  方块 3、5 高亮（标出「不依赖」的那两个）
      f6145 它先做掉           →  3、5 先滑出到出队区
  S48 f6179 「但对外交代结果，一定按原顺序盖章」
      f6226 一定按            →  剩下 1、2、4 陆续滑出（离场顺序仍非 1-5）
      f6238 原顺序盖章        →  邮戳按 1→5 顺序盖下（这是「按序提交」的唯一视觉证据）
  S49 f6284 「这套提前做、按序交的办法也有代价」
      f6284  →  全部方块与邮戳轻微变暗（「代价」的伏笔，不画任何 Spectre 内容）

⚠ 关键纪律（分镜表明确要求）：
  1. 出队区滑出的顺序必须是 **3、5、1、2、4** 这类非 1-5 顺序，否则画面
     表现不出乱序。本镜头用 3→5→1→2→4，每个间隔 10 帧。
  2. 邮戳必须按 **1→5 顺序**盖（这是「按序提交」的唯一视觉证据）——
     邮戳位置对准「原顺序」的格子，与出队顺序无关。
  3. 方块必须有编号文本（否则观众看不出乱序）。

事实核验（调研 §3.6 指令旅程）：
  · 乱序执行（out-of-order）：核按数据依赖而非程序顺序调度指令
  · 按序提交（in-order commit）：对外可见的架构状态必须按程序顺序更新
  · 二者是「内部乱、外部整」的一对，本镜头用「出队乱 / 盖章整」表达
  · S49「有代价」只做视觉伏笔（整体变暗），**不画 Spectre**——那是下一镜

版面（屏幕行 90-630，字幕带 637-690）：
    row 138   标题（96px，实测需 152 才不越界，见下）
    row 268   入队区（col 200，5 个 56px 方块竖排）
    row 360   调度器（col 640，220×160 线框）
    row 268   出队区（col 1080，5 个 56px 方块竖排）
    row 452   邮戳序列（col 200→1080，与出队区方块一一对应）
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
BLOCK_PX = 56
COL_IN, COL_SCH, COL_OUT = 250, 500, 1030
ROW_BLOCKS = (224, 300, 376, 452, 528)      # 5 个方块中心行，行距 76（块 56 → 20px 间隙）
# 出队区方块落位（同样 5 行，与入队区一一对应，便于看出「乱序」）
QUEUE_ORDER = (3, 5, 1, 2, 4)               # 出队顺序（非 1-5，分镜表要求）
SEAL_ORDER = (1, 2, 3, 4, 5)                # 盖章顺序（必须 1-5）
ROW_SEAL = 566


class OB13(TimedScene):
    span = ["S46", "S47", "S48", "S49"]




    # ---- 队列车道线框（把「入队区/出队区」画成一个可见的容器）----
    def _lane(self, name, col, row_top, row_bot, w_px=132):
        bars = []
        for nm, px, py, bw, bh in (
                (f"{name}_t", col, row_top, w_px, 5),
                (f"{name}_b", col, row_bot, w_px, 5),
                (f"{name}_l", col - w_px // 2, (row_top + row_bot) // 2, 5,
                 row_bot - row_top),
                (f"{name}_r", col + w_px // 2, (row_top + row_bot) // 2, 5,
                 row_bot - row_top)):
            bar = self.plate(nm, px=px, py=py, w_px=bw, h_px=bh, thickness=0.05,
                             color=style.DIM, emission=style.DIM,
                             emission_strength=0.20)
            bars.append(bar)
        return bars

    # ---- 邮戳：套住方块的小环（不是实心板，避免埋掉编号）----
    def _seal(self, name, col, row, r_px=26):
        p = self.proj()
        ppu = p.px_per_unit(-0.22)          # 比方块/编号更靠近相机
        x, y, z = p.to_world(col, row, -0.22)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=r_px / ppu, minor_radius=4.0 / ppu,
            major_segments=48, minor_segments=8, location=(x, y, z))
        ob = bpy.context.active_object
        ob.name = name
        ob.data.name = name
        ob.rotation_euler = (math.pi / 2, 0.0, 0.0)
        # 紫环紫发光：白环套白方块会糊成一团白圆片，读不出「盖章」的动作
        ob.data.materials.append(
            style.principled(name + "_mat", style.PURPLE, 0.30, 0.0,
                             style.PURPLE, 0.12))
        ob.visible_shadow = False      # 环不投影，否则影子把后方白方块打成灰块
        return ob

    def setup(self):
        self.clear_scene()
        self.make_camera()
        self.make_area_light()
        self.make_area_light(loc=(-3.0, -2.0, 3.0), energy=250)

    def construct(self):
        tl = self.timeline()
        p = self.proj()
        f_order = tl.frame_of("S46")          # 6008 更反直觉的是顺序
        f_dep = tl.frame_of("S47.c2")         # 6114 彼此不依赖的指令
        f_first = tl.frame_of("S47.c3")       # 6145 它先做掉
        f_result = tl.frame_of("S48")         # 6179 但对外交代结果
        f_stamp = tl.frame_of("S48.c2")       # 6238 原顺序盖章
        f_cost = tl.frame_of("S49")           # 6284 也有代价（伏笔）
        f_end = tl.end_of("S49")              # 6381

        # ---- 标题 ----
        title = self.caption("更反直觉的是顺序", name="title",
                            px=640, py=ROW_TITLE, ink=68)
        self.breathe(title, until=f_end, amount=0.012, period=70)

        # ---- 入队区：5 个编号方块 ----
        blocks = {}
        for i, row in enumerate(ROW_BLOCKS, start=1):
            # 自发光 0.45：白方块靠漫反射会被前方邮戳环的接触阴影压暗（实测
            # 217/255），静帧里读成「这几个方块被标记了」，与语义冲突。
            blk = self.plate(f"in_{i}", px=COL_IN, py=row,
                             w_px=BLOCK_PX, h_px=BLOCK_PX, thickness=0.07,
                             color=style.WHITE, emission=style.WHITE,
                             emission_strength=0.45)
            num = self.caption(str(i), name=f"in_num_{i}", px=COL_IN, py=row,
                               ink=34, color=style.BLACK, depth_y=-0.14)


            blocks[i] = (blk, num)

        # ---- 两个队列车道（入队区 / 出队区各一个线框容器）----
        lane_in = self._lane("lane_in", COL_IN, 188, 572)
        lane_out = self._lane("lane_out", COL_OUT, 188, 572)
        for bar in lane_in:
            pass      # 首帧即在位
        for bar in lane_out:
            pass      # 首帧即在位

        # ---- 调度器（线框方块）----
        # 调度器画成线框（4 根细条）：实心灰板在纯黑背景上读不出「器」的含义，
        # 线框才读成「一个处理单元/队列区」。
        SW, SH = 260, 240
        sch_bars = []
        for nm, px, py, w, h in (
                ("sch_t", COL_SCH, 360 - SH // 2, SW, 5),
                ("sch_b", COL_SCH, 360 + SH // 2, SW, 5),
                ("sch_l", COL_SCH - SW // 2, 360, 5, SH),
                ("sch_r", COL_SCH + SW // 2, 360, 5, SH)):
            bar = self.plate(nm, px=px, py=py, w_px=w, h_px=h, thickness=0.05,
                             color=style.DIM, emission=style.DIM,
                             emission_strength=0.20)
            pass
            sch_bars.append(bar)
        sch = sch_bars[0]          # 后续 emis 作用于顶条（整框同步变暗的示意）
        # 调度器里画 3 条横向「指令槽」：空框读不出「器」的含义（实测 f6300
        # 画面正中是一个什么都没有的方框）。三条短线示意「里面在调度指令」，
        # 不标任何数量（分镜表未授权）。
        slots = []
        for i in range(3):
            sl = self.plate(f"sch_slot_{i}", px=COL_SCH - 20, py=330 + i * 30,
                            w_px=170, h_px=6, thickness=0.05,
                            color=style.DIM, emission=style.DIM,
                            emission_strength=0.22,
                            depth_y=-0.08)
            sl.visible_shadow = False
            self.breathe(sl, until=f_cost - 8, amount=0.02, period=60)
            slots.append(sl)

        sch_lbl = self.caption("调度器", name="lbl_sch", px=COL_SCH, py=508,
                               ink=style.INK_SMALL, color=style.DIM)
        self.enter(sch_lbl, f_order + 26, 14)

        # ---- 「核」：整段动作的执行者（S47「核并不按你写的顺序做」的主语）----
        # 入队框退场后左三分之一全空（实测 f6300），补这块也让句子有落点。
        # ⚠ 左侧可用宽度只有 0-177（lane_in 左竖条在 177-191）。180 宽的方块
        #   放哪都会压上去（px=200 时叠 14.5px、px=148 时叠 61px，实测两次）。
        #   改成 130×130 放在 px=100（x 35-165），留 12px 间隙。
        core_blk = self.plate("core_unit", px=100, py=378, w_px=130, h_px=130,
                              thickness=0.10, color=style.WHITE,
                              emission=style.WHITE, emission_strength=0.04,
                              depth_y=0.20)
        core_blk.visible_shadow = False
        self.breathe(core_blk, until=f_end, amount=0.012, period=70)
        core_lines = []
        for i in range(3):
            ln = self.plate(f"core_ln_{i}", px=100, py=330 + i * 46,
                            w_px=104, h_px=4, thickness=0.05,
                            color=style.BLACK, emission=style.BLACK,
                            emission_strength=0.0, depth_y=0.06)
            ln.visible_shadow = False
            self.breathe(ln, until=f_end, amount=0.012, period=70)
            core_lines.append(ln)
        core_lbl = self.caption("核", name="lbl_core", px=100, py=516,
                                ink=54, color=style.DIM)
        self.breathe(core_lbl, until=f_end, amount=0.015, period=65)

        # ---- f6114 「彼此不依赖的指令」：3、5 高亮 ----
        # 3、5 是「彼此不依赖、先做掉」的两个：用紫色底点亮它们。
        # ⚠ 不能靠提高白 emission —— 白 0.45→0.75 只是更白，与其余三个无区分度。
        # ⚠ 只改 emission 颜色不行：白底(255) + 紫 emission 会双向削顶成纯白
        #   （实测 R 0.688+漫反射 >1 被裁），静止帧里三个方块全一样。
        #   必须同时把 **Base Color** 从白改成紫，才真的读成「这两个被点亮」。
        def _mark_purple(ob, f_mark):
            bsdf = style._bsdf(ob.data.materials[0])
            ek = ("Emission Color" if "Emission Color" in bsdf.inputs
                  else "Emission")
            fr = self.to_scene_frame(f_mark)
            for input_name, a, b in (("Base Color", style.WHITE, style.PURPLE),
                                     (ek, style.WHITE, style.PURPLE)):
                bsdf.inputs[input_name].default_value = a
                bsdf.inputs[input_name].keyframe_insert(
                    data_path="default_value", frame=fr)
                bsdf.inputs[input_name].default_value = b
                bsdf.inputs[input_name].keyframe_insert(
                    data_path="default_value", frame=fr + 10)

        for k in (3, 5):
            _mark_purple(blocks[k][0], f_dep)

        # ---- f6145 「它先做掉」：3、5 先滑出到出队区 ----
        def _slide_out(num, f_move, dur=16):
            """把 num 号方块滑到出队区的**第 k 个到达格**（k = 它在出队序列里的位置）。

            ⚠ 不能让它「滑回自己编号的格位」：那样出队区从上到下永远是 1,2,3,4,5，
和入队区一模一样，「乱序」只存在于时间轴上，静帧看不出来（实测 f6160 两个
区完全同序）。按到达顺序填格，出队区才读成 3,5,1,2,4。
            ⚠ 编号在 depth_y=-0.14，比方块(+0.035)更靠近相机 —— 否则编号字会被
方块自身遮住（实测）。两者用**同一段 location 关键帧**，各自保留自己的 y。
            """
            k = QUEUE_ORDER.index(num)
            blk, numob = blocks[num]
            tgt_blk = p.to_world(COL_OUT, ROW_BLOCKS[k])
            tgt_num = (tgt_blk[0], numob.location[1], tgt_blk[2])
            for ob, tgt in ((blk, tgt_blk), (numob, tgt_num)):
                f0 = self.to_scene_frame(f_move)
                ob.keyframe_insert(data_path="location", frame=f0)
                ob.location = tgt
                ob.keyframe_insert(data_path="location", frame=f0 + dur)
                self._smooth(ob, "location", f0 + dur)
                self._set_tail(ob, f0 + dur)

        _slide_out(3, f_first)
        _slide_out(5, f_first + 8)
        # 剩余 1、2、4 在 S48 陆续出队（同样非 1-5 的时序感）
        # 1、2、4 紧接着出队（仍是乱序：5→1→2→4），整组在 S47 结束前到位，
        # 使 S48「按原顺序盖章」的段落画面上有 5 个方块可比对（实测若拖到 S48
        # 才出队，6168-6179 句间空档只剩 3 个方块，墨迹 4.64% 跌破判据）
        _slide_out(1, f_first + 14)
        _slide_out(2, f_first + 20)
        _slide_out(4, f_first + 26)

        # 入队区全部搬空后，把它的线框收掉：左侧留一个大空心框只是白占画面
        # （实测 f6200 左侧只剩一个空框，读不出任何信息）。
        for bar in lane_in:
            k0 = self.to_scene_frame(f_first + 44)
            self._set_scaled(bar, 1.0, k0, smooth=False)
            self._set_scaled(bar, 0.0, k0 + 14)

        # ---- f6238 「原顺序盖章」：邮戳按 1→5 盖在出队区格位上 ----
        # ⚠ 邮戳必须是**环**不是实心板：实心板会把编号埋掉，五个方块糊成一条
        #   白条（实测 f6360）。环套住方块，编号仍可读，且「盖章」的仪式感更强。
        for i, num in enumerate(SEAL_ORDER):
            fs = f_stamp + i * 12
            seal = self._seal(f"seal_{num}", COL_OUT,
                              ROW_BLOCKS[QUEUE_ORDER.index(num)])
            self.enter(seal, fs, 10)
            # 强度上限 1.1：超过就削顶成白色，紫色强调色失效（实测 2.4 时环心 RGB 255,238,255）
            self.emis(seal, [(fs + 10, 0.12), (fs + 16, 0.55), (fs + 34, 0.12)])
            self.breathe(seal, until=f_end, amount=0.035, period=50)

        # ---- 邮戳顺序示意：底部一条 1→5 的箭头序列（「按原顺序」的证据）----
        # ⚠ 两个顺序必须**同时**可读：静帧里光看方块是读不出「先做了 3 和 5」的，
        #   而这正是本镜头的论点（内部乱、外部整）。所以底部并排放两段文字：
        #   左边紫色写出队顺序（乱），右边白色写盖章顺序（整）。
        out_order = "出队  3 → 5 → 1 → 2 → 4"
        seal_order_txt = "盖章  1 → 2 → 3 → 4 → 5"
        l_lbl = self.caption(out_order, name="lbl_out_order", px=350, py=598,
                             ink=32, color=style.PURPLE, emission=style.PURPLE,
                             emission_strength=0.20)
        r_lbl = self.caption(seal_order_txt, name="lbl_seal_order", px=930,
                             py=598, ink=32, color=style.WHITE)
        self.enter(l_lbl, f_first + 4, 16)
        self.breathe(l_lbl, until=f_end, amount=0.012, period=60)
        self.enter(r_lbl, f_stamp + 16, 16)
        self.breathe(r_lbl, until=f_end, amount=0.012, period=60)

        # ---- f6284 「也有代价」：整体压暗（只做伏笔，不画 Spectre）----
        # 场景整体变暗用世界光强度做不到（EEVEE 面光是常量），
        # 所以改为：把调度器 emission 降到 0.05 + 标题轻微收缩，暗示「代价」
        for bar in sch_bars:
            self.emis(bar, [(f_cost, 0.35), (f_cost + 24, 0.05)])
        for sl in slots:
            self.emis(sl, [(f_cost, 0.22), (f_cost + 24, 0.04)])
        self.emis(core_blk, [(f_cost, 0.16), (f_cost + 24, 0.05)])
        title.scale = tuple(title.scale)
        self._set_scaled(title, 1.0, self.to_scene_frame(f_cost), smooth=False)
        self._set_scaled(title, 0.94, self.to_scene_frame(f_cost) + 24)


if __name__ == "__main__":
    OB13().render()
