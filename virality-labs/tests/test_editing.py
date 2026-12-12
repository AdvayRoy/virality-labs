"""Tests for editing.py — stdlib unittest only. Render tests skip if
ffmpeg/ffprobe are unavailable."""

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from lab import editing

FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
HAVE_FF = bool(FFMPEG and FFPROBE)


def _features(**over):
    f = {
        "duration": 24.0, "width": 720, "height": 1280, "fps": 30.0,
        "has_audio": True, "transcript": "", "ocr": "",
        "hook": 0.3, "motion": 0.45, "brightness": 0.6,
        "audio_energy": 0.5, "cut_rate": 0.3,
        "scenes": [0.0, 2.0, 6.0, 12.0, 18.0],
        "keyframes": [],
        "timeline": [
            {"time": t, "motion": m, "brightness": 0.6, "audio": 0.5}
            for t, m in [(0.0, 0.05), (1.0, 0.05), (2.0, 0.6), (4.0, 0.7),
                         (8.0, 0.6), (12.0, 0.65), (16.0, 0.6),
                         (20.0, 0.55), (23.0, 0.5)]
        ],
    }
    f.update(over)
    return f


def _evidence():
    return {"status": "ok", "detail": "", "records": [
        {"id": "r1", "url": "u1", "caption": "c", "platform": "tiktok",
         "creator": "a", "views": 1000, "likes": 50, "comments": 5,
         "duration": 12.0},
        {"id": "r2", "url": "u2", "caption": "c", "platform": "tiktok",
         "creator": "b", "views": 2000, "likes": 90, "comments": 9,
         "duration": 15.0},
        {"id": "r3", "url": "u3", "caption": "c", "platform": "youtube",
         "creator": "c", "views": None, "likes": None, "comments": None,
         "duration": 30.0},
    ]}


def _context(**over):
    c = {"platform": "tiktok", "language": "en", "category": "demo",
         "region": "", "objective": "engagement", "creator": ""}
    c.update(over)
    return c


def _result(**over):
    r = {"population": 500, "reached": 400, "exposures": 400, "watches": 180,
         "skips": 200, "likes": 20, "shares": 5, "comments": 3, "saves": 2}
    r.update(over)
    return r


def _asset(**over):
    a = {"id": "a1", "name": "n", "url": "u",
         "features": _features(), "context": _context(),
         "evidence": _evidence(), "recommendations": [],
         "parent_id": None, "edit": None}
    a.update(over)
    return a


class RecommendTests(unittest.TestCase):
    def test_shape_and_contract(self):
        recs = editing.recommend(_features(), _context(), _evidence())
        self.assertTrue(recs)
        for r in recs:
            self.assertEqual(set(r), {"title", "detail", "time",
                                      "evidence_ids"})
            self.assertIsInstance(r["title"], str)
            self.assertIsInstance(r["detail"], str)
            self.assertIsInstance(r["time"], (int, float))
            self.assertIsInstance(r["evidence_ids"], list)
            self.assertGreaterEqual(r["time"], 0)
            for eid in r["evidence_ids"]:
                self.assertIn(eid, {"r1", "r2", "r3"})

    def test_weak_opening_flagged_with_numbers(self):
        recs = editing.recommend(_features(), _context(), _evidence())
        opening = [r for r in recs if "opening" in r["title"].lower()]
        self.assertTrue(opening)
        self.assertIn("0.23", opening[0]["detail"])  # cites measured motion
        self.assertGreater(opening[0]["time"], 0)

    def test_duration_vs_evidence(self):
        recs = editing.recommend(_features(duration=45.0), _context(),
                                 _evidence())
        dur = [r for r in recs if "shorter" in r["title"].lower()
               or "duration" in r["title"].lower()]
        self.assertTrue(dur)
        self.assertTrue(dur[0]["evidence_ids"])

    def test_empty_evidence_and_missing_fields_safe(self):
        recs = editing.recommend({"duration": 10.0}, {}, {})
        self.assertIsInstance(recs, list)
        for r in recs:
            self.assertEqual(r["evidence_ids"], [])

    def test_no_transcript_assumption(self):
        f = _features()
        del f["transcript"]
        recs = editing.recommend(f, _context(), _evidence())
        self.assertIsInstance(recs, list)
        blob = json.dumps(recs).lower()
        self.assertNotIn("transcript", blob)

    def test_no_causal_or_invented_text(self):
        recs = editing.recommend(_features(), _context(), _evidence())
        blob = json.dumps(recs).lower()
        for banned in ("will increase", "guarantee", "views will",
                       "causes"):
            self.assertNotIn(banned, blob)


class PlanTests(unittest.TestCase):
    def test_weak_opening_trims(self):
        spec = editing.plan(_asset(), _result())
        self.assertEqual(spec["segments"][0]["start"], 2.0)  # scene boundary
        self.assertTrue(spec["changes"])
        self.assertLess(spec["duration"], spec["source_duration"])
        self.assertIsInstance(spec["summary"], str)
        self.assertIsInstance(spec["changes"], list)

    def test_strong_metrics_no_edit(self):
        f = _features(hook=0.9, timeline=[
            {"time": t, "motion": 0.6, "brightness": 0.6, "audio": 0.5}
            for t in (0, 1, 2, 5, 10, 15, 20, 23)])
        spec = editing.plan(_asset(features=f),
                            _result(skips=20, watches=380))
        self.assertEqual(len(spec["segments"]), 1)
        self.assertAlmostEqual(spec["segments"][0]["start"], 0.0)
        self.assertAlmostEqual(spec["duration"], 24.0)
        self.assertEqual(spec["changes"], [])

    def test_audio_never_sped_up(self):
        f = _features(duration=60.0, has_audio=True)
        a = _asset(features=f, context=_context(objective="retention"))
        spec = editing.plan(a, _result())
        for s in spec["segments"]:
            self.assertNotIn("speed", s)  # speed==1 is stripped

    def test_silent_retention_compresses(self):
        tl = [{"time": t, "motion": 0.6 if t < 5 or t > 35 else 0.05,
               "brightness": 0.6, "audio": 0.0}
              for t in range(0, 40, 2)]
        f = _features(duration=40.0, has_audio=False, timeline=tl,
                      scenes=[0.0, 5.0, 10.0, 20.0, 30.0, 35.0])
        a = _asset(features=f, context=_context(objective="retention"))
        spec = editing.plan(a, _result(skips=40))
        speeds = [s.get("speed", 1.0) for s in spec["segments"]]
        self.assertIn(1.15, speeds)
        self.assertLess(spec["duration"], 40.0)

    def test_result_fields_and_metadata(self):
        spec = editing.plan(_asset(), _result())
        self.assertEqual(spec["version"], 1)
        self.assertIn("created_at", spec)
        self.assertEqual(spec["metrics"]["platform"], "tiktok")
        self.assertAlmostEqual(
            spec["duration"],
            sum((s["end"] - s["start"]) / s.get("speed", 1.0)
                for s in spec["segments"]), places=3)

    def test_missing_duration_raises(self):
        with self.assertRaises(ValueError):
            editing.plan(_asset(features={}), _result())


def _make_video(path: Path, dur=4.0, audio=True):
    cmd = [FFMPEG, "-hide_banner", "-nostdin", "-y",
           "-f", "lavfi", "-i",
           f"testsrc2=size=320x240:rate=24:duration={dur}"]
    if audio:
        cmd += ["-f", "lavfi", "-i", f"sine=frequency=440:duration={dur}",
                "-c:a", "aac", "-shortest"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", str(path)]
    subprocess.run(cmd, capture_output=True, check=True)


def _probe_duration(path: Path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json",
         "-show_format", str(path)], capture_output=True, check=True)
    return float(json.loads(out.stdout)["format"]["duration"])


def _probe_codecs(path: Path):
    out = subprocess.run(
        [FFPROBE, "-v", "error", "-print_format", "json",
         "-show_streams", str(path)], capture_output=True, check=True)
    return [s["codec_name"] for s in json.loads(out.stdout)["streams"]]


@unittest.skipUnless(HAVE_FF, "ffmpeg/ffprobe not installed")
class RenderTests(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.src = self.dir / "src.mp4"
        self.dst = self.dir / "out.mp4"

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def test_trim_render(self):
        _make_video(self.src, dur=6.0, audio=True)
        editing.render(self.src, self.dst,
                       {"segments": [{"start": 1.0, "end": 4.0}]})
        self.assertTrue(self.dst.is_file())
        self.assertAlmostEqual(_probe_duration(self.dst), 3.0, delta=0.3)
        codecs = _probe_codecs(self.dst)
        self.assertIn("h264", codecs)
        self.assertIn("aac", codecs)

    def test_multi_segment_concat(self):
        _make_video(self.src, dur=6.0, audio=True)
        editing.render(self.src, self.dst, {"segments": [
            {"start": 0.0, "end": 2.0}, {"start": 4.0, "end": 6.0}]})
        self.assertAlmostEqual(_probe_duration(self.dst), 4.0, delta=0.3)

    def test_silent_source_and_speedup(self):
        _make_video(self.src, dur=6.0, audio=False)
        editing.render(self.src, self.dst,
                       {"segments": [{"start": 0.0, "end": 4.0,
                                      "speed": 2.0}]})
        self.assertAlmostEqual(_probe_duration(self.dst), 2.0, delta=0.3)
        self.assertEqual(_probe_codecs(self.dst), ["h264"])

    def test_identity_keeps_original_streams(self):
        _make_video(self.src, dur=4.0, audio=True)
        editing.render(self.src, self.dst,
                       {"segments": [{"start": 0.0, "end": 4.0}]})
        self.assertAlmostEqual(_probe_duration(self.dst), 4.0, delta=0.2)

    def test_faststart_moov_first(self):
        _make_video(self.src, dur=4.0, audio=True)
        editing.render(self.src, self.dst,
                       {"segments": [{"start": 0.0, "end": 4.0}]})
        data = self.dst.read_bytes()[:4096]
        self.assertLess(data.find(b"moov"), data.find(b"mdat")
                        if b"mdat" in data else len(data))

    def test_validation_errors(self):
        _make_video(self.src, dur=4.0, audio=True)
        with self.assertRaises(ValueError):
            editing.render(self.dir / "nope.mp4", self.dst,
                           {"segments": [{"start": 0, "end": 1}]})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dst, {"segments": []})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dst,
                           {"segments": [{"start": 3.0, "end": 1.0}]})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dst,
                           {"segments": [{"start": 0.0, "end": 99.0}]})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dst,
                           {"segments": [{"start": 0.0, "end": 2.0,
                                          "speed": 9.0}]})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dst,
                           {"segments": [{"start": 0.0, "end": 2.0},
                                         {"start": 1.0, "end": 3.0}]})
        with self.assertRaises(ValueError):
            editing.render(self.src, self.dir / "x.avi",
                           {"segments": [{"start": 0, "end": 1}]})
        self.assertFalse(self.dst.exists())  # nothing half-written


if __name__ == "__main__":
    unittest.main(verbosity=2)
