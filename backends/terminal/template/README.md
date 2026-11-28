# 终端教学片模板（terminal 后端）

> 由 `backends/terminal/scripts/new_project.sh` 生成。目录与文件说明见
> `backends/terminal/README.md`。

## 流程

```bash
# 1. 写解说词（core 格式，# BACKEND terminal）
vi script/narration.txt

# 2. 时间轴 + 配音（core 脚本，读 config.json 的 slug/lang）
~/.venvs/video-craft/bin/python scripts/tts_build.py

# 3. 分镜源写「哪句解说播哪段 cast 的哪段时间」→ 令牌替换出帧号
vi script/storyboard_src.md
~/.venvs/video-craft/bin/python scripts/render_storyboard.py

# 4. 录制（或手写 .cast）
vi recordings/commands.sh
scripts/record.sh SC01

# 5. 渲染：cast → 帧序列 → mp4 + fin_frames/
scripts/render.sh

# 6. QC
~/.venvs/video-craft/bin/python scripts/motion_check.py --frames fin_frames --shots SC01:1-200 --still-max 8.0 --no-hold
```
