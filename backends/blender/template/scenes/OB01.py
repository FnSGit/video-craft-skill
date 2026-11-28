"""场景脚本模板——每个镜头/物体一个文件（scenes/OBxx.py）。

⚠ 最重要的两行是开头的 sys.path 注入：Blender 5.x 不读 PYTHONPATH，
  不清空 sys.path 的话 `from common.xxx import …` 必然 ModuleNotFoundError。
  （实测 5.3.0，详见 backends/blender/README.md 零节）

这个文件是模板骨架，复制它改 construct() 即可。
分镜对应关系见 script/storyboard_src.md。

持续动作纪律（core/lessons.md 第四片教训「入场即停」）：
  入场后不许完全静止。本模板用 breathe()/turn() 保证全程有可察觉动作。

⚠ 旋转的可见性（实测，见 README §「旋转不可见的坑」）：
  **轴对称物体绕自身对称轴旋转，像素级完全不可见**——立方体绕 Y 转 90°、
  圆锥绕 Y 转 90°，渲染结果逐字节相同（单面光源下各面灰度一致）。
  要「看到物体在转」，必须满足其一：
    ① 物体有方向性（文本、箭头、L 形、非等高长方体）
    ② 材质有纹理或多面不同色（每个面单独赋材质）
    ③ 多光源/HDRI 环境让各面明暗不同
  本示例用「文本 + 位移」展示：文本绕 Y 转 90° 有 27473 px 变化。
"""
import math
import os
import sys

# ⚠ 必须放在任何 `from common...` 之前（Blender 5.x 清空了 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402


class OB01(TimedScene):
    # 本场景覆盖的 timeline 事件（帧预算核对用；render.sh 从分镜表读帧区间）
    span = ["S01", "S02"]

    def construct(self):
        tl = self.timeline()
        f2 = tl.frame_of("S02")
        f_end = tl.end_of("S02")

        # ⚠ 所有文字都用 caption()：位置与字号**按屏幕像素**给。
        #   不要用 text(loc=世界坐标)——世界 y 是景深不是竖直轴，
        #   且文字默认平躺会被掠射压扁 14.4 倍（实测，见 common/projection.py）。
        # 标题：屏幕第 110 行（内容上界附近），墨迹 96px
        title = self.caption("一个立方体", name="title", px=640, py=145,
                             ink=style.INK_TITLE, color=style.WHITE)
        self.show(title, until=f2)
        self.breathe(title, until=f_end, amount=0.02, period=70)

        # 主体：立方体（居中，1.4 世界单位 ≈ 画面 60% 高）
        # 立方体是 3D 物体，用世界坐标是对的；只有文字需要按像素排版
        # emission 上限按 Base Color 取（style.py）：白底紫光 ≤0.55，超了截白
        cube = self.cube("cube", loc=(0, 0, 0.3), size=1.4,
                         color=style.WHITE, emission=style.PURPLE,
                         emission_strength=style.EMISSION_MAX_ACCENT)
        self.show(cube, until=f2)

        # S02 期间：立方体**位移 + 缩放**展示（不用旋转——轴对称旋转不可见）
        self.move(cube, to=(1.2, 0, 0.3), until=f_end, frames=60)
        self.breathe(cube, until=f_end, amount=0.04, period=50)

        # 标签：屏幕第 600 行（内容下界 630 之上），墨迹 80px
        # ⚠ 紫底紫光单面光上限 0.70；旧版写 1.5 实测渲成近白（B−R 中位 +7）
        label = self.caption("90 度", name="label", px=640, py=580,
                             ink=style.INK_LABEL, color=style.PURPLE,
                             emission=style.PURPLE,
                             emission_strength=style.EMISSION_MAX_TINTED)
        self.show(label, until=f_end)
        self.breathe(label, until=f_end, amount=0.06, period=45)


if __name__ == "__main__":
    OB01().render()
