"""timeline.json → bpy 关键帧时间点转换器。

**这是整套 blender 后端的基石。** core/tts_build.py 产出
`script/timeline.json`（每句/每字幕块的 from/to，单位是**帧**）。
blender 侧的一切动画都必须以帧号定位，否则画面与配音对不上。

为什么需要它：
  - Blender 原生 API 是 `object.keyframe_insert(data_path, frame=N)`，
    帧号就是 scene.frame_set() 的整数。看起来直接可用，但有三处不一致：
    1. core 的帧号从 **1** 开始，Blender 的 frame_start 可以从任意数起；
    2. core 的句子是「一句 → 多个字幕块（`|` 切分）」，blender 场景想按
       **块** 做动作（一个节拍一个动作），需要展平；
    3. 章节卡、段末停顿这些「节奏事件」在 core 里散落在 chapters/para 字段，
       blender 场景想直接拿到「下一个事件在哪一帧」。
  - 于是写一次转换器，把 timeline.json 转成「按帧索引的事件表」，
    场景代码只查 `tl.at(frame)` / `tl.range(frame)`，不自己解析 JSON。

用法（场景脚本里）：
    from common.timeline import Timeline

    tl = Timeline("script/timeline.json")
    class OB01(TimedScene):
        def construct(self):
            box = self.cube()                       # 模板的图元
            self.show(box, until=tl.next_event())   # 入场到下一个事件
            self.hold(tl.dur("S03"))               # S03 整句停留

⚠ 单位：本模块所有 from/to **都是帧（int）**，不是秒。
  秒与帧的换算只在渲染设置（scene.render.fps）出现一次，见 `to_seconds()`。
"""
from __future__ import annotations

import json
import os
from typing import Iterator, NamedTuple


class Event(NamedTuple):
    """一个可定位的时间点。kind ∈ sentence/sub/chapter/end。"""
    kind: str
    frame: int          # 起始帧（1 起）
    end: int            # 结束帧（含）
    id: str             # S01 / S01.c2 / C2 / TOTAL
    text: str           # 字幕块文本 / 章名
    sentence: str       # 所属句子 id（chapter 事件为 ''）


class TimelineError(RuntimeError):
    pass


class Timeline:
    """timeline.json 的帧号视图。只读，构造后不变。"""

    def __init__(self, path: str = "script/timeline.json", root: str = ""):
        self.path = os.path.join(root, path) if root else path
        if not os.path.exists(self.path):
            raise TimelineError(
                f"{self.path} 不存在——先跑 core/tts_build.py 生成时间轴"
                f"（例：~/.venvs/video-craft/bin/python core/tts_build.py --root <项目根>）"
            )
        with open(self.path, encoding="utf-8") as f:
            tl = json.load(f)
        self.fps: int = int(tl.get("fps", 30))
        self.total_frames: int = int(tl.get("total_frames", 0))
        self.lang: str = tl.get("lang", "zh")
        self.engine: str = tl.get("engine", "")
        self.raw = tl
        self._events: list[Event] = []
        for c in tl.get("chapters", []):
            self._events.append(Event("chapter", int(c["from"]), 0, f"C{c['n']}", c["title"], ""))
        for s in tl.get("sentences", []):
            sid = s["id"]
            self._events.append(
                Event("sentence", int(s["from"]), int(s["to"]), sid, s["text"], sid)
            )
            for i, sb in enumerate(s.get("subs", [])):
                self._events.append(
                    Event("sub", int(sb["from"]), int(sb["to"]),
                          f"{sid}.c{i + 1}", sb["text"], sid)
                )
        self._events.append(Event("end", self.total_frames, self.total_frames,
                                  "TOTAL", "", ""))
        self._events.sort(key=lambda e: (e.frame, 0 if e.kind == "sentence" else 1))

    # ---------- 基础换算 ----------
    def to_frame(self, seconds: float) -> int:
        """秒 → 帧（四舍五入，与 core/tts_build.py 的 round(t*fps) 同口径）。"""
        return int(round(seconds * self.fps))

    def to_seconds(self, frame: int) -> float:
        """帧 → 秒。"""
        return frame / self.fps

    def sec(self, a: int, b: int) -> float:
        """帧区间 [a,b] 的时长（秒，闭区间）。"""
        return (b - a + 1) / self.fps

    # ---------- 事件表 ----------
    def __iter__(self) -> Iterator[Event]:
        return iter(self._events)

    def all(self, kind: str | None = None) -> list[Event]:
        if kind is None:
            return list(self._events)
        return [e for e in self._events if e.kind == kind]

    def at(self, frame: int) -> Event | None:
        """该帧所在的事件（优先返回最细的：sub > sentence > chapter）。"""
        best = None
        for e in self._events:
            if e.kind == "end":
                continue
            if e.frame <= frame <= max(e.end, e.frame):
                if best is None or _specificity(e.kind) > _specificity(best.kind):
                    best = e
        return best

    def subtitle_at(self, frame: int) -> str:
        """该帧的字幕文本（无字幕则 ''）。"""
        e = self.at(frame)
        return e.text if e is not None and e.kind in ("sub", "sentence") else ""

    def chapter_at(self, frame: int) -> str:
        """该帧所在的章名（不在任何章则 ''）。"""
        name = ""
        for e in self._events:
            if e.kind != "chapter":
                continue
            if e.frame <= frame:
                name = e.text
        return name

    def find(self, ident: str) -> Event | None:
        """按 id 找事件：'S01' / 'S01.c2' / 'C2' / 'TOTAL'。"""
        for e in self._events:
            if e.id == ident:
                return e
        return None

    def frame_of(self, ident: str, default: int | None = None) -> int:
        e = self.find(ident)
        if e is None:
            if default is not None:
                return default
            raise TimelineError(f"timeline 里没有 {ident}（可用：{[x.id for x in self._events][:8]}…）")
        return e.frame

    def end_of(self, ident: str) -> int:
        e = self.find(ident)
        if e is None:
            raise TimelineError(f"timeline 里没有 {ident}")
        return max(e.end, e.frame)

    def next_event(self, frame: int, kinds=("sub", "sentence", "chapter")) -> int:
        """frame 之后最近一个事件的起始帧；没有则返回 total_frames。"""
        cand = [e.frame for e in self._events
                if e.kind in kinds and e.frame > frame]
        return min(cand) if cand else self.total_frames

    def prev_event(self, frame: int, kinds=("sub", "sentence", "chapter")) -> int:
        """frame 之前最近一个事件的起始帧；没有则返回 1。"""
        cand = [e.frame for e in self._events
                if e.kind in kinds and e.frame < frame]
        return max(cand) if cand else 1

    # ---------- 区间 ----------
    def dur(self, ident: str) -> int:
        """事件持续帧数（闭区间）。"""
        e = self.find(ident)
        if e is None:
            raise TimelineError(f"timeline 里没有 {ident}")
        return max(e.end, e.frame) - e.frame + 1

    def range(self, ident: str) -> tuple[int, int]:
        """事件帧区间 (from, to)，闭区间。"""
        e = self.find(ident)
        if e is None:
            raise TimelineError(f"timeline 里没有 {ident}")
        return e.frame, max(e.end, e.frame)

    def scene_span(self, idents: list[str]) -> tuple[int, int]:
        """一组事件覆盖的帧区间（用于 TimedScene.frame_span 帧预算核对）。"""
        a = min(self.frame_of(i) for i in idents)
        b = max(self.end_of(i) for i in idents)
        return a, b

    # ---------- 关键帧 ----------
    def keyframes(self, idents: list[str]) -> list[int]:
        """把一组 id 转成**排序去重**的关键帧号（写 bpy 关键帧用）。"""
        ks = sorted({self.frame_of(i) for i in idents})
        return ks

    def key_at(self, obj, ident: str, **props) -> int:
        """在 ident 指定的帧上给 obj 的 props 打关键帧，返回帧号。

        props 形如 {"location": (1,2,0), "rotation_euler": (0,0,0.5)}。
        位置/旋转/缩放之外的属性用 `attr` 直接给 data_path。
        """
        frame = self.frame_of(ident)
        for path, value in props.items():
            if path.startswith(":"):            # ':' 前缀 = 任意 data_path，如 ':scale'
                data_path = path[1:]
            else:
                data_path = path
            if path.startswith(":") or path in ("location", "rotation_euler", "scale"):
                setattr(obj, data_path, value)
            else:
                setattr(obj, data_path, value)
            obj.keyframe_insert(data_path=data_path, frame=frame)
        return frame

    def __repr__(self) -> str:
        return (f"<Timeline {os.path.basename(self.path)} fps={self.fps} "
                f"total={self.total_frames} ({self.to_seconds(self.total_frames):.1f}s) "
                f"events={len(self._events)} lang={self.lang}>")


def _specificity(kind: str) -> int:
    return {"chapter": 1, "sentence": 2, "sub": 3}.get(kind, 0)
