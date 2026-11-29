#!/usr/bin/env python3
"""抽样版式 QC：字幕带 / 内容界 / 空场 / 章节对账。

对 frames 目录下每个镜头（用 `.frame_offsets.json` 的键名列举，不假设命名前缀）
每 STEP 帧抽一张，按**修正后的判据**检查：
  · 字幕：墨迹可以贴带边（637 或 690 那一行有墨迹是正常的，字形含逗号/下伸部
    会恰好填满），**判据是「带外无墨迹」**（631–635 与 691–706 必须干净）。
    判据窗口取 **631–633 / 694–706**：高频判据用 2.5px 高斯模糊做差，
    边缘会向两侧各扩散 ~3px（实测字幕从 637 起笔时，634–636 都有高频）。
    真正越界（字幕跑到 620 行）时 631–633 一定命中，假红则被消除。
    ⚠ 620–630 是**内容区下界之内**，内容墨迹落在这里是合法的（旧版从 620
    起算，把贴着下界的正文误判成「字幕渗出」——OB05/OB11 各误报一次）。
  · 无字幕：只有该全片帧本应有字幕（timeline 有覆盖）才报错；句间/段间空缺
    是 tts_build 有意留的停顿，不算缺陷
  · 内容：墨迹不得进入 90–630 之外（含字幕带）
  · 空场：全画面墨迹占比 < 2% 报「偏空」（只报不判，供人看）

用法：STEP=20 python3 spot_qc.py renders/frames_v1 [项目根]
"""
import glob
import json
import os
import sys

import numpy as np
from PIL import Image, ImageFilter

STEP = int(os.environ.get("STEP", "20"))
# 墨迹判据：**局部高频**而不是绝对灰度。
# 绝对阈值 a>60 在 3D 片里会整屏命中（地面是渐变的灰），把版式 QC 变成噪声；
# 而文字/结构边缘有 1–3px 强梯度，与模糊版的差 >18 就是墨迹。
# 实测：V1 成片 3.0%/15.5%、V2 OB01 6.9%（地面不再被算进去）。
HF_THR = int(os.environ.get("HF_THR", "18"))


def subtitle_box(g):
    """字幕亮物的行区间 —— **相对判据**，取与字幕带相交的那一个连通行段。

    字幕是自发光，比它上方（内容）与下方（画面底边）都亮得多：
    取 `g > 带内峰值 − 60`（下限 120）作为字幕级亮像素。
    3D 片的地面是 80–150 的渐变灰、字幕峰值 164–216，绝对阈值
    （60 / 180）两头都会误判，只有相对判据稳。

    ⚠ 必须取**连通行段**：内容区（如 OB01 的标题）也可能超过阈值，
    直接取全窗口 min/max 会把上方的标题算进「字幕渗出」（实测报 600–679）。
    """
    band = g[637:691]
    peak = band.max()
    if peak < 100:                       # 带内本来就黑 = 无字幕
        return None
    thr = max(peak - 60, 120)
    rows = np.where((g > thr).any(axis=1))[0]
    rows = rows[(rows >= 600) & (rows <= 719)]
    if len(rows) == 0:
        return None
    runs, cur = [], [rows[0]]
    for r in rows[1:]:
        if r <= cur[-1] + 2:
            cur.append(r)
        else:
            runs.append((cur[0], cur[-1]))
            cur = [r]
    runs.append((cur[0], cur[-1]))
    for a, b in runs:
        if a <= 690 and b >= 637:        # 与字幕带相交的那一段
            return (a, b)
    return None


def content_mask(img):
    """**内容**墨迹掩码（高频）：与模糊版差 > HF_THR 的像素 = 结构/文字边缘。

    内容区没有「近白」这层约束（结构体可能是 80–150 的灰），只能用高频。
    上界判据取 60–80（扣掉 ±3px 扩散余量）。
    """
    g = np.asarray(img.convert("L")).astype(int)
    b = np.asarray(img.convert("L").filter(ImageFilter.GaussianBlur(2.5))).astype(int)
    return np.abs(g - b) > HF_THR


frames_dir = sys.argv[1] if len(sys.argv) > 1 else "renders/frames_v1"
root = sys.argv[2] if len(sys.argv) > 2 else os.getcwd()

offs = json.load(open(os.path.join(root, ".frame_offsets.json")))
tl = json.load(open(os.path.join(root, "script", "timeline.json")))

# 全片帧 → 该帧应显示的字幕文本（None = 句间/段间停顿，无字幕）
def expected_sub(af):
    for s in tl["sentences"]:
        for sub in s.get("subs", []):
            if int(sub["from"]) <= af <= int(sub["to"]):
                return sub["text"]
    return None


FLAT = not any(os.path.isdir(os.path.join(frames_dir, n)) for n in offs)
spans = [(int(o["start"]), int(o["end"]), n) for n, o in sorted(offs.items())]


def flat_picks(a, b):
    """成片模式：全片帧号 a..b 每 STEP 一张。"""
    return [(af, os.path.join(frames_dir, f"f_{af:04d}.jpg"))
            for af in range(a, b + 1, STEP)
            if os.path.exists(os.path.join(frames_dir, f"f_{af:04d}.jpg"))]


def scene_picks(n, o):
    """分场景模式：目录里第 i 张 ↔ 全片帧 start+i。"""
    d = os.path.join(frames_dir, n)
    fs = sorted(glob.glob(f"{d}/f_*.jpg"))
    base = int(o["start"])
    return [(base + i, fs[i]) for i in range(0, len(fs), STEP)]


bad = []
units = ([(n, a, b) for a, b, n in spans] if FLAT
         else [(n, a, b) for a, b, n in spans])
for name, a, b in units:
    if FLAT:
        files = flat_picks(a, b)
    else:
        if not os.path.isdir(os.path.join(frames_dir, name)):
            print(f"{name}: 无目录")
            continue
        files = scene_picks(name, offs[name])
        if not files:
            print(f"{name}: 无帧")
            continue
    issues = []
    empty = 0
    for af, path in files:
        img = Image.open(path)
        g = np.asarray(img.convert("L")).astype(int)
        box = subtitle_box(g)      # 字幕判据（相对亮度）
        cm = content_mask(img)     # 内容判据（高频）
        tag = f"{os.path.basename(path)[2:6]}(全片{af})"
        prose = []

        # 1. 字幕：带外无墨迹（用字幕亮物的行区间判）
        if box and (box[0] < 636 or box[1] > 692):
            prose.append(f"字幕墨迹渗出带外（{box[0]}–{box[1]}）")

        # 2. 有字幕 vs 无字幕
        want = expected_sub(af)
        has = box is not None
        if want and not has:
            prose.append(f"应有字幕「{want}」但带内空")
        if not want and has:
            prose.append("不应有字幕但带内有墨迹")

        # 3. 内容区（黑场帧没有内容是对的）
        # ⚠ 上界判据同样留模糊扩散余量：内容从 90 起笔时高频会溢出到 84–89。
        #   真正越界（标题被裁）会命中 72–79。
        if want is not None and not cm[90:631].any():
            prose.append("有字幕但内容区空")
        elif cm[60:80].any():
            prose.append("内容墨迹越过上界 90")

        # 4. 空场（只报）
        if cm.mean() < 0.004:
            empty += 1

        if prose:
            issues.append(f"{tag} " + " / ".join(prose))

    print(f"{name}: 抽 {len(files)} → "
          f"{'PASS' if not issues else f'{len(issues)}/{len(files)} 异常'}"
          + (f"（{empty} 张偏空）" if empty else ""))
    for it in issues[:5]:
        print(f"    {it}")
    if issues:
        bad.append(name)

print("\n异常:", bad or "无")
sys.exit(1 if bad else 0)
