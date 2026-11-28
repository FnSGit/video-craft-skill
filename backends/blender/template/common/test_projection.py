#!/usr/bin/env python3
"""projection.py 的单元测试 —— 不需要 Blender。

跑法：
    ~/.venvs/video-craft/bin/python backends/blender/template/common/test_projection.py

数据源：下表所有「Blender 实测」列由 `bpy_extras.object_utils.world_to_camera_view`
在默认机位（1280×720 / CAM_LOC(0,-7.2,0.9) / rotX=1.507 / focal 50mm）下
直接算出，是本模块与 Blender 的真实契约。
"""
import math
import os
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import projection  # noqa: E402
from projection import Projection  # noqa: E402

# (x, y, z) -> (col, row)，由 Blender world_to_camera_view 实测
BLENDER_REF = {
    (0, 0, 3): (640.00, -284.09),
    (0, 0, 2): (640.00, -28.97),
    (0, 0, 1): (640.00, 221.62),
    (0, 0, 0): (640.00, 467.79),
    (0, 0, -1): (640.00, 709.67),
    (0, 0, -2): (640.00, 947.37),
    (-3, 0, 0): (-96.37, 467.79),
    (-2, 0, 0): (149.09, 467.79),
    (-1, 0, 0): (394.54, 467.79),
    (1, 0, 0): (885.46, 467.79),
    (2, 0, 0): (1130.91, 467.79),
    (3, 0, 0): (1376.37, 467.79),
}


class TestAgainstBlender(unittest.TestCase):
    """对数：解析公式必须复现 Blender 的权威投影。"""

    def test_world_to_screen_matches_blender(self):
        p = Projection()
        for (x, y, z), (col, row) in BLENDER_REF.items():
            gc, gr = p.to_screen(x, y, z)
            self.assertAlmostEqual(gc, col, delta=0.02, msg=f"x={x},z={z} col")
            self.assertAlmostEqual(gr, row, delta=0.03, msg=f"x={x},z={z} row")

    def test_focal_pixel_conversion(self):
        # f_px = focal/sensor_width*width = 50/36*1280
        self.assertAlmostEqual(Projection().f_px, 50 / 36 * 1280, places=6)


class TestRoundTrip(unittest.TestCase):
    """屏幕 ↔ 世界必须双向可逆（否则排版会静默漂移）。"""

    def test_screen_to_world_to_screen(self):
        p = Projection()
        for col, row in [(640, 360), (200, 110), (1100, 600), (0, 0), (1279, 719)]:
            x, y, z = p.to_world(col, row)
            gc, gr = p.to_screen(x, y, z)
            self.assertAlmostEqual(gc, col, delta=0.01, msg=f"col {col}")
            self.assertAlmostEqual(gr, row, delta=0.01, msg=f"row {row}")

    def test_world_to_screen_to_world(self):
        p = Projection()
        for x, y, z in [(0, 0, 0), (1.5, 0, 1.2), (-2, 0, -1.5), (0.5, 0.8, 0.3)]:
            col, row = p.to_screen(x, y, z)
            gx, gy, gz = p.to_world(col, row, depth_y=y)
            self.assertAlmostEqual(gx, x, delta=1e-6)
            self.assertAlmostEqual(gy, y, delta=1e-9)
            self.assertAlmostEqual(gz, z, delta=1e-6)


class TestLayoutConstants(unittest.TestCase):
    """版式常量必须真的落在它声明的像素位置（这是排版的地基）。"""

    def test_safe_area_rows(self):
        p = Projection()
        _, top_z = 0, p.row_to_depth_offset(projection.CONTENT_TOP_PX)
        # 内容上界的 z 应该高于内容下界的 z（z 上正下负）
        bottom_z = p.row_to_depth_offset(projection.CONTENT_BOTTOM_PX)
        self.assertGreater(top_z, bottom_z)

    def test_subtitle_baseline_inside_band(self):
        p = Projection()
        row = p.to_screen(0, 0, p.row_to_depth_offset(projection.SUBTITLE_BASELINE_PX))[1]
        self.assertGreaterEqual(row, projection.SUBTITLE_TOP_PX)
        self.assertLessEqual(row, projection.SUBTITLE_BOTTOM_PX)

    def test_content_stops_above_subtitle(self):
        """内容下界必须在字幕带上边之上，否则会压字。"""
        self.assertLess(projection.CONTENT_BOTTOM_PX, projection.SUBTITLE_TOP_PX)


class TestScale(unittest.TestCase):
    """尺度换算必须自洽，否则字号全错。"""

    def test_px_per_unit_at_origin(self):
        # 实测 col = 640 + 245.457*x → y=0 平面 245.46 px/单位
        self.assertAlmostEqual(Projection().px_per_unit(0.0), 245.457, delta=0.01)

    def test_ink_height_round_trip(self):
        """ink_height 请求的像素，必须真的给出那个像素。"""
        p = Projection()
        for want in [44, 70, 96, 180]:
            size = p.ink_height(want)
            got = size * p.px_per_unit(0.0) * 0.94
            self.assertAlmostEqual(got, want, delta=0.5, msg=f"ink {want}px")

    def test_ink_height_matches_measured_cjk_samples(self):
        """ink_height 必须复现实测的多字 CJK 契约（这是排版字号的唯一依据）。

        实测（默认机位立起，Blender 渲染量墨迹）：
            「一个立方体」→ 56px 时 Blender size 恰为 0.24
            「90 度」    → 64px 时 0.28
            「中国智造」  → 69px 时 0.30
        单字「国」是例外（墨迹框更小，ratio 0.884），不作为契约。
        """
        p = Projection()
        for want_px, expect_size in [(56, 0.24), (64, 0.28), (69, 0.30)]:
            self.assertAlmostEqual(
                p.ink_height(want_px), expect_size, delta=0.005,
                msg=f"{want_px}px 应得 size={expect_size}")


class TestDegenerate(unittest.TestCase):
    """相机后方必须报错，不能静默返回垃圾像素。"""

    def test_behind_camera_raises(self):
        """相机后方（y 比相机更负）必须报错，不能静默返回垃圾像素。"""
        p = Projection()
        with self.assertRaises(ValueError):
            p.to_screen(0, -100, 0)

    def test_far_row_gives_large_z_not_silent_garbage(self):
        """画面外的行在平面 y=0 上仍数学可达（z 变得很大）。

        这是**故意的**：排版助手允许你请求画面外的位置（渐进入场需要），
        但调用方必须自己做边界检查。这里锁定该语义，防止有人"修"成抛异常
        而破坏入场动画。
        """
        p = Projection()
        x, y, z = p.to_world(640, -2000)
        self.assertGreater(z, 5.0)      # 远在画面之上
        self.assertAlmostEqual(x, 0.0, delta=1e-9)

if __name__ == "__main__":
    unittest.main(verbosity=2)
