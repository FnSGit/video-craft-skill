"""OB08 分支预测：猜与倒带（分镜表 OB08，f3676-4072，397 帧）。

## 相机（与 OB07 不同！）
承接 OB07 的 dolly 落点，整镜保持 **6.6 不运镜**（分镜表原文）。所以
`setup()` 里把**场景相机**搬到 (0,-6.6,0.9)。
⚠ `proj()` 现在读真实相机的 location/rotation/lens，钉 `projection._default`
单例不再生效（旧版那样写会让相机停在 7.2、坐标按 6.6 算，全偏）。

## 版面（6.6 机位，屏幕行；内容安全区 90-630，字幕带 637-690）
```
   (标题 146)
        (预测器 240)  (? 240)

   180 ┌───────────────────┐ 760
       │   带    ↑跑动点    │        ┌→ 猜对：一拍不浪费 (1030,285)
       └───────────┬───────┘ 430    │
                   └── 岔路口 780 ──┤
                                    └→ 猜错：全部作废   (1030,545)
```
带从左侧来，右端接岔路口，两条竖直箭头一上一下。

## 节拍（全部从 timeline 取全片绝对帧号）
  S27 f3676 标题淡入
  S28 f3724 分叉箭头 draw-on（24 帧）；预测器入场；带面跑动点持续右移
  S29 f3849 **带停住**：跑动点停止位移（其余物体继续微动，否则判真静）
  S30 f3939 预测器 emission 1.2→2.0（指向「上」）；4 个半成品方块沿上分叉滑入
  到 f4072 收

## 偏离分镜表
1. `question`：分镜表括号里给的方案是「白 + 紫 emission 2.0 的文本 `?`」，
   本片调色板只有 白/紫/灰（style.py 无 GLOW_ORANGE），照括号方案做。
2. 「带停住」需要可观察证据：分镜表只说「belt 位移速率 0」，但带本身静止
   看不出「停」。这里加 2 个**带面跑动点**持续右移，f3849 后停住 —— 这是
   「整条线就得停」唯一可读的证据。
3. `plate()` 的 scale 是非等比的，`breathe()` 会把 scale 写成等比元组、
   把薄板还原成 1×1×1 立方体（实测踩过，整帧糊成灰块）。本文件所有薄板
   的持续动作一律走 **location 微位移**。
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

CAM_DIST = 6.6          # 承接 OB07 的 dolly 落点，本镜不运镜


class OB08(TimedScene):
    span = ["S27", "S28", "S29", "S30"]

    PY_TITLE, PY_PRED = 146, 268
    PY_BELT = 430
    PX_BELT_L, PX_BELT_R = 60, 742        # 带的左右端（宽 682，止于岔口前）
    PX_FORK = 770                          # 岔路口（带的右端外）
    PX_BRANCH = 890                        # 两条分叉的箭头终点横位置
    PY_UP_END, PY_DN_END = 280, 548        # 上/下分叉的终点行
    PX_LABEL = 1108                        # 结论标签（分叉右侧）

    # ---------- 辅助 ----------
    def setup(self):
        """承接 OB07 dolly 落点：相机搬到 6.6，整镜不运镜。

        ⚠ 必须真搬相机。旧版钉 `projection._default` 单例，相机仍在 7.2——
        按 6.6 算出的坐标在 7.2 机位下渲出来全偏（`proj()` 现在读真实相机，
        单例不再生效）。
        """
        super().setup()
        self.scene.camera.location = (0.0, -CAM_DIST, 0.9)

    def enter_base(self, ob, f0, dur, s0=0.0):
        """按**原 scale 的比例**缩放入场（保留 plate 的非等比 scale）。"""
        base = tuple(ob.scale)
        self.key_at(ob, f0, scale=tuple(v * s0 for v in base))
        self.key_at(ob, f0 + dur, scale=base)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def drift(self, ob, f_from, f_to, dz=0.015, period=18):
        """持续微位移（替代 breathe()，不碰 scale）。"""
        loc = tuple(ob.location)
        k = 0
        f = f_from
        while f <= f_to:
            self.key_at(ob, f, location=(loc[0], loc[1],
                                         loc[2] + (dz if k % 2 == 0 else -dz)))
            f += period
            k += 1
        self.key_at(ob, f_to, location=loc)
        self._set_tail(ob, self.to_scene_frame(f_to))
        return ob

    def arrow(self, name, px0, py0, px1, py1, w_px=9, color=style.WHITE):
        """有方向性的箭头：杆 + 三角头，从 (px0,py0) 指向 (px1,py1)。"""
        dx, dy = px1 - px0, py1 - py0
        length = math.hypot(dx, dy)
        # 绕 Y 轴转 θ 会把 +x 映到 (cosθ, 0, -sinθ)。屏幕行增大 = 世界 z 减小
        # （z = (468-row)/ppu），所以 dy 与 -dz 同号 → θ = atan2(dy, dx) 才对。
        ang = math.atan2(dy, dx)
        shaft = self.plate(f"{name}_s", px=(px0 + px1) / 2,
                           py=(py0 + py1) / 2, w_px=length * 0.76,
                           h_px=w_px, thickness=0.12, color=color)
        # 杆用 mesh 平移后旋转（plate 的原点在中心，转完中心不动）
        shaft.rotation_euler = (0.0, ang, 0.0)
        # 三角头：XZ 平面网格（法线 +Y，正对相机），尖端指向 (px1,py1)
        p = self.proj()
        s = p.px_per_unit(0.0)
        hw, hl = w_px * 2.2 / s, w_px * 3.6 / s
        me = bpy.data.meshes.new(f"{name}_m")
        me.from_pydata([(0, 0, -hw), (0, 0, hw), (hl, 0, 0)], [], [(0, 1, 2)])
        me.update()
        tri = bpy.data.objects.new(f"{name}_h", me)
        self.scene.collection.objects.link(tri)
        tri.data.materials.append(style.principled(f"{name}_mat", color))
        sol = tri.modifiers.new("solid", "SOLIDIFY")
        sol.thickness = 0.12
        sol.offset = 0.0
        tri.location = p.pix(px1, py1)
        tri.rotation_euler = (0.0, ang, 0.0)
        return shaft, tri

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_fork = F("S27"), F("S28")
        f_stop, f_pred = F("S29"), F("S30")
        end = tl.end_of("S30")
        p = self.proj()

        # ---- 标题 ----
        title = self.caption("麻烦出在岔路口", name="title",
                             py=self.PY_TITLE, ink=74)
        self.enter_base(title, f_title, 18, 0.86)
        self.breathe(title, until=end, amount=0.015, period=70)

        # ---- 传送带（承接 OB07：同尺寸同材质，居中偏左）----
        belt = self.plate("belt2", px=(self.PX_BELT_L + self.PX_BELT_R) // 2,
                          py=self.PY_BELT, w_px=self.PX_BELT_R - self.PX_BELT_L,
                          h_px=44, thickness=0.30, color=style.WHITE)
        self.enter_base(belt, f_title, 18, 1.0)

        # ---- 带面跑动点：2 个灰点持续右移 → f3849 停住 ----
        # 「停住」的唯一可读证据（带本身静止看不出「整条线停了」）
        for i in range(2):
            r = self.plate(f"runner{i}", px=self.PX_BELT_L + 110 + i * 230,
                           py=self.PY_BELT - 26, w_px=16, h_px=16,
                           thickness=0.10, color=style.DIM)
            self.enter_base(r, f_title + 6 + i * 6, 12, 0.75)
            cur, x = f_title + 20, self.PX_BELT_L + 110 + i * 230
            xmax = self.PX_BELT_R - 70 - (1 - i) * 150   # 两个点停在不同的 x
            while cur + 30 <= f_stop:
                x = min(x + 120, xmax)
                self.key_at(r, cur + 30, location=p.pix(x, self.PY_BELT - 26))
                cur += 30
            # 停住：末位保持到场景结束（速度 0）
            self.key_at(r, f_stop, location=r.location)
            self.key_at(r, end, location=r.location)
            self._set_tail(r, self.to_scene_frame(end))

        # ---- 岔路口：两条竖直分叉箭头（一上一下）----
        up_s, up_h = self.arrow("fork_up", self.PX_FORK, self.PY_BELT - 20,
                                self.PX_BRANCH, self.PY_UP_END, w_px=9)
        dn_s, dn_h = self.arrow("fork_dn", self.PX_FORK, self.PY_BELT + 20,
                                self.PX_BRANCH, self.PY_DN_END, w_px=9)
        # 首帧就有分叉的雏形（0.55 起）——「麻烦出在岔路口」说的时候画面里
        # 本来该有岔路口，等到 f3724 才出现会让 S27 大半段时间空着
        for ob in (up_s, up_h, dn_s, dn_h):
            self.enter_base(ob, f_title, 24, 0.80)

        # ---- 预测器：方块 + 紫 emission 1.2（岔口上方）----
        pred = self.plate("predictor", px=self.PX_FORK - 34, py=self.PY_PRED,
                          w_px=66, h_px=66, thickness=0.20,
                          color=(0.10, 0.06, 0.24, 1.0),
                          emission=style.PURPLE, emission_strength=0.9)
        # 预测器在 S27 就在场（问题本身就是「岔路口要猜」），S28 才加呼吸
        self.enter_base(pred, f_title + 8, 18, 0.62)
        self.drift(pred, f_title + 30, end, dz=0.02, period=20)

        q = self.caption("?", name="question", px=self.PX_FORK + 44,
                         py=self.PY_PRED, ink=64, color=style.WHITE,
                         emission=style.PURPLE,
                         emission_strength=style.EMISSION_MAX_ACCENT,
                         depth_y=-0.20)
        self.enter_base(q, f_title + 14, 16, 0.7)
        self.breathe(q, until=end, amount=0.04, period=50)

        # ---- 两条分叉的结论标签 ----
        lab_ok = self.caption("猜对：一拍不浪费", name="lab_ok",
                              px=self.PX_LABEL, py=self.PY_UP_END, ink=34)
        lab_bad = self.caption("猜错：全部作废", name="lab_bad",
                               px=self.PX_LABEL, py=self.PY_DN_END, ink=34,
                               color=style.DIM)
        self.enter_base(lab_ok, f_pred + 16, 16, 0.0)
        self.enter_base(lab_bad, f_pred + 26, 16, 0.0)

        # ---- S30：预测器指向「上」分叉（emission 1.2→2.0）----
        # 峰值取 style.EMISSION_MAX_ACCENT：紫超过 1.15 会截顶成白（见 style.py
        # 文件头的实测标定表）。
        self.emis(pred, [(f_fork + 20, 0.9), (f_pred, 0.9),
                         (f_pred + 20, 1.15), (end, 1.15)])

        # ---- 4 个半成品方块沿上分叉滑入（每个错 6 帧）----
        for i in range(4):
            f0 = f_pred + 10 + i * 6
            t = 0.20 + i * 0.155           # 沿上分叉的进度（压在杆上，不压箭头）
            bx = self.PX_FORK + (self.PX_BRANCH - self.PX_FORK) * t
            by = (self.PY_BELT - 18) + (self.PY_UP_END - (self.PY_BELT - 18)) * t
            blk = self.plate(f"half{i}", px=self.PX_FORK,
                             py=self.PY_BELT - 18, w_px=38, h_px=38,
                             thickness=0.14, color=(0.20, 0.14, 0.38, 1.0),
                             emission=style.PURPLE, emission_strength=0.8)
            # ⚠ 基准 scale 必须在写 (0,0,0) 之前取；key_at 会真的把 ob.scale
            #   置零，之后再读就得到 0（实测踩过，方块永远不出现）
            bbase = tuple(blk.scale)
            self.key_at(blk, f0, scale=(0.0,) * 3)
            self.key_at(blk, f0 + 12, location=p.pix(bx, by), scale=bbase)
            self._set_tail(blk, self.to_scene_frame(f0 + 12))
            self.drift(blk, f0 + 24, end, dz=0.012, period=18)


if __name__ == "__main__":
    OB08().render()
