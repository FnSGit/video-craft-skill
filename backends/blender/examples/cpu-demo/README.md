# 样片《CPU 是怎么干活的》（2026-11-29，3′56″，7093 帧 / 6463 场景帧）

Blender 后端的**质量标尺**：14 个镜头、真实 3D 空间、真数字（M3 / i9-14900K）。

| 文件 | 说明 |
|---|---|
| `frames/overview_1..2.jpg` | 14 镜头中段通览（4×2 网格，2560×720） |
| `frames/ref_OB01..OB14.jpg` | 每镜头一张中段静帧，960×540 |
| `script/storyboard_src.md` / `分镜表.md` | 分镜源（令牌）与填帧后的成品 |
| `script/narration.txt` | 解说词（74 行含注释；39 句、4 章） |
| `script/timeline.md` / `script/timeline.json` | 配音后的时间轴（句/块帧号） |
| `scenes/OB01..OB14.py` | 14 个镜头源码 |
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
| 成片 | `renders/cpu-demo_v1.mp4`（20.6 MB，h264+aac 均 236.433s） |
| 字幕带 | 637–690；判据「带外无墨迹」（620–636 / 691–706 干净） |

## 本片踩出来的模板层缺陷（26 条，见 `core/lessons.md`）

14 条坐标/文字（`to_scene_frame` clamp、`proj()` 硬编码机位与分辨率、`key_at` 游标、
`_drop_keys_after` 递增删除只删一半、`plate()/ball()` lazy snapshot 捕到 (0,0,0)）、
3 条 QC 判据（字幕带判据从「墨迹不触边」改为「带外无墨迹」）、
3 条装配（concat demuxer 使 236.43s 膨胀成 283.73s；symlink 序列 + `-framerate`）、
2 条工具（`VC_SCENES` / `VC_KEEP_FRAMES` 增量重渲）、
4 条 emission 上限（白底 0.55 / 彩底 0.70 / **双面光彩底 0.25** / 白底 2.0）。
