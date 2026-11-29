"""紫色饱和探针：量一帧里紫件的强调色有没有被三点光冲白。

判据来自实测标定（三点光 key520/fill60/rim180 + stage，同一个紫立方体）：
    base(0.30,0.22,0.62) + es0.55 → B−R 中位 **+51**（这张图的「紫」已经很淡）
    base(0.20,0.12,0.55) + es0.20 → **+71**（推荐）
    base(0.14,0.08,0.45) + es0.15 → **+90**（强紫 / 主角）

判据：取「够亮且蓝高于红」的像素，再取 B−R 高分位 75% 的核心簇，量其 B−R 中位。
    ≤ +48  截白（V1 成片全片落在 +32..+44，就是观众看到的「发白紫」）
    +48..+60  偏淡        ≥ +60  保住了紫（三点光标定 base(0.20,0.12,0.55)+es0.20 = +71）

同口径实测对照：V1 成片 f1274 = **+42**（就是观众看到的「发白紫」）；
三点光标定 base(0.20,0.12,0.55)+es0.20 = **+71**（这才是真紫）。
**目标是 ≥ +60** —— V1 全片落在 +32..+44，比它高 20 以上才算明显更紫。

⚠ 不要把全帧分位点直接当紫件：紫件在全幅里占比小，高分位会被白字/灰板抢走
（实测 V1 成片 f4865 全场最紫的其实是白色高光，分位法报 +8 假红）。

用法：
    python3 probe_purple.py <图片|帧目录> [--shot OB03]
"""
import glob
import os
import sys

import numpy as np
from PIL import Image


def purple_stats(path):
    a = np.asarray(Image.open(path).convert("RGB")).astype(int)
    br = a[:, :, 2] - a[:, :, 0]
    lum = a.sum(axis=2)
    # ⚠ 必须同时要求**蓝是三个通道里最高的**（B 要压过 G）：
    #   否则绿PCB（147,178,160）这种 B−R=13 的像素会被当成紫件（实测误报）。
    # 紫 = 蓝显著高于**红**、且蓝高于**绿**（紫的蓝比绿高，灰/绿板的蓝不高）
    cand = (lum > 200) & (br > 25) & (a[:, :, 2] >= a[:, :, 1] + 20)
    if int(cand.sum()) < 200:
        return None
    thr = np.percentile(br[cand], 75)
    core = cand & (br >= thr)
    return {
        "n": int(core.sum()),
        "mean": tuple(int(v) for v in a[core].mean(axis=0)),
        "br": int(np.median(br[core])),
    }


def main():
    args = sys.argv[1:]
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
        sys.exit(1)
    target = args[0]
    shot = args[args.index("--shot") + 1] if "--shot" in args else None

    if os.path.isdir(target):
        files = sorted(glob.glob(os.path.join(target, "f_*.jpg")))
        if len(files) > 12:
            files = files[:: max(1, len(files) // 12)]
    else:
        files = [target]

    bad = 0
    print(f"{'文件':<26}{'核心像素':>9}{'均值 RGB':>20}{'B−R':>7}  判")
    for f in files:
        st = purple_stats(f)
        name = os.path.basename(f)
        if st is None:
            print(f"{name:<26}{'—':>9}{'无紫件候选':>20}{'':>7}  （本帧无紫件）")
            continue
        verdict = "截白" if st["br"] <= 48 else ("偏淡" if st["br"] < 60 else "OK")
        bad += verdict == "截白"
        print(f"{name:<26}{st['n']:>9}{str(st['mean']):>20}{st['br']:>7}  {verdict}")
    if shot:
        print(f"\n{shot}: {'截白' if bad else 'OK'}")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
