"""OB03  裸片与晶体管：250 亿 vs 2.9 万（V2 真 3D）

分镜：f836-1713（878 帧，全片最长）。物体 die_m3 / die_8086 / sandpile /
container / room + 三个大数字。

V1 的病灶（V1 全片共用，根因已在主会话量化确认）
    · 机位俯角 3.66° → 侧面投影率 sin(3.66)=6.4%，等于正面正交投影
    · plate() 厚 0.02 世界单位 = 屏上 4.9px，可见侧面只有 0.31px
    · 逐物体按屏幕像素定位 → 斜机位下同一组物体在画面里四散
    · 无地面 → 悬空、没有接地阴影；无景深、单光源 → 面内近乎常数色

V2 的处方
    ① 3/4 机位（俯 24° + 偏 12°）+ 三点光 + 可见台面 + 景深 f/4.2
    ② 裸片 = **展台 + 硅片**两层实体，躺在台面上
    ③ 沙 = **堆起来的小方块**：按层切成 5 个网格，逐层「长出来」，
       每一颗都有顶面/侧面/底面（有体积感，不是屏幕上的点）
    ④ 集装箱 = **无顶开口箱**：底板 + 四面有厚度的壁 + 四根角柱，
       能看见内壁与内部沙堆
    ⑤ 会议室 = 立在 8086 硅片上的三排小立柱（每排一个网格，逐排点亮）
    ⑥ dolly 走 cam_push()：相机沿视线推进时景深焦平面自动跟随

⚠ 台面为什么是「有限板」而不是无限地面
    3/4 俯视机位下无限地面会一直铺到画面底边 → 631–706 行全是地面灰度
    → 违反「字幕带外无墨迹」。所以地面是**一块有限的台面板**，
    近边垂直于视线（整条边落在同一屏幕行），近边以下留黑（黑里放字幕）。
    近边位置用视深 t 定位：相机无 roll 时地面上「视深相同」的点投影到同一行。

偏离 V1 的地方（理由见 scenes/BUILD_NOTES_V2.md）
    · 大数字的「白 + 紫硬投影」双层文字 → 只留一层（两层广告牌会 z-fight）
    · 沙粒从「99 个点阵」→ 真实堆叠的小方块（分镜要求有体积感）
    · 展品标签从「压在硅片上」→ 落到台面上、展品轮廓之外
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

SIL_M3 = (0.16, 0.08, 0.50, 1.0)      # M3 硅（紫底 + 弱紫光，保住色相）
SIL_86 = (0.24, 0.25, 0.29, 1.0)      # 8086 硅（暗灰：让白色会议室立柱显出来）
PLINTH = (0.13, 0.14, 0.17, 1.0)      # 展台 / 基座
STEEL = (0.26, 0.28, 0.34, 1.0)       # 集装箱壁
POST = (0.34, 0.36, 0.42, 1.0)        # 集装箱角柱
SAND = (0.82, 0.78, 0.66, 1.0)        # 沙
ROOM = (0.86, 0.87, 0.90, 1.0)        # 会议室点阵（亮白，压在暗灰硅片上）
TRACE = (0.40, 0.42, 0.47, 1.0)       # 硅片上的走线
STAGE_W = 6.40                        # 台面沿「相机右轴」的宽
STAGE_D = 4.60                        # 台面沿「视线水平轴」的深
STAGE_T = 0.08                        # 台面板厚
STAGE_T_NEAR = -1.50                  # 近边视深（t 越小越靠近相机）
STAGE_T_FAR = 3.10                    # 远边视深
DIE_W = 1.30                          # 裸片边长
DIE_H = 0.16                          # M3 裸片厚度
PL_W = 1.55                           # 展台边长
BOX_W, BOX_D = 1.58, 1.30             # 集装箱外廓
BOX_T = 0.06                          # 壁厚
BOX_H = 0.52                          # 壁高
BOX_POST = 0.74                       # 角柱高
CELL = 0.052                          # 沙粒边长（= 一层高）
SAND_NX, SAND_NY = 34, 26              # 沙堆网格（按集装箱内廓定）




def jit(a, b):
    """确定性伪随机 [-1, 1)（不用 random，保证每次构建完全一致）。"""
    h = ((a * 73856093) ^ (b * 19349663)) & 0x7FFFFFFF
    return (h % 2000) / 1000.0 - 1.0


class OB03(TimedScene):
    span = ["S08", "S09", "S10", "S11", "S12", "S13"]

    def setup(self):
        super().setup()
        # ⚠ 不用 self.stage()：那是**无限地面**，3/4 机位下会铺到画面底边，
        #   631–706 行全是地面灰度 → 违反「字幕带外无墨迹」。
        #   改用有限台面板（见 construct 里的 stage_slab）。
        self.rgb_lights(key=700, fill=110, rim=230)
        # 俯 24° + 偏 12°：侧面投影率 sin24 = 41%，两个面同时可见
        self.camera_34(pitch_deg=24.0, yaw_deg=12.0, dist=6.9,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.2)

    # ---------- 薄封装 ----------
    def key(self, ob, frames_vals):
        """⚠ 走 `_set_scaled`（按 vc_base_scale 乘标量），直接写 scale 会毁比例。"""
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def pop(self, ob, f0, dur=10, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def box(self, name, loc, size, color, metallic=0.0, roughness=0.45,
            emission=None, es=0.0, bevel=0.0, parent=None, yaw=None):
        ob = self.cube(name, loc=loc, size=1.0, color=color,
                       metallic=metallic, roughness=roughness,
                       emission=emission, emission_strength=es)
        ob.scale = size
        if bevel > 0:
            bpy.ops.object.modifier_add(type="BEVEL")
            ob.modifiers[-1].width = min(bevel, min(size) * 0.25)
            ob.modifiers[-1].segments = 2
            bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = tuple(ob.scale)
        if yaw is not None:
            ob.rotation_euler = (0.0, 0.0, math.radians(yaw))
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def mesh_boxes(self, name, items, color, metallic=0.0, roughness=0.6,
                   emission=None, es=0.0):
        """把一堆小方块合成**一个** mesh（省对象数、几何仍是真的立方体）。

        items: [(center(x,y,z), size(x,y,z)), ...]，顶点写的是**局部坐标**。
        """
        verts, faces = [], []
        for (cx, cy, cz), (sx, sy, sz) in items:
            hx, hy, hz = sx / 2.0, sy / 2.0, sz / 2.0
            b = len(verts)
            verts.extend([
                (cx - hx, cy - hy, cz - hz), (cx + hx, cy - hy, cz - hz),
                (cx + hx, cy + hy, cz - hz), (cx - hx, cy + hy, cz - hz),
                (cx - hx, cy - hy, cz + hz), (cx + hx, cy - hy, cz + hz),
                (cx + hx, cy + hy, cz + hz), (cx - hx, cy + hy, cz + hz),
            ])
            faces.extend([
                (b + 0, b + 3, b + 2, b + 1),      # 底 -Z
                (b + 4, b + 5, b + 6, b + 7),      # 顶 +Z
                (b + 0, b + 1, b + 5, b + 4),      # 前 -Y
                (b + 1, b + 2, b + 6, b + 5),      # 右 +X
                (b + 2, b + 3, b + 7, b + 6),      # 后 +Y
                (b + 3, b + 0, b + 4, b + 7),      # 左 -X
            ])
        me = bpy.data.meshes.new(name)
        me.from_pydata(verts, [], faces)
        me.update()
        ob = bpy.data.objects.new(name, me)
        self.scene.collection.objects.link(ob)
        ob.data.materials.append(
            style.principled(name + "_mat", color, roughness, metallic,
                             emission, es))
        ob["vc_base_scale"] = (1.0, 1.0, 1.0)
        return ob

    # ---------- 台面 ----------
    def stage_slab(self):
        """建**有限台面板**：近边垂直于视线 → 整条近边落在同一屏幕行。

        相机无 roll 时，地面上「视深相同」的点投影到同一屏幕行
        （right·up = 0、fwd·up = 0）。所以台面只要在相机对齐的坐标系里
        摆矩形，近边就是一条水平线，可以精确控制它落在第几行。
        """
        cam = self.scene.camera
        # ⚠ 必须先 update：camera_34() 直接写 location/rotation_euler，
        #   matrix_world 要等 depsgraph 更新后才同步 —— 读到的是**旧机位**
        #   的基向量，台面近边会摆成斜线（实测近边行从 585 斜到 832）。
        bpy.context.view_layer.update()
        m = cam.matrix_world.to_3x3()
        right = Vector((m @ Vector((1.0, 0.0, 0.0))))
        right.z = 0.0
        right.normalize()
        fwd = Vector((m @ Vector((0.0, 0.0, -1.0))))
        fwd.z = 0.0
        fwd.normalize()
        # 台面中心：近边 t_near、远边 t_far 的中点
        tc = (STAGE_T_NEAR + STAGE_T_FAR) / 2.0
        cx, cy = fwd.x * tc, fwd.y * tc
        yaw = math.degrees(math.atan2(right.y, right.x))
        slab = self.box("stage", (cx, cy, -STAGE_T / 2),
                        (STAGE_W, STAGE_D, STAGE_T),
                        (0.014, 0.014, 0.016, 1.0), roughness=0.92,
                        bevel=0.01, yaw=yaw)
        slab["vc_is_ground"] = True
        return slab

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f8, f9, f10 = F("S08"), F("S09"), F("S10")
        f11, f12, f13 = F("S11"), F("S12"), F("S13")
        end = tl.end_of("S13")

        self.stage_slab()

        # ================= 舞台一：M3 裸片（左） =================
        m3_rig, _ = self.rig_at("m3_rig", 300, 400)
        plinth = self.box("m3_plinth", (0.0, 0.0, 0.025),
                          (PL_W, PL_W, 0.05), PLINTH, roughness=0.55,
                          bevel=0.012, parent=m3_rig)
        die_m3 = self.box("die_m3", (0.0, 0.0, 0.05 + DIE_H / 2),
                          (DIE_W, DIE_W, DIE_H), SIL_M3, metallic=0.0,
                          roughness=0.50, emission=style.PURPLE, es=0.15,
                          bevel=0.014, parent=m3_rig)
        # 硅片上的走线（4 条横梁）：给顶面加细节，也多出可见侧面
        for i in range(4):
            y = -DIE_W / 2 + DIE_W * (i + 1) / 5.0
            self.box(f"m3_trace_{i}", (0.0, y, 0.05 + DIE_H + 0.007),
                     (DIE_W * 0.84, 0.036, 0.014), TRACE,
                     metallic=0.0, roughness=0.6, parent=m3_rig)

        self.key(plinth, [(f8 - 22, 0.0), (f8, 0.85), (f9, 1.0)])
        self.key(die_m3, [(f8 - 16, 0.0), (f8, 0.85), (f9, 1.0)])
        self.breathe(plinth, until=end, amount=0.012, period=38)
        self.breathe(die_m3, until=end, amount=0.02, period=32)

        # ================= 舞台二：集装箱 + 沙堆（右） =================
        box_rig, _ = self.rig_at("box_rig", 950, 400)
        base = self.box("box_base", (0.0, 0.0, BOX_T / 2),
                        (BOX_W, BOX_D, BOX_T), STEEL, roughness=0.6,
                        bevel=0.010, parent=box_rig)
        walls = [
            self.box("box_wall_f", (0.0, -BOX_D / 2 + BOX_T / 2,
                                    BOX_T + BOX_H / 2),
                     (BOX_W, BOX_T, BOX_H), STEEL, roughness=0.55,
                     bevel=0.008, parent=box_rig),
            self.box("box_wall_b", (0.0, BOX_D / 2 - BOX_T / 2,
                                    BOX_T + BOX_H / 2),
                     (BOX_W, BOX_T, BOX_H), STEEL, roughness=0.55,
                     bevel=0.008, parent=box_rig),
            self.box("box_wall_l", (-BOX_W / 2 + BOX_T / 2, 0.0,
                                    BOX_T + BOX_H / 2),
                     (BOX_T, BOX_D - 2 * BOX_T, BOX_H), STEEL,
                     roughness=0.55, bevel=0.008, parent=box_rig),
            self.box("box_wall_r", (BOX_W / 2 - BOX_T / 2, 0.0,
                                    BOX_T + BOX_H / 2),
                     (BOX_T, BOX_D - 2 * BOX_T, BOX_H), STEEL,
                     roughness=0.55, bevel=0.008, parent=box_rig),
        ]
        posts = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                posts.append(self.box(
                    f"box_post_{sx}_{sy}",
                    (sx * (BOX_W / 2 - BOX_T), sy * (BOX_D / 2 - BOX_T),
                     BOX_T + BOX_POST / 2),
                    (0.09, 0.09, BOX_POST), POST, metallic=0.25,
                    roughness=0.4, bevel=0.010, parent=box_rig))

        # 沙堆：按层切网格，逐层「长出来」（真实堆叠 → 有体积感）
        # ⚠ 三个量必须配平：
        #   ① 网格够密（26×20）且正好填满集装箱内廓 → 粒间只留 1px，
        #      读作「一堆沙」而不是「几块方砖」，但每颗仍有顶面/侧面；
        #   ② 层数够高：8 层 × 0.052 = 0.416，正好到箱壁口（BOX_H 0.52）
        #      —— 之前 5 层只有 0.26，沙堆矮到箱壁一半，读作「箱底一层沙」；
        #   ③ 顶面**接近平**（0.74→1.0 的缓坡）而不是尖顶圆锥，
        #      否则中心高、边缘空，又变成「中间一小堆」。
        NX, NY, MAXH = SAND_NX, SAND_NY, 8
        DX = (BOX_W - 2 * BOX_T) / NX
        DY = (BOX_D - 2 * BOX_T) / NY
        cols = []
        for i in range(NX):
            for j in range(NY):
                u = (i - (NX - 1) / 2.0) / max(1e-6, (NX - 1) / 2.0)
                v = (j - (NY - 1) / 2.0) / max(1e-6, (NY - 1) / 2.0)
                d2 = min(1.0, u * u + v * v)
                h = int(MAXH * (1.0 - 0.20 * d2))
                # 只让**顶层**抖动（下面几层保持平整）→ 顶面读作沙面，
                # 不是一堆随机方块
                if h >= MAXH - 1:
                    h += 1 if jit(i * 5 + 1, j * 3 + 2) > 0.35 else 0
                h = max(2, min(MAXH, h))
                cols.append((i, j, h))
        tiers = []
        for k in range(MAXH):
            items = []
            for (i, j, h) in cols:
                if h < k + 1:
                    continue
                cx = (i - (NX - 1) / 2.0) * DX + jit(i, j + 11) * 0.0018
                cy = (j - (NY - 1) / 2.0) * DY + jit(i + 7, j) * 0.0018
                items.append(((cx, cy, CELL / 2.0),
                              (DX * 0.96, DY * 0.96, CELL)))
            if not items:
                continue
            ob = self.mesh_boxes(f"sand_tier_{k}", items, SAND, roughness=0.75)
            ob.location = (0.0, 0.0, BOX_T + k * CELL)
            ob.parent = box_rig
            ob.matrix_parent_inverse.identity()
            tiers.append((ob, k))

        # 集装箱整体入场（先箱后沙：墙包着长出来的沙堆才读得懂）
        self.key(base, [(f9 + 4, 0.0), (f9 + 22, 1.0)])
        for w in walls:
            self.key(w, [(f9 + 8, 0.0), (f9 + 26, 1.0)])
        for p in posts:
            self.key(p, [(f9 + 12, 0.0), (f9 + 30, 1.0)])
        for ob, k in tiers:
            self.enter(ob, f9 + 40 + k * 9, 14, final=1.0)
            self.breathe(ob, until=end, amount=0.03, period=30 + k * 2)
        self.breathe(base, until=f11 + 10, amount=0.02, period=34)
        for w in walls:
            self.breathe(w, until=f11 + 10, amount=0.025, period=30)
        for p in posts:
            self.breathe(p, until=f11 + 10, amount=0.02, period=26)

        # 集装箱在 8086 到来时让位（缩回台面）
        self.key(box_rig, [(f11, 1.0), (f11 + 14, 0.0)])

        # ================= 舞台三：8086 裸片 + 会议室（右） =================
        r86_rig, _ = self.rig_at("r86_rig", 950, 400)
        plinth86 = self.box("r86_plinth", (0.0, 0.0, 0.025),
                            (PL_W, PL_W, 0.05), PLINTH, roughness=0.55,
                            bevel=0.012, parent=r86_rig)
        die_86 = self.box("die_8086", (0.0, 0.0, 0.05 + 0.14 / 2),
                          (DIE_W, DIE_W, 0.14), SIL_86, metallic=0.0,
                          roughness=0.55, bevel=0.012, parent=r86_rig)
        # 会议室：三排小立柱（每排一个网格 → 逐排点亮）
        # ⚠ 三排立柱要读成「一片小柱子」而不是「一块白板」，三个量都得配：
        #   ① **柱间缝**：30 根摊在 1.23 跨距里 → 中心距 0.042，柱宽必须
        #      ≤0.018（缝 5.6px），否则 30 根连成一条白饼（实测 f1500）；
        #   ② **排间缝**：柱高 0.08 在 24° 俯角下的竖直投影是 0.073 世界
        #      单位，排距必须大于它（0.30 × sin24 = 0.122）才不互相遮挡；
        #   ③ 硅片底色压暗（0.24 灰），白色柱子才跳出来。
        room_rows = []
        for r in range(3):
            items = []
            for c in range(30):
                x = -DIE_W / 2 + 0.035 + (DIE_W - 0.07) * c / 29.0
                y = (r - 1) * 0.30
                items.append(((x, y, 0.040), (0.018, 0.018, 0.080)))
            ob = self.mesh_boxes(f"room_row_{r}", items, ROOM, roughness=0.45)
            ob.location = (0.0, 0.0, 0.05 + 0.14)
            ob.parent = r86_rig
            ob.matrix_parent_inverse.identity()
            ob.visible_shadow = False       # 细柱投影会拉成脏污斜纹
            room_rows.append(ob)

        # 从右侧滑入
        goal = tuple(r86_rig.location)
        r86_rig.location = (goal[0] + 3.0, goal[1], goal[2])
        r86_rig.keyframe_insert("location", frame=self.to_scene_frame(f11 - 40))
        r86_rig.location = goal
        r86_rig.keyframe_insert("location", frame=self.to_scene_frame(f11))
        self._set_tail(r86_rig, self.to_scene_frame(f11))

        self.key(plinth86, [(f11 - 30, 0.0), (f11 - 8, 1.0)])
        self.key(die_86, [(f11 - 26, 0.0), (f11 - 4, 1.0)])
        for r, ob in enumerate(room_rows):
            t0 = f11 + 4 + r * 10
            self.enter(ob, t0, 8, final=1.0)
            self.emis(ob, [(f11 - 4, 0.0), (t0, 0.0), (t0 + 8, 1.2)])
            self.breathe(ob, until=end, amount=0.04, period=28)
        self.breathe(plinth86, until=end, amount=0.012, period=38)
        self.breathe(die_86, until=end, amount=0.02, period=32)

        # ================= 文字 =================
        title = self.caption("真正干活的是硅", name="title", px=640, py=150,
                             ink=style.INK_LABEL, emission=style.WHITE,
                             emission_strength=1.0)
        self.key(title, [(f8 - 10, 0.72), (f8, 1.0)])
        self.breathe(title, until=f10 + 20, amount=0.02, period=36)
        self.key(title, [(f10 + 20, 1.0), (f10 + 32, 0.0)])

        num_m3 = self.caption("250 亿", name="num_m3", px=640, py=150,
                              ink=style.INK_TITLE, emission=style.WHITE,
                              emission_strength=1.2)
        self.key(num_m3, [(f10 + 2, 0.0), (f10 + 22, 1.0)])
        self.breathe(num_m3, until=f11, amount=0.02, period=34)
        self.key(num_m3, [(f11, 1.0), (f11 + 12, 0.0)])

        # 标签落在台面上、展品轮廓**之外**（V1 压在硅片上 → 读不清）
        sub_m3 = self.caption("Apple M3 · 3 nm", name="sub_m3", px=300, py=576,
                              ink=style.INK_SMALL, color=style.PURPLE,
                              emission=style.PURPLE, emission_strength=0.30)
        self.key(sub_m3, [(f10 + 6, 0.0), (f10 + 24, 1.0)])
        self.breathe(sub_m3, until=f13, amount=0.02, period=36)
        self.key(sub_m3, [(f13, 1.0), (f13 + 10, 0.0)])

        num_86 = self.caption("2.9 万", name="num_86", px=640, py=150,
                              ink=style.INK_TITLE, emission=style.WHITE,
                              emission_strength=1.2)
        self.key(num_86, [(f12, 0.0), (f12 + 20, 1.0)])
        self.breathe(num_86, until=f13, amount=0.02, period=34)
        self.key(num_86, [(f13, 1.0), (f13 + 10, 0.0)])

        sub_86 = self.caption("Intel 8086 · 1978", name="sub_86", px=950, py=576,
                              ink=style.INK_SMALL, color=style.DIM,
                              emission=style.DIM, emission_strength=0.45)
        self.key(sub_86, [(f11 + 6, 0.0), (f11 + 24, 1.0)])
        self.breathe(sub_86, until=f13, amount=0.02, period=36)
        self.key(sub_86, [(f13, 1.0), (f13 + 10, 0.0)])

        # ⚠ 标签必须落在展品轮廓**之外**：8086 裸片占 x[807,1185]、行[308,472]，
        #   锚在 (950, 300) 时墨迹 277–323 直接压在裸片顶边上；挪到 px=1150
        #   又会**被右边界裁掉**（7 字 × 47px = 329px，中心必须 ≤ 1115）。
        #   正解：放到**两片裸片之间的空档**（x 415..807）正中 610。
        room_label = self.caption("一个大型会议室", name="room_label", px=610,
                                  py=300, ink=style.INK_SMALL, color=style.DIM,
                                  emission=style.DIM, emission_strength=0.45)
        self.key(room_label, [(f12 + 4, 0.0), (f12 + 22, 1.0)])
        self.breathe(room_label, until=f13, amount=0.02, period=36)
        self.key(room_label, [(f13, 1.0), (f13 + 10, 0.0)])

        # ================= 第三段：两片并排缩小 + × 86 万 =================
        p = self.proj()
        for rig, px in ((m3_rig, 452), (r86_rig, 838)):
            gx, gy, gz = p.ground_point(px, 400, 0.0)
            rig.keyframe_insert("location", frame=self.to_scene_frame(f13))
            rig.location = (gx, gy, gz)
            rig.keyframe_insert("location", frame=self.to_scene_frame(f13 + 24))
            self.key(rig, [(f13, 1.0), (f13 + 24, 0.72)])

        ratio = self.caption("× 86 万", name="ratio", px=640, py=150,
                             ink=style.INK_TITLE, color=style.PURPLE,
                             emission=style.PURPLE, emission_strength=0.35)
        self.pop(ratio, f13 + 8, 12)
        self.breathe(ratio, until=end, amount=0.015, period=30)

        # ================= dolly：f1288 推近，f1582 回位 =================
        # ⚠ cam_push 从**当前**相机位置算起，两次连用会复合（第二段基于第一段
        #   的结果再算一次）。所以第二次调用前把相机位置与焦距复位到基准。
        cam = self.scene.camera
        base_loc = tuple(cam.location)
        base_focus = cam.data.dof.focus_distance
        self.cam_push(f11, f13, 1.0, 1.10)
        cam.location = base_loc
        cam.data.dof.focus_distance = base_focus
        self.cam_push(f13, f13 + 30, 1.10, 1.0)


if __name__ == "__main__":
    OB03().render()
