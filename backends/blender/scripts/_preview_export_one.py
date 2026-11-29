"""导出单个镜头为独立 .blend（由 preview_blend_build.py 逐场景调用）。

⚠ 为什么必须「一场景一进程」：
`TimedScene.setup()` 第一步调 `clear_scene()`，用的是
`bpy.data.objects.remove(..., do_unlink=True)` —— **作用于全局 bpy.data，
不区分场景**。在同一进程里连着建多个镜头，建第 2 个就会把第 1 个的物体
全删掉。实测（同进程建 14 个）：只有最后一个还剩 75 个物体，其余 13 个
`len(scene.objects) == 0`、`scene.camera is None`，VSE 渲染直接报
「场景 OB01 中没有找到摄像机」。

用法（一般由 preview_blend_build.py 调用，不手跑）：
    VC_ROOT=<项目根> Blender --background --factory-startup \
        --python scripts/_preview_export_one.py -- OB03
产出：
    renders/_scenes/OB03.blend
"""

import importlib.util
import os
import sys

import bpy

ROOT = os.environ.get("VC_ROOT") or os.getcwd()
os.chdir(ROOT)
sys.path.insert(0, ROOT)

name = sys.argv[-1]
os.environ.setdefault("VC_ENGINE", "eevee")
os.environ.setdefault("VC_QUALITY", "final")

spec = importlib.util.spec_from_file_location(f"sc_{name}", f"scenes/{name}.py")
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)
cls = getattr(mod, name)

t = cls()                       # __init__ 读 .frame_offsets.json + 设渲染参数
t.setup()
t.construct()
if t.show_subtitle:
    t._setup_subtitle()

sc = t.scene
sc.name = name
# 关键帧用「场景内帧号」（absolute − frame_offset），frame_start 统一取 1，
# 于是 scene 的第 1 帧 ↔ 全片帧 frame_offset + 1。
sc.frame_start = 1
sc.frame_end = t.frame_span[1] - t.frame_offset
sc.frame_current = 1

os.makedirs("renders/_scenes", exist_ok=True)
out = os.path.abspath(f"renders/_scenes/{name}.blend")
bpy.ops.wm.save_as_mainfile(filepath=out, copy=True)
print("SCENE_BLEND:", out, "objs", len(sc.objects),
      "frames", sc.frame_start, "-", sc.frame_end)
