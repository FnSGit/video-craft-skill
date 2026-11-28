"""OB09 猜错倒带 + Zen 4 吞吐（分镜表 OB09，f4103-4511，409 帧）。

## 相机
OB09–OB13 回到默认机位 **7.2**（分镜表运镜清单：「OB09–OB13 回到 7.2」）。

## 版面（7.2 机位，屏幕行；安全区 90-630，字幕带 637-690）
| 元素 | py | 说明 |
|---|---|---|
| 标题「猜错了，全部作废」 | 132 | 74px（承接 S31/S32 的动作说明） |
| 4 个半成品方块 + `✕` | 260 | 在岔口后的带上（上排） |
| 传送带 `belt3` | 400 | 承接 OB08 的同材质（宽按本镜需要） |
| 岔路口 `fork3` | 460 | 承接 OB08 的分叉形状 |
| 4 条 / 周期（大数字） | 520 | 96px，白 + 紫投影 |
| `AMD Zen 4` | 588 | 63px，紫 |

## 节拍（全部从 timeline 取全片绝对帧号）
  S31 f4103 4 个方块 emission 0.8→0（熄灭 12 帧）+ 4 个 `✕` 淡入
        +30（f4133） 4 个方块**从岔口回退**到带左端（位移 40 帧），`✕` 淡出
  S32 f4180 新方块重新进入（每 8 帧一个，共 4 个）——「从岔路口重来」
  S33 f4325 4 个指示灯逐个亮（= 计数 0→4 的进度）；`4 条 / 周期` 落定
        +40（f4365） 标签 `AMD Zen 4` 淡入
  S34 f4445 到 f4511 收（「传送带再宽，也怕等」——不再加新物体，靠已有元素微动）

## 自建算例 #6
`4 条 / 周期` = AMD #57647：Zen 4 每周期译码 4 条指令（AMD 官方，★★★）。
AMD 口径只有 4，没有 1/2/3 —— 所以计数过程中的中间值**不允许上画面**。
做法：不用数字跳变，改用 **4 个指示灯逐个点亮**表达计数进度，
数字文本自始至终只有 `4 条 / 周期` 一种内容（整词入场，无中间值）。

## 偏离分镜表
1. 分镜表写「`counter` 计数 0→4（30 帧，中间值不可读：12→9px blur）」。
   Blender 里没有可用的逐帧 blur（要么走 compositor，要么预渲染），且
   数字跳变本身就会露出 1/2/3。改为**4 个指示灯逐个亮**（计数进度可见、
   数字文本无中间值），落定后 `4 条 / 周期` 整词入场。
2. `✕` 用几何图元（两根交叉的细条）而不是文本字形：Bfont 对 U+2715 的
   支持不保证，缺字形会渲成空白；两根交叉条必然可见，且是「有方向性」的。
3. 分镜表写 `belt3`「承接 OB08」——同材质同厚度，但长度按本镜版面需要
   （本镜只有 4 个方块 + 一个岔口，带比 OB07/OB08 短）。差异记进 BUILD_NOTES。
"""
import math
import os
import sys

# ⚠ 必须放在任何 `from common...` 之前（Blender 5.x 清空 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402
from common import projection  # noqa: E402


class OB09(TimedScene):
    span = ["S31", "S32", "S33", "S34"]

    PY_TITLE, PY_BLOCK = 144, 264
    PY_BELT, PY_FORK = 380, 432
    PY_LED = 452                    # 4 个指示灯（计数进度）
    PY_COUNTER, PY_BRAND = 528, 600

    PX_BELT_L, PX_BELT_R = 90, 760
    PX_FORK = 820
    PX_BRANCH = 980
    PY_UP, PY_DN = 214, 508

    # ---------- 辅助 ----------
    def enter_base(self, ob, f0, dur, s0=0.0):
        """按原 scale 比例缩放入场（保留 plate 的非等比 scale）。"""
        base = tuple(ob.scale)
        self.key_at(ob, f0, scale=tuple(v * s0 for v in base))
        self.key_at(ob, f0 + dur, scale=base)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def drift(self, ob, f_from, f_to, dz=0.015, period=18):
        """持续微位移（替代 breathe，不碰 scale）。"""
        loc = tuple(ob.location)
        k, f = 0, f_from
        while f <= f_to:
            self.key_at(ob, f, location=(loc[0], loc[1],
                                         loc[2] + (dz if k % 2 == 0 else -dz)))
            f += period
            k += 1
        self.key_at(ob, f_to, location=loc)
        self._set_tail(ob, self.to_scene_frame(f_to))
        return ob

    def cross(self, name, px, py, size_px=44, color=style.WHITE):
        """`✕` 标记：两根交叉的细条（有方向性，不用字体字形）。

        ⚠ 必须放在方块**前面**（depth_y 更负 = 更靠相机），否则被方块盖住。
        """
        parts = []
        for tag, ang in (("a", 0.785), ("b", -0.785)):     # ±45°
            bar = self.plate(f"{name}_{tag}", px=px, py=py,
                             w_px=size_px, h_px=max(5, size_px // 7),
                             thickness=0.05, color=color)
            bar.location = (bar.location[0], -0.28, bar.location[2])
            bar.rotation_euler = (0.0, ang, 0.0)
            parts.append(bar)
        return parts

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_doom, f_back = F("S31"), F("S31") + 30
        f_redo, f_cnt = F("S32"), F("S33")
        f_brand, end = f_cnt + 40, tl.end_of("S34")
        p = self.proj()

        # ---- 标题（承接上镜的「猜错」动作）----
        title = self.caption("猜错了，全部作废", name="title",
                             py=self.PY_TITLE, ink=74)
        self.enter_base(title, f_doom, 18, 0.85)
        self.breathe(title, until=end, amount=0.015, period=70)

        # ---- 传送带 / 岔路口（承接 OB08 的形状，长度按本镜版面）----
        belt = self.plate("belt3", px=(self.PX_BELT_L + self.PX_BELT_R) // 2,
                          py=self.PY_BELT, w_px=self.PX_BELT_R - self.PX_BELT_L,
                          h_px=44, thickness=0.30, color=style.WHITE)
        self.enter_base(belt, f_doom, 16, 1.0)
        self.drift(belt, f_doom + 16, end, dz=0.010, period=22)

        for tag, (x0, y0, x1, y1) in (("up", (self.PX_FORK, self.PY_BELT - 20,
                                              self.PX_BRANCH, self.PY_UP)),
                                      ("dn", (self.PX_FORK, self.PY_BELT + 20,
                                              self.PX_BRANCH, self.PY_DN))):
            dx, dy = x1 - x0, y1 - y0
            ln = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            shaft = self.plate(f"fork3_{tag}", px=(x0 + x1) / 2,
                               py=(y0 + y1) / 2, w_px=ln * 0.74, h_px=9,
                               thickness=0.12, color=style.WHITE)
            shaft.rotation_euler = (0.0, ang, 0.0)
            self.enter_base(shaft, f_doom, 16, 1.0)
            # 三角箭头头（XZ 平面网格，法线 +Y，正对相机）
            sc = p.px_per_unit(0.0)
            hw, hl = 9 * 2.2 / sc, 9 * 3.6 / sc
            me = bpy.data.meshes.new(f"fork3_{tag}_m")
            me.from_pydata([(0, 0, -hw), (0, 0, hw), (hl, 0, 0)], [],
                           [(0, 1, 2)])
            me.update()
            tri = bpy.data.objects.new(f"fork3_{tag}_h", me)
            self.scene.collection.objects.link(tri)
            tri.data.materials.append(style.principled(f"fork3_{tag}_mat",
                                                       style.WHITE))
            sol = tri.modifiers.new("solid", "SOLIDIFY")
            sol.thickness = 0.12
            sol.offset = 0.0
            tri.location = p.pix(x1, y1)
            tri.rotation_euler = (0.0, ang, 0.0)
            self.enter_base(tri, f_doom, 16, 1.0)

        # ---- 4 个半成品方块：在上排（岔口后）----
        blocks, puffs = [], []
        for i in range(4):
            px = self.PX_BELT_L + 240 + i * 128
            blk = self.plate(f"instr3_{i}", px=px, py=self.PY_BLOCK,
                             w_px=52, h_px=52, thickness=0.14,
                             color=(0.20, 0.14, 0.38, 1.0),
                             emission=style.PURPLE, emission_strength=0.8)
            self.enter_base(blk, f_doom, 14, 1.0)
            blocks.append((blk, px))

        # ---- f4103：熄灭（emission 0.8→0）+ 4 个 ✕ 淡入 ----
        for blk, px in blocks:
            self.emis(blk, [(f_doom, 0.8), (f_doom + 12, 0.0)])
            parts = self.cross(f"poof_{px}", px, self.PY_BLOCK, 54)
            for part in parts:
                pbase = tuple(part.scale)     # ⚠ 必须在写 (0,0,0) 之前取
                self.key_at(part, f_doom, scale=(0.0,) * 3)
                self.key_at(part, f_doom + 12, scale=pbase)
            puffs.extend(parts)

        # ---- +30：4 个方块从岔口回退到带左端（位移 40 帧），✕ 淡出 ----
        for i, (blk, px) in enumerate(blocks):
            # 原位关键帧（f_doom 到 f_back 之前不动）
            self.key_at(blk, f_doom, location=p.pix(px, self.PY_BLOCK))
            self.key_at(blk, f_back - 1, location=p.pix(px, self.PY_BLOCK))
            # 再瞬移到岔口附近（「已经跑到岔口才知道猜错」），逆退到带左端
            # ⚠ 间距必须 ≥ 块宽+8：块是 52 宽，原来 22px 间距让四块**叠成一坨**
            #   （实测 f4148 四块 x 557/584/610/636 各叠 27px，读成一根紫条）。
            #   改 60px：800/860/920/980，四块并排清晰。
            fork_px = self.PX_FORK - 20 + i * 60
            self.key_at(blk, f_back, location=p.pix(fork_px, self.PY_BLOCK))
            # ⚠ 回退终点也必须是 60px 间距：34px < 块宽 52，四块退到带左端时
            #   会叠在一起（实测 f4160 四块 259/299/340/381 各叠 19px）。
            self.key_at(blk, f_back + 40,
                        location=p.pix(self.PX_BELT_L + 40 + i * 60,
                                       self.PY_BLOCK))
            # 逆退到位后**缩小消失**（作废＝从画面上退场，让新方块有位置）
            self.emis(blk, [(f_back + 40, 0.0), (f_back + 40, 0.0)])
            base = tuple(blk.scale)
            self.key_at(blk, f_back + 32, scale=base)
            self.key_at(blk, f_back + 48,
                        scale=tuple(v * 0.0 for v in base))
            self._set_tail(blk, self.to_scene_frame(f_back + 48))
        for part in puffs:
            base = tuple(part.scale)
            self.key_at(part, f_back + 12, scale=base)
            self.key_at(part, f_back + 30,
                        scale=tuple(v * 0.0 for v in base))

        # ---- f4180：新方块从带左端重新进入（每 8 帧一个，共 4 个）----
        for i in range(4):
            f0 = f_redo + i * 8
            # ⚠ 起点间距必须与**终点间距一致**（128），否则四块在同一根皮带上
            #   以不同速度推进，途中必然互相超车（实测 redo_2×redo_3 叠 0.8s，
            #   f4210-4252 两个紫方块交叠成一块）。
            #   终点是 PX_BELT_L+240+i*128，所以起点也用 i*128。
            px0 = self.PX_BELT_L + 20 + i * 128
            blk = self.plate(f"redo_{i}", px=px0, py=self.PY_BLOCK,
                             w_px=52, h_px=52, thickness=0.14,
                             color=(0.20, 0.14, 0.38, 1.0),
                             emission=style.PURPLE, emission_strength=0.9)
            base = tuple(blk.scale)
            # ⚠ 起点必须显式打 location 关键帧：只打终点会让方块在第 1 帧
            #   就出现在终点（Blender 关键帧默认常量外插，见 move() 注释）
            self.key_at(blk, f0, location=p.pix(px0, self.PY_BLOCK),
                        scale=(0.0,) * 3)
            self.key_at(blk, f0 + 10, location=p.pix(px0, self.PY_BLOCK),
                        scale=base)
            self._set_tail(blk, self.to_scene_frame(f0 + 10))
            # 「重来」＝从带左端沿带右推进到上排
            self.key_at(blk, f_cnt, location=p.pix(
                self.PX_BELT_L + 240 + i * 128, self.PY_BLOCK))
            self._set_tail(blk, self.to_scene_frame(f_cnt))
            self.drift(blk, f_cnt + 6, end, dz=0.012, period=20)

        # ---- f4325：4 个指示灯逐个亮（计数进度 0→4）----
        for i in range(4):
            led = self.ball(f"led_{i}", px=self.PX_BELT_L + 240 + i * 128,
                            py=self.PY_LED, r_px=12,
                            color=style.WHITE, emission=style.PURPLE,
                            emission_strength=0.0)
            f0 = f_cnt + 6 * i
            self.key_at(led, f0, scale=(0.0,) * 3)
            self.key_at(led, f0 + 6, scale=(1.0,) * 3)
            self.emis(led, [(f0, 0.0), (f0 + 6, 1.0)])

        # ---- `4 条 / 周期` 整词落定（无中间值）----
        # 拉丁数字 + 中文混排：小数号避免与下方品牌行重叠
        # （4 条 / 周期 里「4」是拉丁字形，ink 已按投影的拉丁比例换算）
        counter = self.caption("4 条 / 周期", name="counter", py=self.PY_COUNTER,
                               ink=74)
        self.enter_base(counter, f_cnt + 6, 14, 0.0)
        self.breathe(counter, until=end, amount=0.012, period=60)

        # ---- f4365：标签 AMD Zen 4（紫）----
        brand = self.caption("AMD Zen 4", name="brand", py=self.PY_BRAND,
                             ink=40, color=style.PURPLE,
                             emission=style.PURPLE, emission_strength=0.55)
        self.enter_base(brand, f_brand, 20, 0.0)
        self.breathe(brand, until=end, amount=0.02, period=60)


if __name__ == "__main__":
    OB09().render()
