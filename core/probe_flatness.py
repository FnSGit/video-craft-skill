"""扁平度探针（定稿）：世界空间面朝向分布，按**投影面积**加权。

判据：面与视线的夹角
  <10°  正对屏幕（2D 卡片）        10–45° 短缩透视        >45° 侧面/顶面正对
OBLIQUE% = 1 − 正对屏幕占比 —— 「像不像 PPT」的量化口径：
正交正面机位 ≈0%，真实斜视 50–70%。

实现要点（踩过两次）：
  · 面积必须用**世界空间顶点**算（`poly.area` 是局部空间，bevel 后局部面积
    极小且与物体 scale 无关，按 scale^(2/3) 折算会得到 0.000）。
  · 背面剔除用「面心→相机」方向与法线的点积，**不能用视线方向的正负号**
    —— 符号约定取决于法线朝里还是朝外，两种都出现过，会把正面当背面丢掉。

用法：VC_ROOT=<项目根> Blender --background --python probe_flat.py -- <场景> [帧]
"""
import math
import os
import sys

sys.dont_write_bytecode = True
ROOT = os.environ.get("VC_ROOT", "/tmp/cpu-demo")
os.chdir(ROOT)
sys.path.insert(0, ROOT)

import bpy
import importlib.util
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:]
name = argv[0]
frame = int(argv[1]) if len(argv) > 1 else None

spec = importlib.util.spec_from_file_location(f"m_{name}", os.path.join(ROOT, "scenes", f"{name}.py"))
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
t = getattr(mod, name)()
t.setup()
t.construct()
sc = t.scene
if frame is None:
    a, b = t.frame_span if t.frame_span else (1, 1)
    frame = (a + b) // 2
sc.frame_set(frame - t.frame_offset)
bpy.context.view_layer.update()

cam = sc.camera
cam_pos = Vector(cam.location)
ppu2 = t.proj().px_per_unit(0.0) ** 2        # 1 世界单位² → 屏幕像素²

buckets = [0.0, 0.0, 0.0]
dg = bpy.context.evaluated_depsgraph_get()
for ob in sc.objects:
    if ob.type != "MESH":
        continue
    ev = ob.evaluated_get(dg)
    if ev.hide_render:
        continue
    me = ev.to_mesh()
    mw = ev.matrix_world
    nm = mw.to_3x3().inverted_safe().transposed()
    verts = [mw @ v.co for v in me.vertices]
    for poly in me.polygons:
        idx = poly.vertices
        # 世界空间面积：三角扇求和
        p0 = verts[idx[0]]
        area_w = 0.0
        for k in range(1, len(idx) - 1):
            area_w += (verts[idx[k]] - p0).cross(verts[idx[k + 1]] - p0).length / 2.0
        px2 = area_w * ppu2
        if px2 < 4.0:
            continue
        n = (nm @ poly.normal).normalized()
        center = p0
        for k in range(1, len(idx)):
            center += verts[idx[k]]
        center /= len(idx)
        to_cam = (cam_pos - center)
        if n.dot(to_cam) <= 1e-9:           # 背面
            continue
        # 入射角 = 法线与「面心→相机」方向的夹角（0° = 正对屏幕）。
        # ⚠ 不能拿「相机视线方向」当参考 —— 它与法线差 180°，
        #   会把正对面判成背面（实测 100% 落进 deep 桶）。
        dip = n.dot(to_cam.normalized())
        ang = math.degrees(math.acos(min(1.0, max(-1.0, dip))))
        cosv = math.cos(math.radians(ang))
        buckets[0 if ang < 10 else (1 if ang < 45 else 2)] += px2 * cosv
    ev.to_mesh_clear()

tot = sum(buckets) or 1
print(f"FLAT {name} f{frame} front={100*buckets[0]/tot:.1f}% mid={100*buckets[1]/tot:.1f}% "
      f"deep={100*buckets[2]/tot:.1f}% OBLIQUE={100*(buckets[1]+buckets[2])/tot:.1f}%")
