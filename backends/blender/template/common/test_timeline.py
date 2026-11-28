#!/usr/bin/env python3
"""common/timeline.py 的单元测试。

不需要 Blender：Timeline 是纯数据层（json → 帧号事件表），
在 ~/.venvs/video-craft 的 Python 3.13 上直接跑。

数据源：用 manim 样片《梯度下降的公式》的真 timeline.json（3962 帧 / 2 章 / 38 句）。
    它由 core/tts_build.py 产出，是本后端与 core 的真实契约。

跑法：
    ~/.venvs/video-craft/bin/python backends/blender/template/common/test_timeline.py
"""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# 找到 manim 样片的 timeline.json（相对本文件：../../../manim/examples/...）
CANDIDATES = [
    os.path.join(HERE, "..", "..", "..", "manim", "examples", "gradient-descent", "script", "timeline.json"),
    os.path.join(HERE, "..", "..", "manim", "examples", "gradient-descent", "script", "timeline.json"),
]
TL_PATH = next((p for p in CANDIDATES if os.path.exists(p)), "")

sys.path.insert(0, os.path.dirname(HERE))   # template/，让 `common` 成为包
from common.timeline import Event, Timeline, TimelineError  # noqa: E402


@unittest.skipUnless(TL_PATH, f"找不到样片 timeline.json（试过 {CANDIDATES}）")
class TestWithRealTimeline(unittest.TestCase):
    """用真 timeline.json 验证帧号语义。"""

    @classmethod
    def setUpClass(cls):
        cls.tl = Timeline(TL_PATH)

    def test_basic_fields(self):
        self.assertEqual(self.tl.fps, 30)
        self.assertEqual(self.tl.total_frames, 3962)
        self.assertEqual(self.tl.lang, "zh")
        self.assertGreater(len(self.tl.all("sentence")), 10)
        # 每句至少一个字幕块
        for s in self.tl.all("sentence"):
            self.assertTrue(any(e.sentence == s.id for e in self.tl.all("sub")),
                            f"{s.id} 没有字幕块")

    def test_sentence_and_sub_frames_are_within(self):
        """sub 的区间必须落在所属 sentence 的区间内（core 的保证）。"""
        for s in self.tl.all("sentence"):
            for sb in self.tl.all("sub"):
                if sb.sentence != s.id:
                    continue
                self.assertGreaterEqual(sb.frame, s.frame, f"{sb.id} 起始早于 {s.id}")
                self.assertLessEqual(max(sb.end, sb.frame), max(s.end, s.frame),
                                     f"{sb.id} 结束晚于 {s.id}")

    def test_frame_of_round_trip(self):
        """find(id).frame == frame_of(id)，且 range 是闭区间。"""
        for e in self.tl.all("sentence"):
            self.assertEqual(self.tl.frame_of(e.id), e.frame)
            a, b = self.tl.range(e.id)
            self.assertEqual(a, e.frame)
            self.assertEqual(b, max(e.end, e.frame))
            self.assertEqual(self.tl.dur(e.id), b - a + 1)

    def test_next_event_monotonic(self):
        """next_event 单调不减，且永远 > 输入帧（除非到片尾）。"""
        prev = 0
        for f in range(1, self.tl.total_frames, 97):
            n = self.tl.next_event(f)
            self.assertGreater(n, f)
            self.assertGreaterEqual(n, prev)
            prev = n
        # 片尾附近：next_event 收敛到 total_frames
        self.assertEqual(self.tl.next_event(self.tl.total_frames - 1),
                         self.tl.total_frames)

    def test_at_returns_sub_within_sentence(self):
        """at(frame) 在句子区间内应返回 sub（更细的事件优先）。"""
        s = self.tl.all("sentence")[0]
        e = self.tl.at(s.frame)
        self.assertIsNotNone(e)
        self.assertIn(e.kind, ("sub", "sentence"))
        # 章节卡起始帧：应能识别为 chapter
        c = self.tl.all("chapter")[0]
        self.assertEqual(self.tl.chapter_at(c.frame), c.text)

    def test_subtitle_at(self):
        """任意有字幕的帧，subtitle_at 返回非空；无声帧返回 ''。"""
        checked = 0
        for sb in self.tl.all("sub"):
            mid = (sb.frame + max(sb.end, sb.frame)) // 2
            self.assertEqual(self.tl.subtitle_at(mid), sb.text,
                             f"f{mid} 字幕应为 {sb.text!r}")
            checked += 1
            if checked >= 10:
                break
        self.assertEqual(self.tl.subtitle_at(1), "")   # 片头 lead 无字幕

    def test_seconds_round_trip(self):
        self.assertAlmostEqual(self.tl.to_seconds(self.tl.to_frame(3.5)), 3.5, places=3)
        self.assertEqual(self.tl.to_frame(1.0), 30)
        self.assertAlmostEqual(self.tl.sec(1, 30), 1.0, places=6)

    def test_keyframes_sorted_unique(self):
        ks = self.tl.keyframes(["S01", "S02", "S01"])
        self.assertEqual(ks, sorted(set(ks)))

    def test_scene_span_covers(self):
        a, b = self.tl.scene_span(["S01", "S02", "S03"])
        self.assertLessEqual(a, self.tl.frame_of("S01"))
        self.assertGreaterEqual(b, self.tl.end_of("S03"))


class TestWithSyntheticTimeline(unittest.TestCase):
    """自造最小 timeline，验证边界（空 chapters / 无 subs / 帧号不连续）。"""

    def _write(self, obj) -> str:
        fd, path = tempfile.mkstemp(suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json_dump = __import__("json").dump
            json_dump(obj, f)
        return path

    def test_minimal(self):
        p = self._write({
            "fps": 30, "total_frames": 100, "lang": "en", "engine": "edge",
            "chapters": [], "sentences": [
                {"id": "S01", "chapter": 1, "from": 5, "to": 24, "text": "a b",
                 "para": False, "subs": [{"from": 5, "to": 14, "text": "a"},
                                         {"from": 15, "to": 24, "text": "b"}]},
            ],
        })
        tl = Timeline(p)
        os.unlink(p)
        self.assertEqual(tl.total_frames, 100)
        self.assertEqual(tl.frame_of("S01.c2"), 15)
        self.assertEqual(tl.subtitle_at(10), "a")
        self.assertEqual(tl.subtitle_at(20), "b")
        self.assertEqual(tl.subtitle_at(1), "")
        # 无 chapters 时 chapter_at 恒 ''
        self.assertEqual(tl.chapter_at(10), "")
        # next_event 到片尾收敛
        self.assertEqual(tl.next_event(30), 100)

    def test_missing_file_raises(self):
        with self.assertRaises(TimelineError):
            Timeline("/nonexistent/timeline.json")

    def test_missing_ident_raises(self):
        p = self._write({"fps": 30, "total_frames": 10, "chapters": [],
                         "sentences": [{"id": "S01", "chapter": 1, "from": 2,
                                        "to": 5, "text": "x", "para": False,
                                        "subs": [{"from": 2, "to": 5, "text": "x"}]}]})
        tl = Timeline(p)
        os.unlink(p)
        self.assertEqual(tl.frame_of("S99", default=42), 42)
        with self.assertRaises(TimelineError):
            tl.frame_of("S99")
        with self.assertRaises(TimelineError):
            tl.dur("S99")


if __name__ == "__main__":
    unittest.main(verbosity=2)
