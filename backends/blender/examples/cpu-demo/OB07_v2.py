"""OB07  一条流水线：五个工位（V2 真 3D）

分镜：f3261-3665（405 帧）。物体：传送带 / 5 个工位门架 / 5 个 L 形机械臂 /
3 个带编号的指令方块。

V1 的病灶（实测，不是感觉）：
  · 传送带是 `plate()` 做的正对屏幕薄板（厚 0.02 = 4.9px），转 5.7° 也看不出纵深
  · 工位框是 4 根贴屏幕的细条 → 斜机位下各算各的深度、彼此脱开
  · 指令方块按**屏幕像素**推进 → 斜机位下四散、不是「在带上走」
  · 无地面 → 悬空、无接地阴影；无景深、单光源 → 面内几乎常数色

V2 的处方：
  ① 传送带是**一条有厚度、抬高到腰高的实体带子**，并**斜置**（沿 +x/+y 走
     13.7°），所以能看见它的顶面、侧面与纵深。
  ② 5 个工位是**门架**：两根立柱**落在地面上** + 一根顶梁横跨带子。
     门架本身就是带子的支撑（不再另加支腿，否则柱子和腿互相穿插）。
  ③ 机械臂是**真 L 形实体**（立臂 + 横手两根方柱拼成），从带面升起、有方向性。
  ④ 指令方块按**世界坐标**沿带轴推进（不是屏幕像素），三条各占一个工位。

**编号为什么不是 caption()**：`caption()` 是挂相机的广告牌，位置由屏幕像素给定、
**不会跟着方块跑**；而指令方块要沿带推进，编号必须跟着走。
所以编号做成**七段数码管实体**（几根细方柱拼出数字），立在方块顶上、
随方块一起移动 —— 是真的立体件，不是贴脸的字。
`cam_push()` 只沿视线平移相机、不改朝向，所以数码管按初始机位朝向即可始终正对观众。

机位（common/projection.py 离线复算 + Blender 内探针复核）：
  camera_34(pitch=22, yaw=13, dist=7.0, target=(0,0,0.30), focal=38, f/4.0)
  → 相机 (-1.46,-6.32,2.92)，f_px=1351
  带面高 0.62；近端屏幕 (330,400) → 远端屏幕 (1150,250)，
  世界 A=(-1.560,-0.917,0.62) → B=(3.029,0.205,0.62)，方向 13.7°，长 4.724。
"""
import math
import os
import sys

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)

import bpy  # noqa: E402

from common.timed_scene import TimedScene  # noqa: E402
from common import style  # noqa: E402
from common import projection  # noqa: E402

LATIN_K = projection.INK_RATIO_CJK / projection.INK_RATIO_LATIN

BELT_TOP = (0.26, 0.27, 0.31, 1.0)        # 带面（机加工深灰）
BELT_SIDE = (0.17, 0.18, 0.22, 1.0)       # 侧板
FRAME = (0.44, 0.46, 0.51, 1.0)           # 工位门架
ARM = (0.72, 0.74, 0.80, 1.0)             # 机械臂
BLK_PURPLE = (0.20, 0.12, 0.55, 1.0)      # 三点光下的紫基色

# ---- 传送带几何（世界单位）----
# 近端屏幕 (300,380) → 远端屏幕 (1050,250)，带面高 0.56。
# 斜置 13.5° —— 看得见带面顶面与近侧侧板，就有纵深。
#（cam_push 1.10× 后门架/标签仍在画面内，见 BUILD_NOTES_V2）
BELT_A = (-1.690, -0.517)                  # 近端（带轴坐标 t=0）
BELT_B = (2.576, 0.506)                    # 远端（带轴坐标 t=L）
BELT_Z = 0.56                             # 带面高
DIGIT = (0.95, 0.95, 0.98, 1.0)           # 数码管（亮白）
BELT_LEN = math.dist(BELT_A, BELT_B)
BELT_U = ((BELT_B[0] - BELT_A[0]) / BELT_LEN,
          (BELT_B[1] - BELT_A[1]) / BELT_LEN)
BELT_N = (-BELT_U[1], BELT_U[0])           # 法线（右手）
BELT_ANGLE = math.degrees(math.atan2(BELT_U[1], BELT_U[0]))

HALF_W = 0.38                             # 带半宽
DECK_T = 0.12                             # 带面板厚
RAIL_T = 0.06                             # 侧栏厚
RAIL_H = 0.11                             # 侧栏高

ST_T = (0.395, 1.229, 2.062, 2.896, 3.730)   # 5 个工位在带轴上的位置
ST_NAMES = ("取指", "译码", "执行", "访存", "写回")
FRAME_OFF = 0.70                          # 门架立柱离带中轴的横向距离
FRAME_HW = 0.055
# ⚠ 门架从 1.30/1.42 降到 1.10/1.20：原值让 st4 顶梁落在 row 82，越上界 90 八行
FRAME_TOP = 1.10                          # 立柱顶
BEAM_TOP = 1.20                           # 顶梁

ARM_OFF = -0.44                           # 机械臂立臂（带面近侧）
ARM_TOP = 1.16
ARM_HW = 0.055

BLK = 0.20                                # 指令方块边长
DIGIT_H = 0.22                            # 数码管高
DIGIT_W = 0.12
DIGIT_T = 0.030
DIGIT_Z0 = 0.78                           # 数码管底部（带面上方）


# 七段数码管的段表（a 顶 / b 右上 / c 右下 / d 底 / e 左下 / f 左上 / g 中）
SEGMENTS = {"1": "bc", "2": "abged", "3": "abgcd"}
# 每段：中心 x 比例、中心 z 比例、宽（1=满宽）、高（1=满高）
SEG_GEOM = {
    "a": (0.0, 0.5, 1.0, 0.0),
    "g": (0.0, 0.0, 1.0, 0.0),
    "d": (0.0, -0.5, 1.0, 0.0),
    "f": (-0.5, 0.25, 0.0, 1.0),
    "b": (0.5, 0.25, 0.0, 1.0),
    "e": (-0.5, -0.25, 0.0, 1.0),
    "c": (0.5, -0.25, 0.0, 1.0),
}


def belt_at(t, off=0.0, z=BELT_Z):
    """带轴坐标 → 世界坐标。t 沿带，off 横跨带，z 是高度。"""
    return (BELT_A[0] + BELT_U[0] * t + BELT_N[0] * off,
            BELT_A[1] + BELT_U[1] * t + BELT_N[1] * off, z)


class OB07(TimedScene):
    span = ["S24", "S25", "S26"]

    PY_TITLE = 118
    PY_ST_LABEL = 566

    def setup(self):
        super().setup()
        self.stage(size=34.0, color=(0.024, 0.024, 0.028, 1.0), roughness=0.92)
        self.rgb_lights(key=680, fill=100, rim=220)
        self.camera_34(pitch_deg=22.0, yaw_deg=13.0, dist=7.0,
                       target=(0.0, 0.0, 0.30), focal=38.0, dof_fstop=4.0)
        # 数码管要正对观众：绕 z 转到「法线指向相机」。
        # cam_push() 只沿视线平移相机、不改朝向，所以这个朝向全程有效。
        fwd = self.proj()._fwd
        self.face_ang = math.atan2(fwd[0], -fwd[1])

    # ---------- 薄封装 ----------
    def key(self, ob, frames_vals):
        for f, v in frames_vals:
            self._set_scaled(ob, v, self.to_scene_frame(f), smooth=False)
        self._set_tail(ob, self.to_scene_frame(frames_vals[-1][0]))
        return ob

    def grow(self, ob, f0, dur=16, s=1.0):
        return self.enter(ob, f0, dur, final=s)

    def box(self, name, loc, size, color, metallic=0.0, roughness=0.45,
            emission=None, es=0.0, bevel=0.0, parent=None):
        ob = self.cube(name, loc=loc, size=1.0, color=color,
                       metallic=metallic, roughness=roughness,
                       emission=emission, emission_strength=es)
        ob.scale = size
        if bevel > 0:
            bpy.ops.object.modifier_add(type="BEVEL")
            ob.modifiers[-1].width = bevel
            ob.modifiers[-1].segments = 3
            bpy.ops.object.shade_smooth()
        ob["vc_base_scale"] = tuple(ob.scale)
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def belt_box(self, name, t, off, z, along, across, thick, color,
                 metallic=0.0, roughness=0.45, emission=None, es=0.0,
                 bevel=0.0, parent=None):
        """带上的一个盒子：沿带方向 `along`、横跨带 `across`、高 `thick`。

        盒子要在带轴坐标系里摆，所以**绕 z 轴转 BELT_ANGLE**。
        """
        loc = belt_at(t, off, z)
        ob = self.box(name, loc, (along, across, thick), color,
                      metallic=metallic, roughness=roughness,
                      emission=emission, es=es, bevel=bevel)
        ob.rotation_euler = (0.0, 0.0, math.radians(BELT_ANGLE))
        if parent is not None:
            ob.parent = parent
            ob.matrix_parent_inverse.identity()
        return ob

    def digit(self, name, ch):
        """七段数码管：几根细方柱拼出数字，正对相机。

        返回 (Empty, [段物体])。段物体**不挂到 Empty**（Empty 只用来定位），
        否则 key_at(Empty) 挪不动它们。
        """
        rig = bpy.data.objects.new(name, None)
        rig.empty_display_type = "PLAIN_AXES"
        rig.empty_display_size = 0.12
        self.scene.collection.objects.link(rig)
        rig.rotation_euler = (0.0, 0.0, self.face_ang)
        segs = []
        for s in SEGMENTS[ch]:
            fx, fz, hw, hh = SEG_GEOM[s]
            if hh:                       # 横段
                sx, sz = DIGIT_W, DIGIT_T
            else:                        # 竖段
                sx, sz = DIGIT_T, DIGIT_H / 2
            ob = self.box(f"{name}_{s}", (fx * DIGIT_W, 0.0, fz * DIGIT_H),
                          (sx, DIGIT_T, sz), DIGIT,
                          metallic=0.1, roughness=0.35,
                          emission=style.WHITE, es=0.9)
            segs.append(ob)
        return rig, segs

    # ---------- 场景 ----------
    def construct(self):
        tl = self.timeline()
        F = tl.frame_of
        f_title, f_st = F("S24"), F("S25")
        f_instr, end = F("S26"), tl.end_of("S26")

        rig = self.rig("ob07_rig", px=640, py=430, yaw_deg=0.0)
        rig.location = (0.0, 0.0, 0.0)

        # ================= 传送带 =================
        deck = self.belt_box("belt_deck", BELT_LEN / 2, 0.0, BELT_Z - DECK_T / 2,
                              BELT_LEN, HALF_W * 2, DECK_T, BELT_TOP,
                              metallic=0.5, roughness=0.34, bevel=0.010)
        rail_n = self.belt_box("belt_rail_near", BELT_LEN / 2, -HALF_W - RAIL_T / 2,
                                BELT_Z + RAIL_H / 2 - DECK_T,
                                BELT_LEN, RAIL_T, RAIL_H + DECK_T, BELT_SIDE,
                                metallic=0.6, roughness=0.36, bevel=0.006)
        rail_f = self.belt_box("belt_rail_far", BELT_LEN / 2, HALF_W + RAIL_T / 2,
                               BELT_Z + RAIL_H / 2 - DECK_T,
                               BELT_LEN, RAIL_T, RAIL_H + DECK_T, BELT_SIDE,
                               metallic=0.6, roughness=0.36, bevel=0.006)

        # ================= 5 个工位门架 =================
        frames = []
        for i, t in enumerate(ST_T):
            parts = []
            for side, so in (("n", -FRAME_OFF), ("f", FRAME_OFF)):
                parts.append(self.belt_box(
                    f"st{i}_post_{side}", t, so, FRAME_TOP / 2,
                    FRAME_HW * 2, FRAME_HW * 2, FRAME_TOP, FRAME,
                    metallic=0.5, roughness=0.34, bevel=0.006))
            parts.append(self.belt_box(
                f"st{i}_beam", t, 0.0, (FRAME_TOP + BEAM_TOP) / 2,
                FRAME_HW * 2, FRAME_OFF * 2 + FRAME_HW * 2, BEAM_TOP - FRAME_TOP,
                FRAME, metallic=0.5, roughness=0.34, bevel=0.006))
            frames.append(parts)

        # ================= 5 个 L 形机械臂 =================
        arms = []
        for i, t in enumerate(ST_T):
            vert = self.belt_box(f"arm{i}_vert", t, ARM_OFF,
                                  (BELT_Z + ARM_TOP) / 2,
                                  ARM_HW * 2, ARM_HW * 2, ARM_TOP - BELT_Z, ARM,
                                  metallic=0.45, roughness=0.30, bevel=0.008)
            hand = self.belt_box(f"arm{i}_hand", t, -0.38, ARM_TOP + 0.03,
                                 ARM_HW * 2, 0.44, ARM_HW * 2, ARM,
                                 metallic=0.45, roughness=0.30, bevel=0.008)
            arms.append((vert, hand))

        self.attach(rig, deck, rail_n, rail_f)
        for parts in frames:
            self.attach(rig, *parts)
        for v, h in arms:
            self.attach(rig, v, h)

        # ================= 动作 =================
        title = self.caption("切成五个固定步骤", name="title",
                             px=640, py=self.PY_TITLE, ink=54,
                             emission=style.WHITE, emission_strength=0.45)
        self.grow(title, f_title, 20, 0.86)
        self.breathe(title, until=end, amount=0.015, period=38)

        # 带首帧就在场（0.55）—— S24 的 4 秒不能空场，f_title 起再长满
        for ob, f0 in ((deck, f_title + 6), (rail_n, f_title + 12),
                       (rail_f, f_title + 12)):
            b = self._base_scale(ob)
            self.key_at(ob, f_title - 8, scale=tuple(v * 0.55 for v in b))
            self.grow(ob, f0, 30)

        # 门架首帧就有前两根的雏形
        for i, parts in enumerate(frames):
            f0 = f_title + 24 + i * 6
            start_scale = 0.55 if i < 2 else 0.0
            for p in parts:
                b = self._base_scale(p)
                self.key_at(p, f_title - 8,
                            scale=tuple(v * start_scale for v in b))
                self.grow(p, f0, 14, 0.55)

        # S25：工位名 + 机械臂逐个入场
        labels = []
        for i, nm in enumerate(ST_NAMES):
            f0 = f_st + i * 8
            lab = self.caption(nm, name=f"stlab{i}", px=ST_LABEL_PX[i],
                               py=ST_LABEL_PY[i], ink=style.INK_SMALL,
                               emission=style.WHITE, emission_strength=0.5)
            self.grow(lab, f0, 14, 1.0)
            labels.append(lab)
            v, h = arms[i]
            self.grow(v, f0 + 2, 12, 1.0)
            self.grow(h, f0 + 6, 12, 1.0)

        # ================= 3 条指令方块 =================
        # 按**世界坐标**沿带轴推进：每条停在一个不同工位 = 流水线并行
        blocks = []
        for k in range(3):
            f0 = f_instr + 12 * k
            blk = self.belt_box(f"instr{k}", ST_T[0], 0.0, BELT_Z + BLK / 2,
                                BLK, BLK, BLK, BLK_PURPLE,
                                metallic=0.2, roughness=0.28,
                                emission=style.PURPLE, es=0.30, bevel=0.01)
            # 编号：七段数码管实体（跟着方块走）
            drig, dsegs = self.digit(f"instr{k}_digit", str(k + 1))
            base = tuple(blk.scale)
            start = belt_at(-0.55, 0.0, BELT_Z + BLK / 2)
            self.key_at(blk, f0, location=start, scale=(0.0,) * 3)
            self.key_at(blk, f0 + 10,
                        location=belt_at(ST_T[0], 0.0, BELT_Z + BLK / 2),
                        scale=base)
            cur = f0 + 10
            # 第 k 条只推进 (4-k) 站 → 终态分别停在第 5 / 4 / 3 站
            for step in range(1, 5 - k):
                cur += 12
                self.key_at(blk, cur,
                            location=belt_at(ST_T[step], 0.0, BELT_Z + BLK / 2))
            self._set_tail(blk, self.to_scene_frame(cur))
            # 数码管跟着方块走（世界坐标；段物体各自打 location 关键帧）
            digit_z = DIGIT_Z0 + DIGIT_H / 2
            for seg in dsegs:
                self.key_at(seg, f0, location=(
                    start[0], start[1], digit_z), scale=(0.0,) * 3)
                self.key_at(seg, f0 + 10, location=(
                    belt_at(ST_T[0], 0.0, digit_z)[0],
                    belt_at(ST_T[0], 0.0, digit_z)[1], digit_z),
                    scale=self._base_scale(seg))
                for step in range(1, 5 - k):
                    w = belt_at(ST_T[step], 0.0, digit_z)
                    self.key_at(seg, f0 + 10 + 12 * step,
                                location=(w[0], w[1], digit_z))
            self.emis(blk, [(f0, 0.30), (cur - 12, 0.30), (cur, 0.55)])
            blocks.append((blk, dsegs, cur))

        # ================= 运镜（缓推）=================
        # 分镜表：f3523 起 dolly（36 帧）。V2 用 cam_push()：沿视线推近 1.10×，
        # 景深焦平面同步。
        self.cam_push(f_instr, f_instr + 36, 1.0, 1.10)

        # ================= 持续动作 =================
        self.breathe(deck, until=end, amount=0.006, period=38)
        self.breathe(rail_n, until=end, amount=0.006, period=38)
        self.breathe(rail_f, until=end, amount=0.006, period=38)
        for i, (v, h) in enumerate(arms):
            self.breathe(v, until=end, amount=0.03, period=32 + 3 * i)
            self.breathe(h, until=end, amount=0.03, period=32 + 3 * i)
        for lab in labels:
            self.breathe(lab, until=end, amount=0.02, period=36)
        for blk, dsegs, cur in blocks:
            self.breathe(blk, until=end, amount=0.03, period=34)


# 工位名：贴在各自门架**近侧立柱落地处下方**，逐站升高（跟随纵深）
ST_LABEL_PX = (421, 612, 782, 935, 1074)
ST_LABEL_PY = (558, 536, 501, 465, 433)   # st0 压到 585 会在 cam_push 后越 630


if __name__ == "__main__":
    OB07().render()
