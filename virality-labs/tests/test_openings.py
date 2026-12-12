"""Local paired audition checks. The only media fixture is the supplied SOL film."""
from copy import deepcopy
from hashlib import sha256
import json
from statistics import mean
from shutil import which

import numpy as np
import pytest

from lab import editing, media, openings, simulation


def _rate(r):
    return r["watches"]/r["exposures"]


def _run(asset, seed, pop):
    return list(simulation.simulate(asset, seed, pop, emit_agents=False))[-1]["result"]


@pytest.mark.skipif(not which("ffmpeg") or not which("ffprobe"), reason="Local codecs unavailable")
def test_sol_windows_match_media_and_replay_only_the_hook(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "STORE", tmp_path)
    uid = "f"*32
    path = tmp_path/uid/"video.mp4"
    path.parent.mkdir()
    meta = media.normalize(media.ROOT/"data/SOL.mp4", path)
    features = json.loads((media.ROOT/"data/demo/original/features.json").read_text())["features"]
    # Independently apply media.analyze's formula to the full normalized tracks.
    _, _, contrast, motion, power, *_ = media.descriptors(path, meta)

    def expected(i):
        band = slice(i, i+2*media.RATE)
        m = motion[band].copy()
        m[0] = 0.
        return round(float(.55*m.mean()+.25*min(1, 3.5*contrast[band].mean())+.20*power[band].mean()), 4)

    features["hook"] = expected(0)
    asset = dict(id=uid, features=features, context={"objective": "retention"}, evidence={},
                 sha256=sha256(path.read_bytes()).hexdigest(),
                 recommendations=editing.recommend(features, {}, {}))
    seed, pop = 2**53-2, 500
    run = dict(asset_id=uid, status="complete", seed=seed, population=pop,
               result=_run(asset, seed, pop))
    before = deepcopy((asset, run))
    result = openings.audition(asset, run)
    assert (asset, run) == before
    json.dumps(result, allow_nan=False)
    assert result["population"] == pop and result["seeds"] == 5
    assert result["labels"] == list(simulation.SEGMENTS)
    starts = [r["start"] for r in result["candidates"]]
    assert starts[:2] == [0., 1.667]
    assert len(set(starts)) == len(starts) <= 5 and max(starts) <= 5
    seeds = [(seed+i) % 2**53 for i in range(result["seeds"])]
    base = [_run(asset, s, pop) for s in seeds]
    for row in result["candidates"]:
        hook = expected(round(row["start"]*media.RATE))
        assert row["hook"] == hook
        other = {**asset, "features": {**features, "hook": hook}}
        trials = [_run(other, s, pop) for s in seeds]
        assert row["watch_rate"] == mean(map(_rate, trials))
        assert row["delta_pp"] == pytest.approx(100*(mean(map(_rate, trials))-mean(map(_rate, base))))
        assert row["wins"] == sum(_rate(b) > _rate(a) for a, b in zip(base, trials))
        for j, value in enumerate(row["segment_pp"]):
            assert value == pytest.approx(100*mean(_rate(b["segments"][j])-_rate(a["segments"][j])
                                                   for a, b in zip(base, trials)))
    path.write_bytes(b"changed")
    with pytest.raises(media.MediaError, match="changed"):
        openings.audition(asset, run)


def test_short_and_silent_windows_do_not_inherit_cut_motion(monkeypatch):
    def synthetic(_, has_audio):
        assert not has_audio
        motion = np.zeros(13)
        motion[1] = 1.
        return motion, np.zeros(13), np.zeros(13)

    monkeypatch.setattr(openings, "_series", synthetic)
    f = dict(has_audio=False, duration=2.167, hook=round(.55/12, 4))
    assert openings._windows(None, f) == [f["hook"], 0.]
    assert openings._windows(None, {**f, "duration": 2}) == [f["hook"]]
    with pytest.raises(media.MediaError, match="measurement changed"):
        openings._windows(None, {**f, "hook": 1.})


def test_flat_windows_return_ties_and_reject_changed_population(tmp_path, monkeypatch):
    uid = "a"*32
    monkeypatch.setattr(media, "STORE", tmp_path)
    (tmp_path/uid).mkdir()
    (tmp_path/uid/"video.mp4").write_bytes(b"fixture")
    monkeypatch.setattr(openings, "_windows", lambda *args: [.3]*31)
    asset = dict(id=uid, sha256=sha256(b"fixture").hexdigest(), features={"hook": .3, "duration": 50})
    run = dict(asset_id=uid, status="complete", population=300, seed=4)
    candidates = openings.audition(asset, run)["candidates"]
    assert len(candidates) > 1
    assert all(c["delta_pp"] == 0 and c["wins"] == 0 and c["segment_pp"] == [0]*5 for c in candidates)
    for patch in (dict(status="running"), dict(asset_id="other"), dict(seed=True),
                  dict(population=-1), dict(result={"population_hash":"wrong"})):
        with pytest.raises(media.MediaError):
            openings.audition(asset, {**run, **patch})
