"""在 GUI 会话里把视口调成「渲染着色 + 相机视角」，打开即看到成片画面。

由 scripts/preview_open.sh 调用（必须**带窗口**启动 Blender，
`--background` 下视口着色设了也存不住、也看不见）。

用法：
    /Applications/Blender.app/Contents/MacOS/Blender renders/<slug>_preview.blend \
        --python scripts/_preview_view.py [-- 场景名 帧号]
"""

import sys

import bpy

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
scene_name = args[0] if args else None
frame = int(args[1]) if len(args) > 1 else None


def apply_view():
    try:
        win = bpy.context.window
        if scene_name and scene_name in bpy.data.scenes:
            win.scene = bpy.data.scenes[scene_name]
        if frame is not None:
            win.scene.frame_current = frame
        areas = [a for a in win.screen.areas if a.type == "VIEW_3D"]
        if not areas:
            # .blend 里如果大区被存成了序列编辑器（上一轮 GUI 收口留下的），
            # 这里改回 3D 视角 —— 用户在 GUI 里转 SEQUENCE_EDITOR 会真的被持久化。
            big = max(win.screen.areas, key=lambda a: a.width * a.height)
            big.type = "VIEW_3D"
            areas = [big]
        for area in areas:
            if area.type == "VIEW_3D":
                sp = area.spaces.active
                # RENDERED = EEVEE 实时，看到的和成片一致
                sp.shading.type = "RENDERED"
                sp.shading.use_scene_lights = True
                sp.shading.use_scene_world = True
                sp.region_3d.view_perspective = "CAMERA"
                sp.overlay.show_overlays = False
                sp.show_gizmo = False
                # 相机视角默认把画幅缩得比视口小（四周都是灰边），看着别扭。
                # 用算子撑满视口 —— 直接写 view_camera_zoom 猜不准（实测
                # 1.35 几乎无变化、2.0 反向缩小），算子算出来是 29.19。
                region = next((r for r in area.regions if r.type == "WINDOW"), None)
                if region and region.width > 10:
                    with bpy.context.temp_override(window=win, area=area,
                                                   region=region, space_data=sp):
                        bpy.ops.view3d.view_center_camera()
    except Exception:
        pass                    # 视口美化失败不影响打开工程本身


bpy.app.timers.register(apply_view, first_interval=1.0)
