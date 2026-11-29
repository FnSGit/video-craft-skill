"""把全部镜头装进一个 Blender 工程，供 GUI 预览 / 逐帧核对 / 剪辑台播放。

用法（项目根执行）：
    bash scripts/preview_blend.sh                       # 默认停在首个镜头
    VC_PREVIEW_SCENE=OB07 bash scripts/preview_blend.sh  # 指定打开时停在哪个镜头
产出：
    renders/<slug>_preview.blend  （还需 scripts/preview_blend_finish.py 收口一次）
      · 每个镜头一个独立 scene（帧号用「场景内帧」）
      · VIDEO_EDIT 场景：VSE 按绝对帧号串成整片 + 成片 mp4 作参考条
      · Text 数据块 vc_viewport.py：加载后自动切「渲染着色 + 相机视角」

⚠ 三条实测结论（决定了本脚本的形态，别改回去）：

1. **必须一场景一进程导出**。`TimedScene.setup()` 的 `clear_scene()` 是
   `bpy.data.objects.remove()`，作用于全局 bpy.data，跨场景删。同进程建
   14 个镜头 → 只有最后一个还有物体，其余 `scene.objects` 为空、
   `scene.camera is None`，VSE 报「没有找到摄像机」。

2. **不要在 background 模式把 VIEW_3D 区改成 SEQUENCE_EDITOR**。类型能改，
   但 SpaceSequenceEditor 的 View2D 不初始化：`zoom_percentage` 存成 nan、
   CHANNELS 区宽 1px，重开 .blend 是一片黑网格、条带完全不可见。VSE 剪辑台
   留在 VIDEO_EDIT 场景里，用「渲染 → 播放动画」整片播放。

3. **视口着色与 SE 的 View2D 都不能从 background 写对**（存完重开是 SOLID /
   zoom=0 的黑网格）。Blender 5.x 又默认禁止自动执行 .blend 里的 Python
   （Text + `use_module` 会弹「出于安全原因，禁止自动执行」）。
   所以本脚本只保证「打开 = 相机视角能看见画面」；要成片级别的视口着色，
   按 Alt+A 手动切 RENDERED，或直接用「渲染 → 播放动画」。

字幕的 `hide_viewport` 关键帧由 `common/timed_scene.py` 一并打（否则 GUI
里会看到全片所有字幕块叠在同一画面 —— render 不受影响，是纯视口假象）。
"""

import json
import os
import subprocess
import sys

import bpy

ROOT = os.environ.get("VC_ROOT") or os.getcwd()
os.chdir(ROOT)

offsets = json.load(open(".frame_offsets.json", encoding="utf-8"))
timeline = json.load(open("script/timeline.json", encoding="utf-8"))
slug = json.load(open("config.json", encoding="utf-8"))["slug"]

BLENDER = os.environ.get("BLENDER_BIN") or "/Applications/Blender.app/Contents/MacOS/Blender"
SCENE_DIR = os.path.abspath("renders/_scenes")




def export_all():
    os.makedirs(SCENE_DIR, exist_ok=True)
    env = dict(os.environ, VC_ROOT=ROOT)
    env.setdefault("VC_ENGINE", "eevee")
    env.setdefault("VC_QUALITY", "final")
    names = sorted(offsets)
    for i, name in enumerate(names, 1):
        out = os.path.join(SCENE_DIR, f"{name}.blend")
        # 复用条件：.blend 比场景脚本与公共层都新
        fresh = max(os.path.getmtime(f"scenes/{name}.py"),
                    os.path.getmtime("common/timed_scene.py"),
                    os.path.getmtime("common/style.py"),
                    os.path.getmtime("common/projection.py"))
        if os.path.exists(out) and os.path.getmtime(out) >= fresh:
            print(f"  [{i}/{len(names)}] {name} 复用")
            continue
        print(f"  [{i}/{len(names)}] {name} 导出…")
        subprocess.run([BLENDER, "--background", "--factory-startup",
                        "--python", "scripts/_preview_export_one.py", "--", name],
                       cwd=ROOT, env=env, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return names


def assemble(names):
    for ob in list(bpy.data.objects):
        for coll in list(ob.users_collection):
            coll.objects.unlink(ob)
    bpy.context.scene.name = "BOOT"

    for i, name in enumerate(names, 1):
        print(f"  append {i}/{len(names)} {name}")
        with bpy.data.libraries.load(os.path.join(SCENE_DIR, f"{name}.blend"),
                                     link=False) as (src, dst):
            dst.scenes = [name]
        if bpy.data.scenes.get(name) is None:
            raise RuntimeError(f"append 失败：找不到 scene {name}")

    edit = bpy.data.scenes.new("VIDEO_EDIT")
    bpy.context.window.scene = edit
    r = edit.render
    r.resolution_x, r.resolution_y = 1280, 720
    r.resolution_percentage = 100
    r.fps, r.fps_base = 30, 1.0
    r.use_sequencer = True
    edit.view_settings.view_transform = "Standard"
    edit.sequence_editor_create()
    strips = edit.sequence_editor.strips

    for name in names:
        strips.new_scene(name, bpy.data.scenes[name], 1, int(offsets[name]["start"]))

    mp4 = f"renders/{slug}_v1.mp4"
    if os.path.exists(mp4):
        strips.new_movie("成片参考", os.path.abspath(mp4), 3, 1).mute = True

    edit.frame_start = 1
    edit.frame_end = int(timeline["total_frames"])

    # 打开就停在**主镜头的 3D 相机视角**：空格键直接播这一个镜头，看得见布局。
    # ⚠ 不在这里把 VIEW_3D 切成 SEQUENCE_EDITOR —— 实测 background 模式下
    #   切了存盘，重开是 zoom=0 / CHANNELS 宽 1px 的一片黑网格（View2D 只在
    #   GUI 会话里初始化，没法从 headless 写对）。要在 GUI 里用剪辑台：
    #   场景下拉切到 VIDEO_EDIT，再在视图里按 Shift+F5 换成序列编辑器。
    win = bpy.context.window
    win.scene = bpy.data.scenes[sorted(offsets)[0]]
    for area in win.screen.areas:
        if area.type == "VIEW_3D":
            area.spaces.active.region_3d.view_perspective = "CAMERA"

    out = os.path.abspath(f"renders/{slug}_preview.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out)
    print("PREVIEW_BLEND:", out, "scenes", len(names) + 2)
    print("  打开后：空格播放当前镜头；场景下拉切 VIDEO_EDIT 看整片剪辑台")


def main():
    assemble(export_all())


if __name__ == "__main__":
    main()
