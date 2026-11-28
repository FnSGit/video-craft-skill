#!/usr/bin/env python3
"""按**全片绝对帧号**把各场景的帧文件拼成 ffmpeg concat 列表，间隙补黑帧。

⚠ 这个脚本存在的理由（2026-11-29 实测）：

`render.sh` 原先直接 `for S in $SCENES; for f in $FR/tmp/..."` 顺序拼——
每个场景的帧文件都是 `f_0001..f_NNNN`（**场景内相对帧号**），所以：

1. **场景之间的空白帧全丢。** 本片 14 个场景之间有 15 段间隙（章间隔 /
   段间隔 / 片头 lead / 片尾 tail），合计 630 帧 = 21.0 s。直接拼出来
   画面只有 215.4 s，而音频/timeline 是 236.4 s → **末镜累计错位 14.8 s**。
2. **帧号不是全片帧号。** OB03 声明占全片 f836-f1713，文件却是 f_0001-f_0878。
   任何按全片帧号索引帧文件的消费方（QC 抽帧对账、按时间点截静图）都会错。

本脚本按 `timeline.json` 的 `total_frames` 逐帧决定「用哪个文件」：
    frame ∈ 某场景区间 → 该场景的 f_(frame - start + 1)
    否则 → 黑帧（同一张黑图重复引用，不占磁盘）
输出 list.txt（每行一个绝对路径，ffmpeg concat 用）。

黑帧用 ffmpeg 生成一次（1280×720 JPEG），与场景帧同规格。
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main(frames_dir: str, out_list: str, black: str) -> None:
    offs = json.load(open(os.path.join(ROOT, ".frame_offsets.json")))
    tl = json.load(open(os.path.join(ROOT, "script", "timeline.json")))
    total = int(tl["total_frames"])
    fps = int(tl.get("fps", 30))

    # 绝对值最大的那一帧决定黑帧数量
    w = int(tl.get("width", 1280)) if "width" in tl else 1280
    h = int(tl.get("height", 720)) if "height" in tl else 720

    # 每个场景：绝对帧 → 帧文件路径
    scene_of = {}
    for name, rng in offs.items():
        start, end = int(rng["start"]), int(rng["end"])
        for f in range(start, end + 1):
            p = os.path.join(frames_dir, name, f"f_{f - start + 1:04d}.jpg")
            if os.path.exists(p):
                scene_of[f] = p

    if not scene_of:
        sys.exit(f"装配失败：{frames_dir} 下没有任何帧文件")

    # 黑帧（间隙填充）。只生成一次，重复引用。
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi",
         "-i", f"color=c=black:s={w}x{h}:d=1", "-frames:v", "1", black],
        check=True,
    )

    n_black = 0
    with open(out_list, "w") as fp:
        for f in range(1, total + 1):
            p = scene_of.get(f)
            if p is None:
                p = black
                n_black += 1
            fp.write(f"file '{p}'\n")

    missing = [f for f in scene_of if scene_of[f] is None]
    print(f"concat list: {total} 帧（黑帧 {n_black}，占 {n_black / fps:.1f} s），"
          f"场景覆盖 {len(scene_of)} 帧，总时长 {total / fps:.1f} s")
    if missing:
        print(f"⚠ {len(missing)} 个应为场景的帧缺文件")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit("usage: assemble_frames.py <frames_dir> <out_list.txt> <black.jpg>")
    main(sys.argv[1], sys.argv[2], sys.argv[3])
