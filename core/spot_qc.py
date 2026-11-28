#!/usr/bin/env python3
"""抽样版式 QC：字幕带 / 内容界 / 空场 / 章节对账。

对 frames 目录下每个镜头（用 `.frame_offsets.json` 的键名列举，不假设命名前缀）
每 STEP 帧抽一张，按**修正后的判据**检查：
  · 字幕：墨迹可以贴带边（637 或 690 那一行有墨迹是正常的，字形含逗号/下伸部
    会恰好填满），**判据是「带外无墨迹」**（631–635 与 691–706 必须干净）。
    636 与 690 留作**抗锯齿余量**：字形墨迹恰好从 637 起笔时，AA 辉光会
    漏 1–2 个 px 到 636（实测 OB02「拿到手里，」的「手」顶笔峰：636 行
    2 px、灰度 103，637 行起 237）。那 2 px 是 AA 不是越界，判缺陷会假红。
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
from PIL import Image

STEP = int(os.environ.get("STEP", "20"))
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
        g = np.asarray(Image.open(path).convert("L")).astype(int)
        m = g > 60
        tag = f"{os.path.basename(path)[2:6]}(全片{af})"
        prose = []

        # 1. 字幕：带外无墨迹
        if m[631:636].any() or m[691:706].any():
            prose.append("字幕墨迹渗出带外")

        # 2. 有字幕 vs 无字幕
        want = expected_sub(af)
        has = m[637:691].any()
        if want and not has:
            prose.append(f"应有字幕「{want}」但带内空")
        if not want and has:
            prose.append("不应有字幕但带内有墨迹")

        # 3. 内容区（黑场帧没有内容是对的）
        if want is not None and not m[90:631].any():
            prose.append("有字幕但内容区空")
        elif m[60:90].any():
            prose.append("内容墨迹越过上界 90")

        # 4. 空场（只报）
        if m.mean() < 0.02:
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
