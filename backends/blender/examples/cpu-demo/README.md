# 样片《CPU 是怎么干活的》（2026-11-29，3′56″，7093 帧 / 6463 场景帧）

Blender 后端的**质量标尺**：14 个镜头、真实 3D 空间、真数字（M3 / i9-14900K）。

| 文件 | 说明 |
|---|---|
| `frames/overview_1..2.jpg` | **V2** 14 镜头中段通览（4×2 网格，2560×720） |
| `frames/ref_OB01..OB14_f*.jpg` | **V2** 每镜头一张中段静帧，960×540（文件名带帧号） |
| `script/storyboard_src.md` / `分镜表.md` | 分镜源（令牌）与填帧后的成品 |
| `script/narration.txt` | 解说词（74 行含注释；39 句、4 章） |
| `script/timeline.md` / `script/timeline.json` | 配音后的时间轴（句/块帧号） |
| `scenes/OB01.py..OB14.py` | **V1** 镜头源码（2D 卡片语言，OBLIQUE 10/14 个 ≤21%） |
| `scenes/OB01_v2.py..OB14_v2.py` | **V2** 镜头源码（真 3D：斜机位+装配体+真实厚度+有限台面+景深+三点光，OBLIQUE 全部 ≥99%） |
| `scenes/BUILD_NOTES*.md` | V1 / V2 两代构建记录（机位、几何、实测值、偏离理由） |
| `scenes/BUILD_NOTES.md` | 构建实测记录（1372 行：偏离分镜的地方 + 实测数据） |
| `research.md` | 调研文档（414 行） |
| `config.json` | `{"slug":"cpu-demo","backend":"blender"}` |

## 复现

```bash
cp -r backends/blender/template/{common,scenes,script} <项目>/
cp scenes/*.py <项目>/scenes/
cp script/*.md <项目>/script/          # storyboard_src / narration
cp <项目>/../common/{style,projection,timed_scene,timeline}.py <项目>/common/
~/.venvs/video-craft/bin/python core/tts_build.py --root <项目>     # 生成 timeline.json + audio.wav
bash scripts/gen_frame_offsets.py <项目>                          # 分镜表 → .frame_offsets.json
VC_ENGINE=eevee VC_QUALITY=final bash scripts/render.sh          # 全片
```

`script/timeline.json` 已入库（配音结果），可直接渲，不必重跑 TTS；
但 `script/audio.wav`（44 MB）按 `.gitignore` 不入库。

## 实测

| 项 | 数值 |
|---|---|
| 场景帧 / 全片帧 | 6463 / 7093（630 帧黑场补句间停顿 = 21.0s） |
| EEVEE final 单帧 | ≈0.40 s（6463 帧 ≈ 43 min，M 系单机） |
| 成片 V1 | `renders/cpu-demo_v1.mp4`（20.6 MB，h264+aac 均 236.433s，**已废弃**） |
| 成片 V2 | `renders/cpu-demo_v2.mp4`（30.9 MB，h264+aac 均 236.433s，交付版） |
| 重渲成本 | V2 全片 6463 帧 **4678s**（0.72 s/帧含场景构建），增量 2 镜头 605s |
| 字幕带 | 637–690；判据「带外无墨迹」（620–636 / 691–706 干净） |

## V1 → V2：为什么重做（用户反馈「和 PPT 一样」）

V1 的量化诊断（`core/probe_flatness.py`，`OBLIQUE% = 1 − 正对屏幕面积占比`）：
**14 镜头里 10 个 ≤21%**，画面八成以上可见面积是正对镜头的平面。

六条根因（每条有实测数字）：

| 根因 | 数字 |
|---|---|
| 机位俯角 3.66° | 侧面投影率 sin(3.66°)=**6.4%**，等于正面正交投影 |
| `plate()` 厚 0.02 世界单位 | 屏上 4.9px，可见侧面 **0.31px**（亚像素） |
| 逐物体按屏幕像素定位 | 斜机位下同圈组件各算各自深度 → 四散 |
| 无地面 / 无景深 / 单光源 | 悬空无阴影、全画面等清晰、面内近乎常数色 |

**只改机位救不了**：实测「俯 15° + 板厚 ×8 + 地面」（场景代码不动）会把画面
变成一根撑高的柱子。这是**构图语言问题**。

V2 的处方（四条同时生效）：3/4 机位 + `rig` 装配体 + 真实厚度 + 有限台面/景深/三点光。
详见 `backends/blender/reference/3d-composition.md`。

## 本片踩出来的模板层缺陷（43 条，见 `core/lessons.md`）

14 条坐标/文字（`to_scene_frame` clamp、`proj()` 硬编码机位与分辨率、`key_at` 游标、
`_drop_keys_after` 递增删除只删一半、`plate()/ball()` lazy snapshot 捕到 (0,0,0)）、
3 条 QC 判据（字幕带判据从「墨迹不触边」改为「带外无墨迹」）、
3 条装配（concat demuxer 使 236.43s 膨胀成 283.73s；symlink 序列 + `-framerate`）、
2 条工具（`VC_SCENES` / `VC_KEEP_FRAMES` 增量重渲）、
4 条 emission 上限（白底 0.55 / 彩底 0.70 / **双面光彩底 0.25** / 白底 2.0）、
7 条 V2 重做时新发现（`cam_push` 的 `Action.fcurves` 在 Blender 5.x 分层 Action 下失效、
广告牌深度未随相机动画取最严、`text_add(loc=)` 与 parent 双重叠加、
`proj()` 漏算偏航、无限地面铺满字幕带、淡出未清 breathe 残留、
跟随物体的编号不能用 `caption()`）、
3 条扫光（幽灵要压窄带 / 行程要跨墨迹 / 要等入场结束）。
