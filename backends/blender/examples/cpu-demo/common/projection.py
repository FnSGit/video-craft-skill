"""屏幕空间定位：世界坐标 ↔ 屏幕像素 的精确换算。

⚠ 本模块存在的理由（2026-11-28 实测踩坑，三个并行构建 agent 各自独立撞上）：

**Blender 的 3D 世界里没有「屏幕竖直轴」这个坐标。** 模板 V1 把世界 `y` 当成
屏幕竖直方向（`SAFE_TOP_Y=2.40` / `SUBTITLE_Y=-3.50` 等常量），这是**错的**：

| 世界轴 | 真实含义（默认机位视线 ≈ +Y） |
|---|---|
| x | 屏幕水平（左负右正） |
| y | **景深**（离相机远近），不是竖直 |
| z | 屏幕竖直（上正下负） |

实测（1280×720，CAM_LOC=(0,-7.2,0.9)，rotX=1.507，focal=50mm）：
同一 `size=0.53` 的「国」字，平躺在 XY 平面时墨迹高 **8px**，
绕 X 轴立起后 **115px** —— 差 14.4 倍。因为文字平面法线 (0,0,1) 与相机视线
夹角 86.3°，掠射把字形几乎压成一条线。**所有文字都必须立起**，
定位必须按屏幕像素而不是世界 y。

所以本模块把「按屏幕像素排版」做成唯一实现：
    py = projection()
    x, y, z = py.pix(px, py_px)          # 屏幕像素 → 世界坐标
    py.ink_height(70)                     # 想要 70px 墨迹 → 需要多大字号

所有公式对 `bpy_extras.object_utils.world_to_camera_view` 验证过，误差 < 0.005px。
纯数学，不 import bpy，可脱离 Blender 单测（见 test_projection.py）。
"""
from __future__ import annotations

import math

# ---- 画幅（与 remotion / manim 一致）----
W, H = 1280, 720

# ---- 默认机位（style.CAM_* 必须与之一致；改机位则本模块全部失效，需重新标定）----
# 俯角 26°、焦距 44mm：既能看见体积（侧面投影 sin26 = 43.8%），
# 又不会像 40°+ 那样把内容压扁到看不清文字。
DEFAULT_CAM_LOC = (0.0, -7.2 * 0.4383711, 0.10 + 7.2 * 0.8989300)
DEFAULT_CAM_ROT_X = 1.5707963 - 0.4538620
DEFAULT_FOCAL_MM = 44.0
DEFAULT_SENSOR_WIDTH_MM = 36.0

# ---- 屏幕版式（remotion 规范：字幕带 y637–690；内容不能压上去）----
# ---- 墨迹/em 比例（实测，默认机位、立起、1280×720）----
# CJK 多字：0.951/0.931/0.937/0.923 → 取 0.94
# 拉丁大写：0.693（大写字高只有 0.7em 左右）→ 取 0.70
# 两者比值 ≈ 1.33：**同样名义 size 的英文比中文矮三分之一**，
# 所以混排时拉丁文本要把 size 乘 1.33 才与中文等重（构建 agent 实测 1.35 吻合）。
INK_RATIO_CJK = 0.940
INK_RATIO_LATIN = 0.700

SUBTITLE_TOP_PX = 637
SUBTITLE_BOTTOM_PX = 690
SUBTITLE_BASELINE_PX = 663       # 字幕墨迹中心行
CONTENT_TOP_PX = 90              # 内容上界（HUD 之下）
CONTENT_BOTTOM_PX = 630          # 内容下界（字幕带上边留 7px）
TITLE_PX = 110                   # 标题行
CENTER_ROW_PX = 360              # 画面竖直中心


class Projection:
    """针孔投影：世界坐标 ↔ 屏幕像素（左上原点）。

    ⚠ V2 起支持**任意机位**（含偏航 yaw）。数学上只有一处变化：
    不再假设「相机只绕 X 轴转」，而是直接用 4×4 相机矩阵的逆。

        [to_screen]  world → 相机空间（R⁻¹·(p−c)）→ 除以深度 → 像素
        [to_world]   屏幕像素 → 相机空间射线 → 与目标平面求交 → 世界

    这样 `camera_34()` 那种「俯 26° + 偏 12°」的机位也能精确排版；
    V1 的解析式只解算单轴俯仰，带 yaw 会算错（实测 px 落位偏 26 px）。
    """

    def __init__(self, width=W, height=H, cam_loc=DEFAULT_CAM_LOC,
                 cam_rot_x=DEFAULT_CAM_ROT_X, focal_mm=DEFAULT_FOCAL_MM,
                 sensor_width_mm=DEFAULT_SENSOR_WIDTH_MM, rot_y=0.0):
        self.w, self.h = width, height
        self.cam = tuple(cam_loc)
        self.theta = cam_rot_x
        self.rot_y = rot_y
        self._cos = math.cos(self.theta)
        self._sin = math.sin(self.theta)
        self._cy = math.cos(rot_y)
        self._sy = math.sin(rot_y)
        self._build_basis()
        # 焦距换算到像素：f_px = focal / sensor_width * width
        self.f_px = focal_mm / sensor_width_mm * width

    def _build_basis(self):
        """相机三轴（世界空间）：right / up / forward。"""
        c, s = self._cos, self._sin
        cy, sy = self._cy, self._sy
        # R = Rz(yaw) @ Rx(theta)；Blender 相机看向**自身 −Z**。
        # R @ (0,0,-1) = (−sinψ sinθ,  cosψ sinθ, −cosθ)
        # R @ (0,1, 0) = (−sinψ cosθ,  cosψ cosθ,  sinθ)
        # R @ (1,0, 0) = ( cosψ,       sinψ,       0   )
        fwd = (-sy * s, cy * s, -c)
        up = (-sy * c, cy * c, s)
        right = (cy, sy, 0.0)
        self._fwd, self._up, self._right = fwd, up, right

    def _cam_space(self, x, y, z):
        d = (x - self.cam[0], y - self.cam[1], z - self.cam[2])
        return (d[0] * self._right[0] + d[1] * self._right[1] + d[2] * self._right[2],
                d[0] * self._up[0] + d[1] * self._up[1] + d[2] * self._up[2],
                d[0] * self._fwd[0] + d[1] * self._fwd[1] + d[2] * self._fwd[2])

    # ---------- 世界 → 屏幕 ----------
    def to_screen(self, x, y, z):
        """世界坐标 → (col, row) 像素。左上原点。"""
        xc, yc, dc = self._cam_space(x, y, z)
        if dc <= 1e-6:
            raise ValueError(f"点在相机之后或过近：depth={dc:.4f}")
        return self.w / 2.0 + self.f_px * xc / dc, self.h / 2.0 - self.f_px * yc / dc

    # ---------- 屏幕 → 世界 ----------
    def _ray(self, col, row):
        """屏幕像素 → 世界空间单位射线方向。"""
        dx = (col - self.w / 2.0) / self.f_px
        dy = (self.h / 2.0 - row) / self.f_px
        return tuple(dx * self._right[i] + dy * self._up[i] + self._fwd[i] for i in range(3))

    def to_world(self, col, row, depth_y=0.0):
        """屏幕像素 → 世界坐标，落在 **y = depth_y 的竖直平面**上（V1 语义）。

        ⚠ V2 起这个语义在斜机位下会把物体放到很远的深度。结构体请改用
        `TimedScene.solid()` / `ground_point()`（按地面求交）。
        """
        v = self._ray(col, row)
        if abs(v[1]) < 1e-9:
            raise ValueError("射线与世界 y 平行，无法落在 y 平面")
        t = (depth_y - self.cam[1]) / v[1]
        if t <= 0:
            raise ValueError(f"该像素在 y={depth_y} 平面上位于相机之后")
        return self.cam[0] + t * v[0], depth_y, self.cam[2] + t * v[2]

    def ground_point(self, col, row, plane_z=0.0):
        """屏幕像素 → 世界坐标，落在 **z = plane_z 的水平面（地面）**上。

        3D 布局的主力函数：分镜给的 px/py 本来就能当「桌面上的落点」用。
        """
        v = self._ray(col, row)
        if abs(v[2]) < 1e-9:
            raise ValueError("射线与地面平行")
        t = (plane_z - self.cam[2]) / v[2]
        if t <= 0:
            raise ValueError(f"该像素 {col},{row} 的地面交点在相机之后"
                             f"（地面在画面上沿之外？plane_z={plane_z}）")
        return self.cam[0] + t * v[0], self.cam[1] + t * v[1], plane_z

    def pix(self, col, row, depth_y=0.0):
        """简写：to_world(col, row, depth_y)。"""
        return self.to_world(col, row, depth_y)

    # ---------- 尺度 ----------
    def px_per_unit(self, depth_y=0.0):
        """在深度 depth_y 处，1 个世界单位对应多少屏幕像素。

        用于把「世界 size」和「屏幕像素」互相换算。
        x 方向与 z 方向在 y=0 平面相等（实测 245.46 px/单位）。
        """
        depth = (depth_y - self.cam[1]) * self._sin - (0.0 - self.cam[2]) * self._cos
        if depth <= 1e-6:
            raise ValueError(f"depth 无效：{depth}")
        return self.f_px / depth

    def ink_height(self, px, ink_ratio=INK_RATIO_CJK, depth_y=0.0):
        """想要墨迹高 px 像素 → 返回 Blender text 对象的 data.size。

        ink_ratio：em 框里真实墨迹所占高度比例。默认机位立起时实测：
            「一个立方体」size.24 → 56px   ratio 0.951
            「90 度」    size.28 → 64px   ratio 0.931
            「中国智造」  size.30 → 69px   ratio 0.937
        多字 CJK 取 0.940。

        ⚠ 单字与拉丁字母不同：`「国」size.53 → 115px = 0.884`（单字墨迹框更小）；
        `「ABC」size.30 → 53px = 0.720`（大写字高只有 0.7em）；
        `「Hg」size.30 → 68px = 0.923`（g 有下伸部，总高反而接近 CJK）。
        混排时按最长的那行估，或直接出图量。
        """
        return px / (ink_ratio * self.px_per_unit(depth_y))

    def row_to_depth_offset(self, row):
        """某个屏幕行在 y=0 平面上对应的 z（竖直位置）。

        排版时常用：给一个屏幕行，拿 z 值直接摆在原点平面上。
        """
        _, _, z = self.to_world(self.w / 2.0, row)
        return z

    # ---------- 版式助手 ----------
    def safe_area(self):
        """内容安全区（屏幕像素）：(left, top, right, bottom)。"""
        return (0, CONTENT_TOP_PX, self.w, CONTENT_BOTTOM_PX)

    def subtitle_slot(self):
        """字幕带（屏幕像素）：(top, bottom)。"""
        return (SUBTITLE_TOP_PX, SUBTITLE_BOTTOM_PX)


_default = None


def projection(**kw) -> Projection:
    """默认机位的 Projection 单例（kw 只在需要非默认机位时传）。

    ⚠ **场景脚本不要用这个工厂**，用 `TimedScene.proj()`。
    本工厂读不到 Blender 的相机——它只能返回硬编码默认机位 (0,-7.2,0.9)。
    它的用途是「没有 Blender 环境」的纯数学测试（test_projection.py）。

    曾经有个场景这样绕：给 `projection._default` 赋值一个非默认机位，
    想让 `proj()` 跟着变。`TimedScene.proj()` 现在读真实相机，
    **这种钉单例的写法会静默失效**——不抛异常，只是构图悄悄偏掉
    （实测 OB08：相机仍在 7.2、坐标按 6.6 算，主体整体偏小 5.44%→6.51%）。
    改机位就老老实实改 `scene.camera.location`。
    """
    global _default
    if kw:
        return Projection(**kw)
    if _default is None:
        _default = Projection()
    return _default
