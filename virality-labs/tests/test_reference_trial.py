"""Pure, local metadata trials and deterministic NEURASCOPE replay checks."""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
from statistics import median

import numpy as np
import pytest

from lab import audit, benchmark, live, model, reference_trial, simulation


def post(topic="Skincare", **overrides):
    # A mock target keeps the tests independent of any user's live draw.
    row = dict(platform="tiktok", platform_id="1234567890101234567", creator="test_creator",
               topic=topic, published_at="2026-11-18T08:00:00Z", duration=37.,
               thumbnail="https://social-catalog-static.oriane.xyz/thumb.jpg",
               views=300, likes=107, shares=6, followers=800, comments=1,
               transcript="Partial transcript", ocr=["Partial frame"], word_count=23)
    return dict(status="saved", retrieved_at="2026-12-12T09:30:00Z",
                record=row | overrides, baseline={"observed_rate":.38, "median_views":42})


def trial(asset, n=1000):
    events = []
    run = dict(id="run", asset_id=asset["id"], status="complete", population=n, seed=42)
    for packet in simulation.simulate(asset, 42, n, simulation_id=run["id"], trace=events.append):
        if packet["type"] == "complete":
            run["result"] = packet["result"]
    return run, events


def test_real_study_rates_fit_per_creator_and_private_ids_stay_private():
    item = post()
    original = deepcopy(item)
    asset = reference_trial.build_asset(item, "trial")
    assert item == original
    assert asset["reference_only"] and not asset["sample"]
    assert asset["parent_id"] is None and asset["edit"] is None
    assert asset["features"]["keyframes"] == [{"time":0, "url":item["record"]["thumbnail"]}]
    info = asset["reference_trial"]
    assert info["scope"] == "duration" and (info["lower"], info["upper"]) == (34, 40)
    groups = defaultdict(list)
    payload = json.dumps(asset, allow_nan=False)
    for p in benchmark.rows():
        if p["topic"] == "Skincare" and p["views"] >= 100 and 34 <= p["duration"] <= 40:
            groups[p["creator"]].append((p["likes"]+p["comments"]+p["shares"])/p["views"])
            assert p["creator"] not in payload and p["id"] not in payload
    actual = median(median(v) for v in groups.values())
    assert info["reference_count"] == sum(map(len, groups.values()))
    assert info["creator_count"] == len(groups)
    assert asset["prior"]["empirical_rate"] == pytest.approx(actual)
    assert info["prior_rate"] == pytest.approx(
        model.BASE_RATE + len(groups)/(len(groups)+8)*(min(actual,.25)-model.BASE_RATE))
    assert asset["prior"] == model.benchmark(asset)


def test_target_outcomes_never_enter_simulation_or_agent_inspection():
    target = post()
    changed = deepcopy(target)
    changed["record"].update(views=50_000_000, likes=1, shares=2, followers=3, comments=4,
                             interactions=7, engagement_rate=.99, share_rate=.88, comment_sentiment=1,
                             transcript="Any different excerpt", caption="New caption", ocr=["A", "B"])
    changed["baseline"] = {"observed_rate":.97, "delta_pp":98., "quartiles":[.9]*3}
    a = reference_trial.build_asset(target, "trial")
    b = reference_trial.build_asset(changed, "trial")
    assert a == b
    # The server keeps the original post for display alongside the simulation.
    # Even when attached here its public metrics are outside both model inputs.
    a["source_post"], b["source_post"] = target, changed
    run, events = trial(a)
    other, trace = trial(b)
    assert events == trace and run["result"]["model"] == other["result"]["model"] == a["prior"]
    e = events[0]
    person = audit.inspect_agent(b, run, e["agent_id"])
    actual = person["ticks"][e["tick"]-1]
    assert actual["action"] == e["action"]
    assert round(actual["p_watch"], 6) == e["p_watch"]
    assert len(person["ticks"]) == simulation.TICKS
    for c in person["contributions"]:
        if c["label"] in a["reference_trial"]["neutral"]:
            assert c["watch_pp"] == c["affinity_pp"] == 0
    json.dumps(person, allow_nan=False)


def test_text_count_before_excerpt_limits_and_neutral_legacy_metadata():
    raw = dict(id="cnt_test", format="video", platform="tiktok", platformId="1234567890101234567",
               profileHandle="test_creator", publishedAt="2026-12-01T00:00:00Z",
               media=[dict(type="video", duration=60, transcript="example "*80+"unretained",
                           onScreenText=["same text","same  text"]+[f"screen{i}" for i in range(15)])])
    row = live.Search.decode_content(raw, "full")
    assert row["word_count"] == 81+2+15
    assert len(row["transcript"]) <= 340 and len(row["ocr"]) == 12
    assert "unretained" not in json.dumps(row)
    row["topic"] = "Beverages"
    target = {"record":row}
    asset = reference_trial.build_asset(target, "trial")
    vector = model.creative_vector(asset["features"])
    assert not vector[:4].any()
    assert vector[4] == pytest.approx(98/180 - .5)
    assert vector[5] == pytest.approx(np.log(20/60)/3)
    del row["word_count"]
    old = reference_trial.build_asset(target, "trial")
    assert old["reference_trial"]["word_count"] is None
    assert "Text density" in old["reference_trial"]["neutral"]
    assert model.creative_vector(old["features"])[4] == 0
    assert model.creative_vector(dict(duration=10, transcript="one two", ocr="three"))[4] == pytest.approx(-.4)


def test_only_earlier_same_topic_posts_from_other_handles_can_contribute(monkeypatch):
    target = post(creator="@EXAMPLE")
    recorded = [deepcopy(p) for p in benchmark.rows() if p["views"] >= 100
                and p["topic"] == "Skincare" and 34 <= p["duration"] <= 40][:15]
    assert len(recorded) == 15
    recorded[0]["creator"] = sha256(b"account/example").hexdigest()
    recorded[1]["creator"] = sha256(b"account/@example").hexdigest()
    recorded[2]["id"] = sha256(b"video/1234567890101234567").hexdigest()
    recorded[3]["published_at"] = "2026-12-01T12:00:00Z"
    recorded[4]["topic"] = "Beverages"
    monkeypatch.setattr(benchmark, "rows", lambda: recorded)
    asset = reference_trial.build_asset(target, "trial")
    assert asset["reference_trial"]["reference_count"] == 10
    assert [r["views"] for r in asset["evidence"]["records"]] == [r["views"] for r in recorded[5:]]
    recorded.pop()
    with pytest.raises(ValueError, match="Too few"):
        reference_trial.build_asset(target, "trial")


def test_sparse_band_widens_only_duration_and_skips_unsafe_thumbnail():
    item = post("Beverages", duration=1600, thumbnail="https://host.invalid/upload?signature=secret")
    asset = reference_trial.build_asset(item, "trial")
    info = asset["reference_trial"]
    assert info["scope"] == "topic" and info["lower"] is None and info["upper"] is None
    assert info["periods"] == ["2026-08", "2026-10"]
    assert not asset["features"]["keyframes"] and "signature" not in json.dumps(asset)
    assert all(r["topic"] == "Beverages" for r in asset["evidence"]["records"])


@pytest.mark.parametrize("patch", [
    dict(duration=0), dict(duration=False), dict(duration=float("nan")), dict(creator=""),
    dict(topic="Unknown"), dict(platform="youtube"), dict(platform_id="/unsafe/path"),
    dict(published_at=None), dict(published_at="2026-07-01"),
])
def test_invalid_or_unsupported_post_fails_closed(patch):
    with pytest.raises(ValueError):
        reference_trial.build_asset(post(**patch), "trial")


def test_bundled_reference_examples_match_a_real_inspection():
    path = Path(__file__).resolve().parents[1]/"data"/"oriane_examples.json"
    examples = json.loads(path.read_text())
    assert examples
    for i, example in enumerate(examples):
        asset = reference_trial.build_asset(example, f"example-{i}")
        actor = asset["reference_trial"]
        raw = example["record"]
        assert actor["word_count"] == raw.get("word_count")
        assert actor["url"] == raw["url"] and actor["duration"] == raw["duration"]
        assert model.creative_vector(asset["features"])[:4].tolist() == [0]*4
        run, events = trial(asset)
        event = events[0]
        viewer = audit.inspect_agent(asset, run, event["agent_id"])
        observed = viewer["ticks"][event["tick"]-1]
        assert observed["action"] == event["action"]
        assert round(observed["p_watch"], 6) == event["p_watch"]
