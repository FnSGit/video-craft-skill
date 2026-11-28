"""OB05 功耗墙：电就这么多（分镜表 OB05，f2402-2793，392 帧）。

## 版面（屏幕像素行；内容安全区 90-630，字幕带 637-690）
| 元素 | py | 墨迹高 | 占行 |
|---|---|---|---|
| 标题「为什么不全是重活核？」 | 152 | 80 | 112-192 |
| 4 个灯泡 | 262 | ⌀68 | 228-296 |
| 5 片散热片 | 380 | 92 | 334-426 |
| `253 W` | 500 | 96 | 452-548 |
| `最大睿频功耗` | 596 | 63 | 564-627 |

## 节拍（全部从 timeline 取全片绝对帧号）
  S18 f2402 问句标题淡入
  S19 f2498 4 个灯泡点亮（emission 0→2.4，12 帧）
  S20 f2544 散热片从下方升起（每片错峰 6 帧）；f2604 `253 W` 缩放脉冲
  S21 f2824 下一镜头接管（本场景在 f2793 收）

## 数字
`253 W` = i9-14900K 最大睿频功耗（调研 §3.3 / N7，Intel 官方规格页 ★★★）。
自建算例 #9：4 × 60 W = 240 W ≈ 253 W（差 13 W ≈ 5%）→ 画面只写 `253 W`，
不写「= 240 W」；画 4 个灯泡对应解说「相当于四盏 60 瓦白炽灯同时全亮」。

## 偏离分镜表
1. 分镜表「4 个灯泡逐个 breathe」→ 灯泡同时点亮（解说词就是「四盏同时全亮」），
   「逐个」的节奏改由散热片 5 片错峰升起承担。
2. 薄板（`plate()`）的 scale 是**非等比**的（w_px/ppu, thickness, h_px/ppu），
   而 `enter()` / `breathe()` 都把 scale 写成等比元组，会把薄板压成方块
   （实测踩过：散热片 scale 被写成 (1,1,1)，变成一整块盖住画面）。
   所以薄板的入场与持续动作一律走 **location 位移**，不碰 scale。
"""
import os
import sys

# ⚠ 必须放在任何 `from common...` 之前（Blender 5.x 清空 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402


class OB05(TimedScene):
    span = ["S18", "S19", "S20"]

    PY_TITLE, PY_BULB, PY_FIN, PY_POWER, PY_LABEL = 152, 268, 386, 500, 592

    def enter_base(self, ob, f0, dur, s0=0.0):
        """按原 scale 比例缩放入场并推进 per-object 游标。

        ⚠ 两件事一起做：
        1. `key_at()` **不推进游标**（游标停在场景第 1 帧），随后 `breathe()`
           会从第 1 帧回写 scale，覆盖入场帧（症状：后段元素首帧就满尺寸）。
        2. `plate()` 的 scale 是**非等比**的（w/ppu, thickness, h/ppu），
           等比缩放入场会把它还原成 1×1×1 立方体。按比例缩放才对。
        """
        base = tuple(ob.scale)
        self.key_at(ob, f0, scale=tuple(v * s0 for v in base))
        self.key_at(ob, f0 + dur, scale=base)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_bulb = F("S18"), F("S19")
        f_sink, end = F("S20"), F("S21") - 1
        p = self.proj()

        # ---- 标题（问句式）----
        # 首帧即入场起点：从 0.86 起（从 0 起第一帧整帧空白，「画面太空」必不过）
        title = self.caption("为什么不全是重活核？", name="title",
                             py=self.PY_TITLE, ink=style.INK_LABEL)
        self.enter_base(title, f_title, 16, 0.86)
        self.breathe(title, until=end, amount=0.015, period=70)

        # ---- 4 个白炽灯泡：自发光（不用真实点光源，见分镜表注意）----
        for i in range(4):
            px = 640 + (i - 1.5) * 150
            # 灯泡给 42px 半径（首帧密度 + 「四盏灯」的体量感）
            b = self.ball(f"bulb_{i}", px=px, py=self.PY_BULB, r_px=54,
                          color=style.WHITE, emission=style.WHITE,
                          emission_strength=0.0)
            self.enter_base(b, f_title, 16, 0.9)
            self.emis(b, [(f_bulb, 0.0), (f_bulb + 12, 2.4)])
            self.breathe(b, until=end, amount=0.06, period=45)

        # ---- 散热片：5 片薄板等距竖排，从画面下方逐个升起 ----
        # 薄板 scale 非等比，全程只用 location（见模块 docstring 偏离 2）
        for i in range(5):
            px = 640 + (i - 2) * 60
            fin = self.plate(f"fin_{i}", px=px, py=self.PY_FIN, w_px=26,
                             h_px=92, thickness=0.14, color=style.DIM)
            f0 = f_sink + i * 6
            # ⚠ **不能从下方升起**。散热片落点行 335-432、`253 W` 在 459-554、
            #   `最大睿频功耗` 在 557-627 —— 纵向路径必然穿过这两行文字。
            #   实测 f2575 的 `253 W` 被灰条切成三段，读成穿模。
            #   改从**左侧水平滑入**：散热片自身只占 335-432 行，横移不碰任何文字。
            #   ⚠ 五片必须**同速同时**滑动（起点 = 目标 − 常量偏移），
            #   否则相邻片会互相穿越；错峰的 6 帧只用于「依次到位」的观感，
            #   用同速就能保持相对间距恒定。
            OFF = 760
            start = p.pix(px - OFF, self.PY_FIN)
            goal = p.pix(px, self.PY_FIN)
            # 入场前钉在画外：Blender 关键帧默认常量外插，只打 f0 起
            # 的 location 会让散热片在第 1 帧就停在目标行（画面正中）。
            self.key_at(fin, f_title, location=p.pix(px - OFF - 200, self.PY_FIN))
            self.key_at(fin, f0, location=start)
            self.key_at(fin, f0 + 30, location=goal)
            self._set_tail(fin, self.to_scene_frame(f0 + 90))
            # 落位后上下微移（不碰 scale），保持全程有可察觉动作
            self.key_at(fin, f0 + 60, location=(goal[0], goal[1],
                                                goal[2] + 0.012))
            self.key_at(fin, f0 + 90, location=goal)

        # ---- 大数字 253 W ----
        # 拉丁字形口径：`253 W` 的 em→墨迹比例是 0.72（CJK 是 0.94），
        # 同一 ink 参数下比中文小 23%，乘 1.35 才与标题视觉等重
        power = self.caption("253 W", name="power", py=self.PY_POWER,
                             ink=style.INK_TITLE * 1.35)
        # 首帧就挂上（问句正在问「为什么不」，画面上本该有那个数）
        self.enter_base(power, f_title, 20, 0.62)
        self.breathe(power, until=end, amount=0.01, period=70)

        # ---- 标签 最大睿频功耗 ----
        lab = self.caption("最大睿频功耗", name="power_label",
                           py=self.PY_LABEL, ink=style.INK_TEXT + 8)
        self.enter_base(lab, f_title, 20, 0.62)
        self.breathe(lab, until=end, amount=0.03, period=60)


if __name__ == "__main__":
    OB05().render()
