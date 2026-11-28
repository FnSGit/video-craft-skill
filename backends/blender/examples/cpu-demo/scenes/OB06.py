"""OB06 频率的天花板：一千二百倍（分镜表 OB06，f2824-3205，382 帧）。

## 版面（屏幕像素；内容安全区 90-630，字幕带 637-690）
| 元素 | py | 墨迹高 | 横向 |
|---|---|---|---|
| 标题「提频这条路早就走到头了」 | 140 | 80 | 居中 |
| `5 MHz` / `6.0 GHz` | 250 | 80（拉丁口径 → 请求 104） | 330 / 950 |
| 阶梯轴（低台→竖升→高台） | 330 | — | 140→1030 |
| `8086 · 1978` / `i9-14900K · 2023` | 392 | 47 | 330 / 950 |
| `× 1,200` | 510 | 96（拉丁口径 → 请求 126） | 居中 |

## 节拍（全部从 timeline 取全片绝对帧号）
  S21 f2824 标题淡入
  S22 f2899 阶梯轴 draw-on（40 帧）+ 两个节拍点入场
        8086 点慢闪（每 6 帧一次 ≈ 5 Hz，峰值 0.9）
        14900K 点快闪（每 2 帧一次 = 15 Hz，峰值 = 强调色上限 1.15）
        f2959 `5 MHz` + 年代淡入（解说「8086 是 5 兆赫」）
        f3019 `6.0 GHz` + 年代淡入（解说「是 6 千兆赫」）
  S23 f3103 两点同框；f3143 `× 1,200` 淡入
  到 f3205 收

## 数字（分镜表事实清单 + 自建算例 #2）
- `5 MHz` = Intel 8086 主频（调研 §0 / §3.2，Intel ★★★）
- `6.0 GHz` = i9-14900K P 核最高睿频（调研 §3.3，Intel 官方规格页 ★★★）
- `× 1,200`：6,000 MHz ÷ 5 MHz = 1,200 精确算术；两端都是标称规格，
  解说词取「约一千二百倍」，画面按分镜表写 `× 1,200`

## 偏离分镜表
1. **脉冲频率**：分镜表写 8086 以 5 Hz、14900K 以 30 Hz 脉冲。30 Hz 在 30 fps
   下等于每帧一次，EEVEE 渲出来是一片糊，与「快闪 vs 慢闪」的可读性目标相反。
   改为 8086 每 6 帧（5 Hz）、14900K 每 2 帧（15 Hz，已接近帧率上限），
   并加第二层区分（峰值 0.9 vs 1.15，后者已到强调色上限）。
2. **拉丁数字的字号口径**：`ink_height()` 的 em→墨迹比例 0.94 是 CJK 的；
   数字与大写字母实测只有 0.72（`5 MHz` 请求 80px 实渲 56px，
   `× 1,200` 请求 96px 实渲 71px）。这里乘 1.31 换算到拉丁口径，
   使「频率数字」与「中文标题」视觉等重。
3. 分镜表没给频率文字与年代小字的位置，按「数字贴节拍点上方、年代贴轴下方」布位。
"""
import os
import sys

# ⚠ 必须放在任何 `from common...` 之前（Blender 5.x 清空 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene  # noqa: E402
from common import style, projection  # noqa: E402

# 拉丁字形的墨迹比例（公共层常量 projection.INK_RATIO_LATIN = 0.700，
# CJK 是 0.940）。同样名义 ink 参数下英文比中文矮 0.94/0.70 ≈ 1.34 倍，
# 所以拉丁文本的 ink 要乘这个比值才与中文视觉等重。
LATIN_K = projection.INK_RATIO_CJK / projection.INK_RATIO_LATIN


class OB06(TimedScene):
    span = ["S21", "S22", "S23"]

    PY_TITLE, PY_FREQ, PY_AXIS, PY_ERA, PY_RATIO = 146, 258, 392, 458, 538
    PX_OLD, PX_NEW = 330, 950
    AXIS_LO, AXIS_HI = 392, 330          # 低台 / 高台的行（轴线中心行）
    X_LEFT, X_RIGHT = 140, 1030          # 轴的两端

    def enter_np(self, ob, f0, dur, s0):
        """缩放入场 s0 → 1，并推进 per-object 游标。

        ⚠ `key_at()` **不推进游标**（游标还停在场景第 1 帧），随后调
        `breathe()` 会从第 1 帧开始写 scale 关键帧，把入场的关键帧覆盖掉——
        症状是「后段才该出现的元素在首帧就已满尺寸」（实测踩过）。
        所以入场后必须显式 `_set_tail()`。
        """
        self.key_at(ob, f0, scale=(s0,) * 3)
        self.key_at(ob, f0 + dur, scale=(1.0,) * 3)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_axis = F("S21"), F("S22")
        f_old, f_new = f_axis + 60, f_axis + 120      # 2959 / 3019
        f_cmp = F("S23")
        end = tl.end_of("S23")
        p = self.proj()

        # ---- 标题 ----
        title = self.caption("提频这条路早就走到头了", name="title",
                             py=self.PY_TITLE, ink=style.INK_LABEL)
        self.enter_np(title, f_title, 16, 0.86)
        self.breathe(title, until=end, amount=0.015, period=70)

        # ---- 阶梯轴：左低台 → 竖升 → 右高台（有方向性，不是对称块）----
        # plate() 的 scale 非等比，动画只按比例改 scale.x，保留 y/z
        segs = [
            # name, 左端 px, 右端 px, 行, 高
            ("axis_lo", self.X_LEFT, self.PX_OLD, self.AXIS_LO, 30),
            ("axis_rise", self.PX_OLD - 7, self.PX_OLD + 7,
             (self.AXIS_LO + self.AXIS_HI) // 2, self.AXIS_LO - self.AXIS_HI),
            ("axis_hi", self.PX_OLD, self.X_RIGHT, self.AXIS_HI, 30),
        ]
        for nm, x0, x1, py, h in segs:
            seg = self.plate(nm, px=(x0 + x1) // 2, py=py, w_px=x1 - x0,
                             h_px=max(h, 30), thickness=0.12, color=style.WHITE)
            full = tuple(seg.scale)
            # draw-on：水平段沿 +x 从 58% 长到 100%，竖升段沿 +z 从 58% 长到 100%。
            # ⚠ 首帧就给 58% 而不是 0：分镜表把 draw-on 排在 S22（f2899），
            #   但 S21 有 75 帧，从 0 起会让首帧只剩标题（实测墨迹 1.74%）；
            #   「提频这条路」这句本来该有一条路在画面里。
            vertical = h > (x1 - x0)
            if vertical:
                start = (full[0], full[1], full[2] * 0.58)
            else:
                start = (full[0] * 0.58, full[1], full[2])
            self.key_at(seg, f_title, scale=start)
            self.key_at(seg, f_axis + 40, scale=full)
            self._set_tail(seg, self.to_scene_frame(f_axis + 40))

        # ---- 两个节拍点 ----
        old = self.ball("beat_8086", px=self.PX_OLD, py=self.AXIS_LO,
                        r_px=26, color=style.WHITE, emission=style.WHITE,
                        emission_strength=0.0)
        new = self.ball("beat_14900", px=self.PX_NEW, py=self.AXIS_HI,
                        r_px=26, color=style.WHITE, emission=style.PURPLE,
                        emission_strength=0.0)
        # 两个节拍点在 S21 就已微弱在场（0.55），S22 长满——
        # 「这条路走到头了」的画面里该能看到两端的点
        for ob in (old, new):
            self.enter_np(ob, f_title, 14, 0.72)

        # 8086：每 6 帧一次脉冲（5 Hz），峰值 0.9；到 f_cmp 前停
        k_old = [(f_axis + 34, 0.0)]
        f = f_axis + 34
        while f + 6 <= f_cmp:
            k_old += [(f + 3, 0.9), (f + 6, 0.0)]
            f += 6
        self.emis(old, k_old)

        # 14900K：每 2 帧一次（15 Hz）；峰值取强调色上限（紫超过 1.15 会截顶成白，
        # 见 style.EMISSION_MAX_ACCENT），靠「闪得密」而不是「闪得亮」区分
        k_new = [(f_axis + 34, 0.0)]
        f = f_axis + 34
        while f + 2 <= f_cmp:
            k_new += [(f + 1, style.EMISSION_MAX_ACCENT), (f + 2, 0.0)]
            f += 2
        # S23 同框：保持在强调色上限（紫超过 1.15 会截顶成白）
        # S23 同框：at先停在自己的上限，再让白点（8086）保持暗，对比在「闪速」上
        k_new += [(f_cmp, style.EMISSION_MAX_ACCENT),
                  (f_cmp + 20, style.EMISSION_MAX_ACCENT),
                  (end, style.EMISSION_MAX_ACCENT)]
        self.emis(new, k_new)

        # ---- 频率数字（拉丁口径换算）----
        # 拉丁墨迹校正后 80px 口径 ≈ 78px 实渲；再收到 74 避免压标题
        t_old = self.caption("5 MHz", name="freq_old", px=self.PX_OLD,
                             py=self.PY_FREQ, ink=64 * LATIN_K)
        t_new = self.caption("6.0 GHz", name="freq_new", px=self.PX_NEW,
                             py=self.PY_FREQ, ink=64 * LATIN_K)
        self.enter_np(t_old, f_old, 16, 0.0)
        self.enter_np(t_new, f_new, 16, 0.0)

        # ---- 年代小字 ----
        e_old = self.caption("8086 · 1978", name="era_old", px=self.PX_OLD,
                             py=self.PY_ERA, ink=40 * LATIN_K,
                             color=style.DIM)
        e_new = self.caption("i9-14900K · 2023", name="era_new",
                             px=self.PX_NEW, py=self.PY_ERA,
                             ink=40 * LATIN_K, color=style.DIM)
        # 年代是轴的两端标签，从 S21 就在场（不是「答案」，不必等解说）
        self.enter_np(e_old, f_title + 12, 16, 0.72)
        self.enter_np(e_new, f_title + 16, 16, 0.72)

        # ---- × 1,200（紫强调，全片只有这一处紫大数字之一）----
        ratio = self.caption("× 1,200", name="ratio", py=self.PY_RATIO,
                             ink=style.INK_TITLE * LATIN_K,
                             color=style.PURPLE, emission=style.PURPLE,
                             emission_strength=style.EMISSION_MAX_ACCENT)
        self.enter_np(ratio, f_cmp + 40, 18, 0.0)
        self.key_at(ratio, f_cmp + 72, scale=(1.10,) * 3)
        self.key_at(ratio, f_cmp + 86, scale=(1.0,) * 3)
        self._set_tail(ratio, self.to_scene_frame(f_cmp + 86))
        self.breathe(ratio, until=end, amount=0.015, period=60)


if __name__ == "__main__":
    OB06().render()
