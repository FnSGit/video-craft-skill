"""OB07 一条流水线：五个工位（分镜表 OB07，f3261-3665，405 帧）。

**第 3 章「一条流水线」开场镜头**，也是全片最复杂的场景：
传送带 + 5 个工位框 + 5 个 L 形机械臂 + 3 个带编号的指令方块并发推进。

## 版面（基线机位 z=7.2；**必须同时在 dolly 落点 6.6 也不越界**）
| 元素 | py@7.2 | py@6.6 | 说明 |
|---|---|---|---|
| 标题「切成五个固定步骤」 | 152 | 140 | 74px |
| 机械臂（L 形，臂杆+手） | 215 | 212 | 每站一个 |
| 工位框（4 根细条围成） | 340 | 345 | 5 个，px 320..960 |
| 传送带（斜置以显纵深） | 380 | 392 | 宽 940px |
| 工位名（取指…写回） | 462 | 481 | 47px |
| 指令方块（带编号） | 372 | 381 | 在带面上 |

**dolly 实测**（`common/projection.Projection(cam_loc=(0,-6.6,0.9))`）：
同一世界点从 7.2 推到 6.6 后，上方内容上移 12px、下方内容下移 34px
（row 110→98、row 600→632）。所以 py=630 的内容会掉进字幕带，
本场景内容一律压在 row 105..600 之间。

## 节拍（全部从 timeline 取全片绝对帧号）
  S24 f3261 标题淡入
  S25 f3386 5 个工位框 + 工位名逐个入场（每个错峰 8 帧，共 40 帧）
  S26 f3523 指令 1 从带左端进入，逐工位推进（每站 12 帧）
        +30 指令 2 进入；+12 叠上指令 3（三条并发，体现「装配线」）
        f3523 起 dolly z 7.2→6.6（36 帧），f3665 前结束

## 自建算例
无数字需要验算（本场景不出现任何 MHz/W/MB）。「每站 12 帧 × 5 站 = 60 帧」
是节拍设计值，与解说 S26「第一条还在执行，第三条已经取完」对应：
三条指令同时在带上的不同工位 = 流水线并行的视觉证据。

## 偏离分镜表
1. 分镜表写「5 个工位框（size 0.42 线框）」。EEVEE 下没有现成的「线框」图元，
   这里用 **4 根细条围成方框**（上/下/左/右各一根 plate），比实心方块更能读出
   「工位是一个空槽」；实心块会把带面上的指令方块完全挡住。
2. 分镜表写「3 个指令方块」+「方块 1/2/3 错峰进入」。三条指令在带上的**竖直
   位置必须错开**，否则同一时刻后进的会完全盖住先进的——按「同站在带面上、
   不同站时高度不变、只改 x」处理，靠 x 分离（每条占据不同工位）：
   实测三条同时在带上时分别落在第 1/2/3 号工位，互不重叠。
3. 传送带的斜置：绕 x 轴 0.10 rad（≈5.7°）。分镜表只要求「小角度、看得见纵深」，
   这个角度下带面顶面可见、且不影响工位框的对齐。
"""
import os
import sys

# ⚠ 必须放在任何 `from common...` 之前（Blender 5.x 清空 sys.path）
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402
from common import projection  # noqa: E402

BELT_TILT = 0.10        # 传送带绕 x 轴小角度（显纵深）


class OB07(TimedScene):
    span = ["S24", "S25", "S26"]

    PY_TITLE = 152
    PY_ARM = 272
    PY_STATION = 312
    PY_BELT = 380
    PY_LABEL = 462
    # 5 个工位的横向位置（px）
    STATION_PX = (320, 480, 640, 800, 960)
    STATION_NAMES = ("取指", "译码", "执行", "访存", "写回")
    STATION_W, STATION_H = 106, 106
    BAR = 6                        # 工位框细条宽

    # ---------- 辅助 ----------
    def dolly(self, f_start, f_end, y_from, y_to, z=0.9):
        """相机沿 -Y 方向推/拉（分镜表的 z 7.2→6.6 就是相机与原点距离）。

        `style.CAM_LOC=(0,-7.2,0.9)` —— 这里 7.2 是相机到原点的距离
        （y=-7.2），所以「z 7.2→6.6」= cam.location.y 从 -7.2 到 -6.6。
        """
        cam = self.scene.camera
        s0, s1 = self.to_scene_frame(f_start), self.to_scene_frame(f_end)
        cam.location = (0.0, -y_from, z)
        cam.keyframe_insert(data_path="location", frame=s0)
        cam.location = (0.0, -y_to, z)
        cam.keyframe_insert(data_path="location", frame=s1)
        # 线性插值：dolly 是匀速推进（分镜表「随传送带推进缓推」）
        act = cam.animation_data.action
        for lay in act.layers:
            for st in lay.strips:
                for cb in st.channelbags:
                    for fc in cb.fcurves:
                        if fc.data_path != "location":
                            continue
                        for kp in fc.keyframe_points:
                            kp.interpolation = "LINEAR"
        return cam


    def enter_np(self, ob, f0, dur, s0=0.0):
        """缩放入场 s0→1 并推进 per-object 游标。

        ⚠ `key_at()` 不推进游标（游标停在场景第 1 帧），随后 `breathe()`
        会从第 1 帧回写 scale 关键帧，把入场帧覆盖掉——症状是「后段元素在
        首帧就满尺寸出现」。所以入场后必须 `_set_tail()`。
        """
        self.key_at(ob, f0, scale=(s0,) * 3)
        self.key_at(ob, f0 + dur, scale=(1.0,) * 3)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def enter_plate(self, ob, f0, dur, s0=0.0):
        """薄板的缩放入场：按**原 scale 的比例**缩放，保留非等比。

        ⚠ `plate()` 的 scale 是 (w_px/ppu, thickness, h_px/ppu) 非等比。
        `enter()` / `enter_np()` 写的是 (0,0,0)→(1,1,1)，会把薄板还原成
        1×1×1 立方体——20 根工位框细条一起变成大立方体，整帧糊成灰块
        （实测踩过）。这里按比例缩放。
        """
        base = tuple(ob.scale)
        self.key_at(ob, f0, scale=tuple(v * s0 for v in base))
        self.key_at(ob, f0 + dur, scale=base)
        self._set_tail(ob, self.to_scene_frame(f0 + dur))
        return ob

    def frame_box(self, name, px, py, w, h, bar=None, color=style.WHITE):
        """4 根细条围成的空心方框（EEVEE 没有线框图元）。"""
        bar = bar or self.BAR
        parts = []
        for tag, cx, cy, bw, bh in (
                ("t", px, py - h / 2, w, bar),
                ("b", px, py + h / 2, w, bar),
                ("l", px - w / 2, py, bar, h),
                ("r", px + w / 2, py, bar, h)):
            parts.append(self.plate(f"{name}_{tag}", px=cx, py=cy,
                                    w_px=bw, h_px=bh, thickness=0.10,
                                    color=color))
        return parts

    def arm_L(self, name, px, py, color=style.WHITE):
        """L 形机械臂：竖臂 + 横手（有方向性，指向带面）。"""
        vert = self.plate(f"{name}_v", px=px, py=py - 26, w_px=11, h_px=74,
                          thickness=0.12, color=color)
        hand = self.plate(f"{name}_h", px=px + 16, py=py + 12, w_px=44,
                          h_px=11, thickness=0.12, color=color)
        return vert, hand

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_st = F("S24"), F("S25")
        f_instr, end = F("S26"), tl.end_of("S26")
        p = self.proj()

        # ---- 标题 ----
        title = self.caption("切成五个固定步骤", name="title",
                             py=self.PY_TITLE, ink=74)
        self.enter_np(title, f_title, 18, 0.80)
        self.breathe(title, until=end, amount=0.015, period=70)

        # ---- 传送带 ----
        # ⚠ 用 plate() 按**屏幕像素**给宽高（940×44），不要用 cube+世界 scale：
        #   cube(size=1) 的 scale 是「世界单位」，3.42 世界宽 ≈ 840px，但它是
        #   沿 x/y 的实体块，y 方向的厚度在 5.7° 倾角下会把顶面铺成一大片灰
        #   （实测整帧被灰块糊满）。plate() 给的是正对相机的薄板，
        #   thickness 只是厚度，不参与画面覆盖。
        belt = self.plate("belt", px=640, py=self.PY_BELT, w_px=940,
                          h_px=34, thickness=0.26, color=style.WHITE)
        belt.rotation_euler = (BELT_TILT, 0, 0)
        bx, by, bz = tuple(belt.location)
        bs = tuple(belt.scale)
        # 首帧即有 90% 宽的带面（从 0 起会让第一帧整帧空白，QC「画面太空」
        # 必不过；观感上也是硬切）
        self.key_at(belt, f_title, scale=tuple(v * 0.90 for v in bs))
        self._set_tail(belt, self.to_scene_frame(f_title))
        self.key_at(belt, f_title + 20, scale=bs)
        self._set_tail(belt, self.to_scene_frame(f_title + 20))
        # 落位后持续极轻微上下（±3px），保证全程有可察觉动作
        for k, dz in enumerate((0.012, -0.012, 0.012)):
            self.key_at(belt, f_title + 20 + 70 * (k + 1),
                        location=(bx, by, bz + dz))
        self._set_tail(belt, self.to_scene_frame(end))

        # ---- 5 个工位框：S24 期间就逐个长出（解说「被切成五个固定步骤」）----
        # 分镜表把框放在 S25（f3386），但那样 S24 的 115 帧里画面只有标题+带，
        # 4 秒空场（实测首帧墨迹 1.11%）。改为：框在 S24 随标题一起逐个长出来
        # （这是「切成五步」的画面内容），S25 再补上工位名与机械臂（「取指、译码…」）。
        for i, px in enumerate(self.STATION_PX):
            f0 = f_title + 20 + i * 6
            for part in self.frame_box(f"st{i}", px, self.PY_STATION,
                                       self.STATION_W, self.STATION_H):
                self.enter_plate(part, f0, 12, 0.55)

        # ---- 工位名 + L 形机械臂（S25 逐个入场，每个错峰 8 帧）----
        for i, (px, nm) in enumerate(zip(self.STATION_PX, self.STATION_NAMES)):
            f0 = f_st + i * 8
            lab = self.caption(nm, name=f"stlab{i}", px=px, py=self.PY_LABEL,
                               ink=style.INK_SMALL)
            self.enter_np(lab, f0, 12, 0.0)
            self.breathe(lab, until=end, amount=0.03, period=60 + 6 * i)
            vert, hand = self.arm_L(f"arm{i}", px, self.PY_ARM)
            self.enter_plate(vert, f0 + 2, 10, 0.0)
            self.enter_plate(hand, f0 + 6, 10, 0.0)

        # ---- 三条指令方块：从带左端进入，逐工位推进 ----
        # 每条指令从带左端外进入，按每站 12 帧推进到最后一站。
        # 三条错峰 12 帧进入：任一时刻它们各占一个不同工位 = 流水线并行的视觉证据
        # （解说 S26「第一条还在执行，第三条已经取完」）。
        PY_ON_BELT = self.PY_BELT - 54     # 坐在带面上（方块高 64，带顶 358）
        for k in range(3):
            f0 = f_instr + 12 * k
            # 深底 + 紫自发光：白底会把紫冲淡成白（实测紫色像素只有 450，
            # 肉眼读不出「这是高亮的一条指令」）。深紫底 + emission 0.9 → 紫明确。
            blk = self.plate(f"instr{k}", px=self.STATION_PX[0],
                             py=PY_ON_BELT, w_px=64, h_px=64,
                             thickness=0.16, color=(0.16, 0.11, 0.32, 1.0),
                             emission=style.PURPLE, emission_strength=0.9)
            # 编号必须**在方块前面**（depth_y 更负 = 更靠相机），否则被方块盖住。
            # ⚠ 用深色字、不用白色：紫 emission 0.9 的发光面会把白字冲成同亮度，
            #   编号完全看不出来（实测白字几乎不可辨，深色字清晰）。
            num = self.caption(str(k + 1), name=f"instr{k}_n",
                               px=self.STATION_PX[0], py=PY_ON_BELT,
                               ink=38, color=style.BLACK, depth_y=-0.11)
            bs = tuple(blk.scale)
            ns = tuple(num.scale)      # ⚠ 必须在写 scale=(0,0,0) 之前取
            # 编号 = 方块位置 + 固定世界偏移（朝相机方向退 0.11）。
            # ⚠ 偏移必须**在固定世界 x 上算**，不能按 px 逐点算 `pix(px, py, d)`：
            #   那样每个站算出来的 x 偏移不同（320 站 +0.020、960 站 -0.020），
            #   编号会随方块移动而横向漂移（实测 f3560 中段 3 号编号偏左 64px，
            #   黑字落在黑底上完全看不见）。固定偏移量横向漂移实测 0.0px。
            num_delta = tuple(p.pix(0, PY_ON_BELT, -0.11)[i]
                              - p.pix(0, PY_ON_BELT)[i] for i in range(3))

            def at(px_px):
                """方块在带面上的位置（depth_y=0）。"""
                return p.pix(px_px, PY_ON_BELT)

            def nat(px_px):
                """编号位置 = 方块位置 + 固定偏移（同一时刻、同一帧）。"""
                base = at(px_px)
                return tuple(base[i] + num_delta[i] for i in range(3))

            # 入场：从画面左外侧滑到第 1 站（同时缩放入场）
            off = p.pix(self.STATION_PX[0] - 230, PY_ON_BELT)
            off_n = tuple(off[i] + num_delta[i] for i in range(3))
            self.key_at(blk, f0, location=off, scale=(0.0,) * 3)
            self.key_at(blk, f0 + 10, location=at(self.STATION_PX[0]),
                        scale=bs)
            self.key_at(num, f0, location=off_n, scale=(0.0,) * 3)
            self.key_at(num, f0 + 10, location=nat(self.STATION_PX[0]),
                        scale=ns)
            # 逐工位推进：每站 12 帧。
            # ⚠ 三条指令必须**各自停在不同工位**，否则三条错峰后会在同一站
            #   收尾（实测 f3665 三个方块全叠在第 5 站）。第 k 条只推进
            #   (4 - k) 站，终态分别停在第 5 / 4 / 3 站 —— 这正是解说
            #   S26「第一条还在执行，第三条已经取完」的静态快照。
            cur = f0 + 10
            for step in range(1, 5 - k):
                self.key_at(blk, cur + 12, location=at(self.STATION_PX[step]))
                self.key_at(num, cur + 12, location=nat(self.STATION_PX[step]))
                cur += 12
            self._set_tail(blk, self.to_scene_frame(cur))
            self._set_tail(num, self.to_scene_frame(cur))
            self.emis(blk, [(f0, 0.6), (cur - 12, 0.6), (cur, 1.1)])

        # ---- dolly 缓推（分镜表：f3523 起 z 7.2→6.6，36 帧，f3665 前结束）----
        # ⚠ dolly 会让画面内容整体外扩：实测取景 7.2→6.6 时，row 110 上移
        #   12px、row 600 下移 34px。排版已按「6.6 落点也不越界」预留。
        self.dolly(f_instr, f_instr + 36, 7.2, 6.6)


    # ---------- 字幕：建在**相机局部空间**（dolly 期间自动钉在屏幕行）----------
    def _setup_subtitle(self):
        """本镜字幕不走公共层的世界坐标实现，建在相机局部空间里。

        ⚠ 公共层 `_setup_subtitle()` 按**构造时的相机位置**算一次世界坐标。
        本镜有 dolly 7.2→6.6，而 `dolly()` 在 construct 里已把相机设到落点
        6.6 —— 于是字幕坐标按 6.6 算、渲染首帧相机却在 7.2，字幕落到
        row 630-644（跌出字幕带 637-690，实测）。反过来把相机位置当 7.2 算，
        dolly 到位后又落到 row 700。**字幕必须跟着相机走**。

        做法：把字幕 parent 到相机（`matrix_parent_inverse` 置单位阵），
        坐标全在相机局部空间给：相机看向局部 -Z，所以
        `z = -1` 是「眼前 1 个单位」、`y = (360 - row)/f_px` 是屏幕行偏移。
        抬头文字在局部空间**不需要** rotation（默认平躺的 XY 平面正对相机
        视线），墨迹完整。实测 dolly 全程墨迹稳定在 638-684。

        几何常数：相机局部 d=1 处 1 世界单位 = f_px 像素（1777.8）。
        """
        import math
        from common import projection
        self._sub_objs = {}
        tl = self.timeline()
        f_px = self.proj().f_px
        depth = 1.0                      # 字幕所在「眼前 1 单位」平面
        row = projection.SUBTITLE_BASELINE_PX + 4      # em 中心 → 墨迹中心 ≈ +4 行
        size = style.INK_SUBTITLE / (projection.INK_RATIO_CJK * f_px / depth)
        cam = self.scene.camera

        a, b = self.frame_span or (1, tl.total_frames)
        blocks = [sb for sb in tl.all("sub")
                  if max(sb.end, sb.frame) >= a and sb.frame <= b]
        if not blocks:
            return

        made = {}
        for sb in blocks:
            key = (sb.text, sb.frame)
            if key in made:
                continue
            pair = []
            # ⚠ 白层必须自发光：字幕挂在相机上（世界 y≈-7），面光在
            #   (3,-2,5) 照不亮它 —— 实测不发光时整条字幕全黑不可见。
            for k, (col, dz, emis) in enumerate(
                    ((style.WHITE, 0.0, 1.0), (style.BLACK, 0.004, 0.0))):
                ob = self.text(sb.text, name=f"sub_{len(made)}{'_sh' if k else ''}",
                               loc=(0.0, (360.0 - row) / f_px, -(depth + dz)),
                               size=size, color=col, emission=style.WHITE,
                               emission_strength=emis)
                ob.data.align_x = "CENTER"
                ob.data.align_y = "CENTER"
                ob.rotation_euler = (0.0, 0.0, 0.0)   # 局部空间里已正对相机
                ob.parent = cam
                ob.matrix_parent_inverse.identity()
                ob.hide_render = True
                ob.keyframe_insert(data_path="hide_render", frame=1)
                pair.append(ob)
            made[key] = (pair[0], pair[1])

        for sb in blocks:
            white, shadow = made[(sb.text, sb.frame)]
            f0 = self.to_scene_frame(max(sb.frame, a))
            f1 = self.to_scene_frame(min(max(sb.end, sb.frame), b))
            for o in (white, shadow):
                o.hide_render = False
                o.keyframe_insert(data_path="hide_render", frame=f0)
                o.hide_render = True
                o.keyframe_insert(data_path="hide_render", frame=f1 + 1)
        self._sub_objs = made

if __name__ == "__main__":
    OB07().render()
