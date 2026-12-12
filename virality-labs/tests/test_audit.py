"""Exact viewer replay, including ticks that produced no exposure."""
from collections import defaultdict
from copy import deepcopy
import json
from pathlib import Path

import numpy as np
import pytest

from lab.audit import inspect_agent
from lab.model import Audience, creative_vector
from lab.simulation import ACTIONS, TICKS, _graph, simulate


def _run(asset, population=1000, **settings):
    history = defaultdict(list)
    run = dict(id="sim", asset_id=asset["id"], seed=42, population=population, status="complete")
    for packet in simulate(asset, 42, population, simulation_id=run["id"],
                           trace=lambda e: history[e["agent_id"]].append(e), **settings):
        if packet["type"] == "complete":
            run["result"] = packet["result"]
    return run, history


def test_unseen_viewer_8442_on_frozen_source():
    source = Path(__file__).resolve().parents[1] / "research" / "inputs.json"
    a = json.loads(source.read_text())[0]
    run, history = _run(a, population=10_000)
    result = inspect_agent(a, run, 8442)
    assert not history[8442] and result["exposures"] == 0
    assert all(r["reason"] == "miss" and r["action"] is r["source"] is r["p_watch"] is None
               and r["feed_draw"] >= r["p_feed"] for r in result["ticks"])
    closest = min(result["ticks"], key=lambda row: row["feed_draw"] - row["p_feed"])
    assert result["closest_tick"] == closest["tick"] == 13
    assert round(100 * closest["feed_draw"], 3) == 9.937
    assert round(100 * closest["p_feed"], 3) == 6.939
    assert "tick 13" in result["summary"]
    partial = inspect_agent(a, run, 8442, through=11)
    assert partial["ticks"] == result["ticks"][:11]
    assert partial["closest_tick"] <= 11 and "tick 13" not in partial["summary"]
    json.dumps(result, allow_nan=False)


def test_all_actions_draws_and_exact_trace_agreement():
    asset = dict(id="revision", features=dict(duration=13, hook=.82, motion=.6))
    run, history = _run(asset, feed_scale=1.6, share_scale=2, social_scale=1.3)
    saved = deepcopy((asset, run))
    chosen = {next(i for i, events in history.items() if any(e["action"] == a for e in events))
              for a in ACTIONS}
    chosen.add(next(i for i, events in history.items() if any(e["source"] >= 0 for e in events)))
    chosen.add(next(i for i, events in history.items() if len(events) == 3 and events[-1]["tick"] < TICKS))

    # Independently draw the published common random numbers, including the
    # unused attention and action uniforms for inactive viewers.
    n = run["population"]
    rng = np.random.default_rng(run["seed"])
    groups, peers = _graph(rng, n)
    people = Audience.sample(rng, groups, creative_vector(asset["features"]))
    rng.random(peers.shape)
    draws = rng.random((TICKS, 3, n))

    reasons = set()
    for i in chosen:
        result = inspect_agent(asset, run, i)
        assert len(result["ticks"]) == TICKS
        assert result["exposures"] == len(history[i])
        assert result["affinity"] == people.affinity[i]
        assert result["activity"] == people.activity[i]
        assert result["interest"] == people.interest[i]
        assert result["sharing"] == people.sharing[i]
        seen = 0
        for t, row in enumerate(result["ticks"]):
            reasons.add(row["reason"])
            assert [row["feed_draw"], row["attention_draw"], row["action_draw"]] == draws[t, :, i].tolist()
            assert row["previous"] == seen
            if row["action"] is None:
                assert row["reason"] == ("cap" if seen == 3 else "miss")
                assert row["p_watch"] is None and row["source"] is None
                continue
            event = history[i][seen]
            seen += 1
            for name in ("tick", "action", "previous_action", "exposures", "source", "hop"):
                assert row[name] == event[name]
            for name in ("memory", "memory_before", "p_watch", "p_feed", "p_like", "p_save", "p_comment", "p_share"):
                assert round(row[name], 6) == event[name]
            if event["source"] == -1:
                assert row["reason"] == "feed" and row["feed_draw"] < row["p_feed"]
            else:
                assert row["reason"] == "peer"
            if row["attention_draw"] >= row["p_watch"]:
                assert row["action"] == "skip"
            else:
                thresholds = np.cumsum([row["p_" + a] for a in ACTIONS[2:]])
                index = np.searchsorted(thresholds, row["action_draw"], side="right")
                assert row["action"] == (ACTIONS[index + 2] if index < 4 else "watch")
        assert seen == len(history[i])
    assert reasons == {"feed", "peer", "cap", "miss"}
    assert (asset, run) == saved


def test_opening_contribution_matches_neutral_first_impression():
    asset = dict(id="test", features=dict(hook=.83))
    neutral = dict(id="neutral", features=dict(hook=.5))
    run, history = _run(asset, feed_scale=3)
    base, baseline = _run(neutral, feed_scale=3)
    i = next(i for i in history if history[i][0]["tick"] == 1
             and baseline[i] and baseline[i][0]["tick"] == 1)
    actual = inspect_agent(asset, run, i, through=1)
    control = inspect_agent(neutral, base, i, through=1)
    opening = actual["contributions"][0]
    assert opening["label"] == "Opening"
    assert opening["affinity_pp"] == pytest.approx(100 * (actual["affinity"] - control["affinity"]))
    assert opening["watch_pp"] == pytest.approx(
        100 * (actual["ticks"][0]["p_watch"] - control["ticks"][0]["p_watch"]))
    assert all(c["watch_pp"] == c["affinity_pp"] == 0 for c in actual["contributions"][1:])


def test_invalid_or_stale_run_rejected():
    asset = dict(id="source", features=dict(hook=.77))
    run, _ = _run(asset)
    for i, through in ((-1, 1), (1000, 1), (True, 1), (5, 0), (1, 25)):
        with pytest.raises(ValueError):
            inspect_agent(asset, run, i, through=through)
    for wrong in (dict(run, status="running"), dict(run, asset_id="other"),
                  dict(run, result=dict(run["result"], population_hash="0" * 64))):
        with pytest.raises(ValueError):
            inspect_agent(asset, wrong, 0)
