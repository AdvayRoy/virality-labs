"""Direct offline comparisons against the completed study and the decision engine."""
import csv
import json
from copy import deepcopy
from pathlib import Path
from statistics import mean

import pytest

from lab.decision import decide
from lab.sensitivity import check_pair

ROOT = Path(__file__).resolve().parents[1]


def assets():
    a, b = json.loads((ROOT / "research/inputs.json").read_text())
    b.update(parent_id=a["id"], edit={"simulation_id": "simulation"})
    run = dict(id="simulation", asset_id=a["id"], status="complete", population=10_000, seed=42)
    return a, b, run


def test_matches_all_four_locked_study_settings_without_side_effects():
    a, b, run = assets()
    before = deepcopy((a, b, run))
    study = json.loads((ROOT / "research/stress/summary.json").read_text())
    reference = {s["id"]: s for s in study["cases"]}
    with (ROOT / "research/stress/pairs.csv").open(newline="") as f:
        raw = list(csv.DictReader(f))
    report = check_pair(a, b, run)
    assert before == (a, b, run)
    json.dumps(report, allow_nan=False)
    assert report["population"] == study["population"]
    assert report["seeds"] == study["seeds"]
    assert not report["extraction_warning"]
    assert [s["id"] for s in report["cases"]] == [
        "baseline", "no_opening", "no_social", "reverse_opening"]
    for row in report["cases"]:
        ref = reference[row["id"]]
        for field, key in [("original", "a_rate"), ("revised", "b_rate"), ("delta_pp", "delta_pp")]:
            assert round(row[field], 6) == ref[key]
        assert row["pairs"] == [[int(r["seed"]), float(r["a_rate"]), float(r["b_rate"])]
                                for r in raw if r["case"] == row["id"]]
        assert mean((y - x) * 100 for _, x, y in row["pairs"]) == pytest.approx(row["delta_pp"])
        assert row["engagement_pp"] == row["delta_pp"]
        assert round(row["watch_pp"], 6) == ref["watch_pp"]
        assert round(row["share_pp"], 6) == ref["share_pp"]
        assert (row["wins"], row["ties"]) == (ref["wins"], ref["ties"])
        assert row["wins"] + row["ties"] + row["losses"] == report["seeds"]


@pytest.mark.parametrize("objective", ["retention", "shares"])
def test_symmetric_openings_and_seed_wrap_match_decision(objective):
    a, b, run = assets()
    run.update(population=300, seed=2**53 - 2)
    for asset, hook in [(a, .25), (b, .75)]:
        asset["context"]["objective"] = objective
        asset["features"] = dict(hook=hook, extractors=dict(ocr="ok", speech="ok"))
    b["features"]["extractors"]["ocr"] = "failed"
    expected = decide(a, b, run)
    report = check_pair(a, b, run)
    assert report["extraction_warning"] == expected["extraction_warning"] is True
    assert report["metric"] == expected["metric"]
    default, neutral, no_peers, reversed_ = report["cases"]
    target = "watch_pp" if objective == "retention" else "share_pp"
    assert all(case[target] == case["delta_pp"] for case in report["cases"])
    for field in ("original", "revised", "delta_pp", "wins", "pairs"):
        assert default[field] == expected[field]
    assert neutral["delta_pp"] == 0 and neutral["ties"] == report["seeds"]
    assert reversed_["original"] == default["revised"]
    assert reversed_["revised"] == default["original"]
    # Disabling delivery must leave the share action available.
    assert no_peers["original"] > 0 and no_peers["revised"] > 0


@pytest.mark.parametrize("target,field,value", [
    ("b", "parent_id", "different"),
    ("b", "context", {"objective": "retention"}),
    ("b", "evidence", {"records": []}),
    ("run", "id", "different"),
    ("run", "asset_id", "different"),
    ("run", "status", "running"),
    ("run", "seed", -1),
    ("run", "seed", True),
    ("run", "population", 100_001),
    ("run", "result", {"exposures": 0}),
])
def test_rejects_unmatched_or_invalid_inputs(target, field, value):
    a, b, run = assets()
    (b if target == "b" else run)[field] = value
    with pytest.raises(ValueError):
        check_pair(a, b, run)


def test_target_confirmation_excludes_screening_seeds():
    a,b,run=assets()
    run["population"]=500
    run["seed"]=2**53-2
    b["edit"]["audience_test"]=dict(audience="Fast scrollers",goal="watch",seed=run["seed"],seeds=5)
    report=check_pair(a,b,run)
    for case in report["cases"]:
        t=case["target"]
        assert t["metric"]=="watch rate"
        assert t["seeds"]==25
        assert [r[0] for r in t["pairs"]]==list(range(3,28))
        assert t["delta_pp"]==pytest.approx(mean((y-x)*100 for _,x,y in t["pairs"]))
