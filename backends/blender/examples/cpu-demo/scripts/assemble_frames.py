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
输出**符号链接序号序列** `out_dir/f_0001.jpg … f_NNNN.jpg`，交给
`ffmpeg -framerate 30 -i out_dir/f_%04d.jpg`。不用 concat demuxer ——
实测它对同一张黑帧重复引用会累积错误时间戳（7093 帧应 236.43 s，实际 283.73 s）。

黑帧用 ffmpeg 生成一次（1280×720 JPEG），与场景帧同规格。
"""
import json
import os
import subprocess
import sys

# 项目根：render.sh 会 export VC_ROOT；单独手动跑时退回当前目录。
# ⚠ 不能从 __file__ 往上找——本脚本住在后端的 scripts/ 里，
#   而 .frame_offsets.json / script/timeline.json 在**项目根**。
ROOT = os.environ.get("VC_ROOT") or os.getcwd()


def main(frames_dir: str, out_dir: str, black: str) -> None:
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

    # ⚠ 必须输出**符号链接序号序列**，不能用 ffmpeg concat demuxer。
    #   实测 concat 对同一张 JPEG（黑帧）重复引用会累积错误时间戳：
    #   7093 帧 @30 应 236.43 s，concat 出 **283.73 s**（长 20%）。
    #   走 `-framerate 30 -i out/f_%04d.jpg` 则精确 236.433 s。
    os.makedirs(out_dir, exist_ok=True)
    for old in os.listdir(out_dir):
        os.unlink(os.path.join(out_dir, old))
    n_black = 0
    for f in range(1, total + 1):
        p = scene_of.get(f)
        if p is None:
            p = black
            n_black += 1
        os.symlink(os.path.abspath(p),
                   os.path.join(out_dir, f"f_{f:04d}.jpg"))

    print(f"装配序列: {total} 帧（黑帧 {n_black}，占 {n_black / fps:.1f} s，"
          f"场景覆盖 {len(scene_of)} 帧），总时长 {total / fps:.1f} s")


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit("usage: assemble_frames.py <frames_dir> <out_seq_dir> <black.jpg>")
    main(sys.argv[1], sys.argv[2], sys.argv[3])
