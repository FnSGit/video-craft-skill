"""OB03  裸片与晶体管：250 亿 vs 2.9 万

分镜：f836-1713（878 帧，全片最长）。物体 die_m3 / die_8086 / sandpile /
container / room + 三个大数字。

⚠ dolly 运镜：分镜写「cam z 7.2→6.2」，但这把 z 当景深轴（z 是竖直轴）。
   真把 cam.z 从 0.9 拉到 6.2，相机会飞到场景上方朝天看、**画面全黑**（实测）。
   正确解读「推近」= 相机沿视线前进。探针实测（size 0.53 的「国」）：

   | cam 沿视线前进 | 墨迹高 | 相对倍数 |
   |---|---|---|
   | 0.0 单位 | 222 px | 1.000 |
   | 1.0 单位 | 268 px | 1.216 |

本镜头只有 f1288–1582 在推近区；该区间的元素按 1/1.216 折中补偿。

⚠ 收放纪律：`breathe(until=片尾)` 会把 scale 关键帧铺到片尾，之后 `key()` 收不掉
   （后面的 breathe 帧把 scale 拉回 1）。所有元素都必须用有限 `breathe_until`，
   再用 `exit_` 收掉——见 `phase()`。

版面（屏幕像素，内容区 90–630、字幕带 637–690）：
   py ≈170     顶部（标题 / 大数字，按时间错开，同一时刻只留一组）
   py 236–516  主体图示（裸片 / 集装箱 / 会议室）
   py 570      裸片型号标签
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402

CAM_Y, CAM_Z = -7.200, 0.900
PITCH = 1.507
_S, _C = math.sin(PITCH), math.cos(PITCH)
_FWD = Vector((0.0, _S, -_C))        # 沿视线的推近方向

PURPLE_BODY = (0.15, 0.10, 0.30, 1.0)
PUSH_GAIN = 0.216                    # 每前进 1.0 单位，屏高 ×1.216（实测）


class OB03(TimedScene):
    span = ["S08", "S09", "S10", "S11", "S12", "S13"]

    # ---------- 动作薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走 `_set_scaled` 保非等比；直接写 scale=(v,v,v) 会撑掉 plate 比例。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def phase(self, ob, enter, breathe_until=None, amount=0.02, period=70,
              exit_=None):
        """入场 → 呼吸到 `breathe_until` → 收掉。"""
        self.key(ob, enter)
        if breathe_until:
            self.breathe(ob, until=breathe_until, amount=amount, period=period)
        if exit_:
            self.key(ob, exit_)
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f8 = F("S08")      # 836 标题
        f9 = F("S09")      # 953 die_m3 + 沙粒
        f10 = F("S10")     # 1102 container + 250 亿
        f11 = F("S11")     # 1288 die_8086 滑入 + room（dolly 起）
        f12 = F("S12")     # 1464 2.9 万
        f13 = F("S13")     # 1582 缩小 + × 86 万（dolly 回）
        end = tl.end_of("S13")     # 1713
        p = self.proj()

        self.make_area_light(loc=(-3.0, -2.0, 3.0), energy=300, size=4.0)

        # ---- dolly：f11 起推近、f13 回位（沿视线，不是改 cam.z）----
        f_push, f_back = f11, f13
        cam = self.scene.camera
        cam.location = (0.0, CAM_Y, CAM_Z)
        cam.keyframe_insert("location", frame=self.to_scene_frame(f8 - 1))
        for f, t in ((f_push, 0.0), ((f_push + f_back) // 2, 1.0), (f_back, 0.0)):
            cam.location = (0.0, CAM_Y + t * _FWD.y, CAM_Z + t * _FWD.z)
            cam.keyframe_insert("location", frame=self.to_scene_frame(f))

        # ================= 第一段 f836-1277：标题 + M3 + 沙粒 =================
        title = self.caption("真正干活的是硅", name="title", px=640, py=168,
                             ink=style.INK_LABEL, emission=style.WHITE,
                             emission_strength=1.0)
        self.phase(title, [(f8 - 8, 0.72), (f8, 1.0)],
                   breathe_until=f10 + 18, amount=0.02, period=70,
                   exit_=[(f10 + 18, 1.0), (f10 + 30, 0.0)])

        die_m3 = self.plate("die_m3", px=400, py=366, w_px=296, h_px=296,
                            thickness=0.10, color=PURPLE_BODY,
                            emission=style.PURPLE, emission_strength=0.8)
        self.phase(die_m3, [(f8 - 20, 0.0), (f8, 0.85), (f9, 1.0)],
                   breathe_until=end, amount=0.02, period=70)

        # 集装箱（GREY 暗底 + 四条 DIM 亮边，正面机位下足以读出箱体）
        CB = dict(l=800, r=1150, t=236, b=516)
        cx, cy = (CB["l"] + CB["r"]) / 2, (CB["t"] + CB["b"]) / 2
        cont = self.plate("container", px=cx, py=cy,
                          w_px=CB["r"] - CB["l"], h_px=CB["b"] - CB["t"],
                          thickness=0.12, color=style.GREY)
        # ⚠ exit 必须停在 f11（8086 滑入那一刻）：container 占 800-1150/236-516，
        #   die_8086 占 802-1098/218-514，两者几乎完全重合 —— 同时在场时渲成
        #   「两张灰板错位叠着」（实测 f1300 右半可见双层板边界）。
        #   container 是「250 亿沙粒」的容器，8086 到来时就该让位。
        self.phase(cont, [(f10 - 24, 0.0), (f10 - 4, 1.0)],
                   breathe_until=f11, amount=0.012, period=80,
                   exit_=[(f11, 1.0), (f11 + 10, 0.0)])

        # 沙粒：11×9 = 99 点密集团簇（分镜「size 0.05 白点、密集团簇」；
        # 5×6=30 点在 298×228 里间距 59px、点只有 26px，读作「格点阵」不是沙堆）
        sand = []
        PAD = 20
        for r in range(9):
            for c in range(11):
                ob = self.plate(f"sand_{r}_{c}",
                                px=CB["l"] + PAD + (CB["r"] - CB["l"] - 2 * PAD) * c / 10,
                                py=CB["t"] + PAD + (CB["b"] - CB["t"] - 2 * PAD) * r / 8,
                                w_px=18, h_px=18, thickness=0.22, color=style.DIM)
                sand.append((ob, r, c))
        for ob, r, c in sand:
            i = r * 11 + c
            self.phase(ob, [(f9 + 30 + int(i * 40 / len(sand)), 0.0),
                            (f9 + 40 + int(i * 40 / len(sand)), 1.0)],
                       breathe_until=f11 - 30, amount=0.06,
                       period=44 + i % 9 * 3,
                       exit_=[(f11 - 30, 1.0), (f11 - 8, 0.0)])

        # 大数字 250 亿（顶部；分镜「白 + 紫硬投影」= 紫字偏右下 5px）
        # ⚠ 分镜要求计数中间值不可读 ⇒ 整词缩放入场，不做逐位计数
        num_m3 = self.caption("250 亿", name="num_m3", px=640, py=172,
                              ink=style.INK_LABEL, emission=style.WHITE,
                              emission_strength=1.2)
        # ⚠ 紫色文字的发光上限比色板低得多：实测 strength 1.0 时 B−R 中位已掉到 3、
        #   8% 像素近白；1.6 时 74% 近白、紫色完全消失（渲成灰白字）。
        #   作为「紫硬投影」用 0.85 即可（B−R 仍 ≈ 12），高于 0.9 就没紫了。
        num_sh = self.caption("250 亿", name="num_m3_sh", px=645, py=177,
                              ink=style.INK_LABEL, color=style.PURPLE,
                              emission=style.PURPLE, emission_strength=0.85)
        self.phase(num_sh, [(f10 + 2, 0.0), (f10 + 22, 1.0)],
                   breathe_until=f11, amount=0.02, period=66,
                   exit_=[(f11, 1.0), (f11 + 10, 0.0)])
        self.phase(num_m3, [(f10 + 2, 0.0), (f10 + 22, 1.0)],
                   breathe_until=f11, amount=0.02, period=66,
                   exit_=[(f11, 1.0), (f11 + 10, 0.0)])

        # ⚠ py 不能贴内容下界 630：本镜 dolly 推到 cam y=−6.20（前进 0.998，
        #   屏高 ×1.161），贴下界的标签会被同比例放大顶进 631-636。
        #   实测 py=570 时 f1400 溢出 3 行；py=556 后全程 631-636 干净。
        sub_m3 = self.caption("Apple M3 · 3 nm", name="sub_m3", px=400, py=556,
                              ink=style.INK_SMALL, color=style.PURPLE,
                              emission=style.PURPLE, emission_strength=0.55)
        self.phase(sub_m3, [(f10 + 4, 0.0), (f10 + 22, 1.0)],
                   breathe_until=f13, amount=0.02, period=65,
                   exit_=[(f13, 1.0), (f13 + 8, 0.0)])

        # ================= 第二段 f1288-1571：8086 + 会议室 =================
        # die_m3 让到左半，die_86 滑到右半，两片不重叠
        m3_loc = tuple(die_m3.location)
        die_m3.keyframe_insert("location", frame=self.to_scene_frame(f9 - 12))
        die_m3.location = p.to_world(330, 366)
        die_m3.keyframe_insert("location", frame=self.to_scene_frame(f11))
        self._set_tail(die_m3, self.to_scene_frame(f11))
        self.breathe(die_m3, until=end, amount=0.02, period=70)

        die_86 = self.plate("die_8086", px=950, py=366, w_px=296, h_px=296,
                            thickness=0.10, color=(0.35, 0.37, 0.42, 1.0))
        d86 = tuple(die_86.location)
        die_86.location = (d86[0] + 2.6, d86[1], d86[2])     # 从右侧滑入
        die_86.keyframe_insert("location", frame=self.to_scene_frame(f11 - 40))
        die_86.location = d86
        die_86.keyframe_insert("location", frame=self.to_scene_frame(f11))
        self.phase(die_86, [(f11 - 40, 0.0), (f11 - 24, 1.0)],
                   breathe_until=end, amount=0.02, period=72)

        # 会议室点阵 30×3 = 90 点（替换沙粒视觉）
        room = []
        # ⚠ 点阵必须落在 **die_8086** 上（802-1098 / 218-514），旧版用的
        #   800-1150 是 container 的范围 —— container 退场后点阵还悬在空处。
        R = dict(l=840, r=1060, t=300, b=452)
        room_light0 = f11 + 4
        for r in range(3):
            for c in range(30):
                ob = self.plate(f"room_{r}_{c}",
                                px=R["l"] + 26 + (R["r"] - R["l"] - 52) * c / 29,
                                py=R["t"] + (R["b"] - R["t"]) * r / 2,
                                w_px=7, h_px=7, thickness=0.24, color=style.DIM)
                # ⚠ 不投影：面光在 (3,-2,5)，7px 方块的影子在板上拉成 400px 长条，
                #   三排点阵读成一片脏污斜纹（实测 f1450 板面全是斜纹）。
                ob.visible_shadow = False
                room.append((ob, r, c))
        for ob, r, c in room:
            t0 = room_light0 + r * 10 + c // 3
            self._set_scaled(ob, 1.0, self.to_scene_frame(f11), smooth=False)
            self.emis(ob, [(f11 - 4, 0.0), (t0, 0.0), (t0 + 4, 2.2)])
            self.phase(ob, [(f13, 1.0)], breathe_until=None,
                       exit_=[(f13, 1.0), (f13 + 8, 0.0)])

        # ⚠ px 必须跟随 die_8086（右半 950）。旧版写 400 与 sub_m3 完全同位，
        #   实测 f1500 两个标签叠成乱码「Appl映86 · 3 nm」。
        sub_86 = self.caption("Intel 8086 · 1978", name="sub_86", px=950, py=556,
                              ink=style.INK_SMALL, color=style.DIM,
                              emission=style.DIM, emission_strength=0.55)
        self.phase(sub_86, [(f11 + 4, 0.0), (f11 + 22, 1.0)],
                   breathe_until=f13, amount=0.02, period=65,
                   exit_=[(f13, 1.0), (f13 + 8, 0.0)])

        num_86 = self.caption("2.9 万", name="num_86", px=640, py=172,
                              ink=style.INK_LABEL, emission=style.WHITE,
                              emission_strength=1.2)
        self.phase(num_86, [(f12, 0.0), (f12 + 20, 1.0)],
                   breathe_until=f13, amount=0.02, period=66,
                   exit_=[(f13, 1.0), (f13 + 8, 0.0)])

        # ⚠ 标签必须放在板**外面**：die_8086 板占 218-514（灰底 RGB 90），
        #   深灰标签（DIM）落在板上读不清（实测 512 压板底边、272 在板内顶部，
        #   两版都只读出半行）。放板上方 → 墨迹落 124-172，与板留 46px。
        # ⚠ py 还要给 dolly 留余量：本镜推到 cam y=−6.20（屏高 ×1.16），
        #   离画面中心越远放大越多。py=140 时入场帧 f1486 顶行到 **89**，
        #   越内容上界 90 一行（spot_qc 成片逐帧报出）。py=152 → 顶行 ~101。
        room_label = self.caption("一个大型会议室", name="room_label", px=975,
                                  py=152, ink=style.INK_SMALL, color=style.DIM,
                                  emission=style.DIM, emission_strength=0.55)
        self.phase(room_label, [(f12 + 4, 0.0), (f12 + 22, 1.0)],
                   breathe_until=f13, amount=0.02, period=65,
                   exit_=[(f13, 1.0), (f13 + 8, 0.0)])

        # ================= 第三段 f1582-1713：× 86 万 =================
        # 两裸片等比缩小到 0.7 并排（分镜）
        self.phase(die_m3, [(f11, 1.0)],
                   breathe_until=f13, amount=0.02, period=70,
                   exit_=[(f13, 1.0), (f13 + 20, 0.7)])
        self.phase(die_86, [(f11, 1.0)],
                   breathe_until=f13, amount=0.02, period=72,
                   exit_=[(f13, 1.0), (f13 + 20, 0.7)])

        # ⚠ 同上：「× 86 万」是**紫色大字**，strength 1.6 渲成 74% 近白
        #   （实测 f1620 只剩白色字，紫强调丢失）。0.85 保住 B−R ≈ 12。
        ratio = self.caption("× 86 万", name="ratio", px=640, py=176,
                             ink=style.INK_TITLE, color=style.PURPLE,
                             emission=style.PURPLE, emission_strength=0.85)
        self.pop(ratio, f13 + 6, 12)          # 分镜 GlitchIn 12 帧
        self.breathe(ratio, until=end, amount=0.015, period=60)


if __name__ == "__main__":
    OB03().render()
