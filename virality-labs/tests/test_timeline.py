"""Ordered timeline tests, including locally generated test signals and real MP4s."""
import copy
import hashlib
import json
import shutil

import numpy as np
import pytest

from lab import media, timeline


def clip(a, b, rate=1):
    return dict(start=a, end=b, speed=rate)


def asset(seconds=6):
    return dict(features=dict(duration=seconds, has_audio=True,
        scenes=[0., 2., 4.], timeline=[
            dict(time=i/6, motion=[.05,.80,.25][min(i//12,2)]) for i in range(int(seconds*6))]))


def test_interval_order_speed_and_no_mutation():
    segments = [clip(4,6,2), clip(0,1,.5), clip(0,1,1.25), clip(1,4,1.5)]
    original = copy.deepcopy(segments)
    spec = timeline.validate(asset(), segments)
    assert segments == original == spec["segments"]
    assert spec["duration"] == 5.8 and spec["source_duration"] == 6
    assert len(spec["changes"]) == len(segments)
    assert json.loads(json.dumps(spec, allow_nan=False)) == spec
    segments[0]["start"] = 999
    assert spec["segments"] == original


@pytest.mark.parametrize("intervals", [
    [], None, [None], [clip(0,1)]*33, [dict(start=0,end=1)], [dict(**clip(0,6),path="name")],
    [clip(0,.99)], [clip(1,1.09),clip(2,4)], [clip(-.2,3)], [clip(1,6.01)], [clip(4,4)],
    [clip(4,3)], [clip(0,6,.75)], [clip(0,4,"1")], [clip(False,4)], [clip(0,4,True)],
    [clip(float("nan"),4)], [clip(0,float("inf"))], [clip(0,6,.5)]*11,
])
def test_invalid_timeline_rejected(intervals):
    with pytest.raises(ValueError):
        timeline.validate(asset(), intervals)


def test_limits():
    assert timeline.validate(asset(), [clip(0,2,2)])["duration"] == 1
    assert timeline.validate(asset(120), [clip(0,60,.5)])["duration"] == 120
    assert timeline.validate(asset(), [clip(2,2.1)]*32)["duration"] == 3.2
    with pytest.raises(ValueError):
        timeline.validate(dict(asset(), reference_only=True), [clip(0,1)])
    with pytest.raises(ValueError):
        timeline.propose(asset(), "unknown")
    with pytest.raises(ValueError):
        timeline.propose(dict(features={"duration":6}), "fast")


def test_motion_and_cuts_drive_undoable_proposals():
    a = asset()
    unchanged = copy.deepcopy(a)
    assert timeline.propose(a,"tighten")["segments"] == [clip(2,6)]
    assert timeline.propose(a,"fast")["segments"] == [clip(0,2,1.25),clip(2,6)]
    highlight = timeline.propose(a,"highlight")
    assert highlight["segments"] == [clip(2,4),clip(0,2),clip(4,6)]
    assert "0.800" in highlight["rationale"]
    assert a == unchanged
    for mode in ("tighten","fast","highlight"):
        very_short = timeline.propose(asset(1), mode)
        assert very_short["segments"] == [clip(0,1)]


tools = pytest.mark.skipif(not all(shutil.which(x) for x in ("ffmpeg","ffprobe")),
                           reason="Requires local ffmpeg and ffprobe")


@tools
def test_real_render_video_order_audio_pitch_and_checksums(tmp_path):
    src, dst = tmp_path/"source.mp4",tmp_path/"edited.mp4"
    # Red + 440 Hz then blue + 880 Hz. Reorder, slow and repeat a source range.
    media.execute(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                   "color=red:size=64x64:rate=30:d=1[r];color=blue:size=64x64:rate=30:d=1[b];"
                   "[r][b]concat=n=2:v=1:a=0[out0]",
                   "-f","lavfi","-i","sine=frequency=440:sample_rate=48000:d=1[l];"
                   "sine=frequency=880:sample_rate=48000:d=1[h];[l][h]concat=n=2:v=0:a=1[out0]",
                   "-c:v","libx264","-c:a","aac","-pix_fmt","yuv420p",str(src)])
    initial = hashlib.sha256(src.read_bytes()).hexdigest()
    segments = [clip(1,2,2), clip(0,.5,.5), clip(1,2,1.25)]
    result = timeline.render(src, dst, {"segments":segments})
    assert result["source_sha256"] == initial == hashlib.sha256(src.read_bytes()).hexdigest()
    assert result["output_sha256"] == hashlib.sha256(dst.read_bytes()).hexdigest()
    assert result["has_audio"] and result["rendered_duration"] == pytest.approx(2.3,abs=.005)
    assert result["segments"] == segments and result["fps"] == 30
    frames = np.frombuffer(media.execute([*media.decode(dst),"-an","-vf","scale=1:1",
                           "-pix_fmt","rgb24","-f","rawvideo","-"]), dtype=np.uint8).reshape(-1,3)
    assert len(frames) == 69
    assert np.all(frames[:15,2] > 190) and np.all(frames[15:45,0] > 190) and np.all(frames[45:,2] > 190)
    samples = np.frombuffer(media.execute([*media.decode(dst),"-vn","-ac","1","-ar","16000",
                            "-f","s16le","-"]), dtype="<i2")
    assert abs(len(samples)/16000-2.3) < .04
    for start, hz in [(.1,880),(.7,440),(1.7,880)]:
        sample = samples[round(start*16000):round(start*16000)+4000]
        peak = np.argmax(np.abs(np.fft.rfft(sample))) * 4
        assert abs(peak - hz) < 10
    assert set(tmp_path.iterdir()) == {src,dst}
    for existing in (src,dst):
        with pytest.raises(ValueError):
            timeline.render(src,existing,{"segments":segments})


@tools
def test_silent_source_fractional_cuts_and_one_second_boundary(tmp_path):
    src, dst = tmp_path/"source.mp4",tmp_path/"edited.mp4"
    media.execute(["ffmpeg","-nostdin","-v","error","-f","lavfi","-i",
                   "testsrc2=size=64x64:rate=24:d=3","-an","-c:v","libx264",str(src)])
    segments = [clip(.125,.375,.5),clip(1.125,1.875,1.5)]
    result = timeline.render(src,dst,{"segments":segments})
    assert result["rendered_duration"] == 1 and result["has_audio"] is False


@tools
def test_failed_render_preserves_original_and_cleans_parts(tmp_path, monkeypatch):
    src, dst = tmp_path/"source.mp4",tmp_path/"edited.mp4"
    src.write_bytes(b"fixture")
    monkeypatch.setattr(media,"probe",lambda _:dict(codec="h264",duration=2,has_audio=False))
    def fail(*args):
        args[1].write_bytes(b"partial")
        raise media.MediaError("failure")
    monkeypatch.setattr(timeline,"_part",fail)
    with pytest.raises(media.MediaError):
        timeline.render(src, dst, {"segments":[clip(0,1)]})
    assert src.read_bytes() == b"fixture" and list(tmp_path.iterdir()) == [src]
