"""Behavior and integration tests. No requests or paid services."""
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pytest

import lab.simulation as engine
from lab.model import BASE_RATE, benchmark, creative_vector
from lab.simulation import ACTIONS, COUNTS, TICKS, simulate

SEED = 723
SAMPLE = {
    "id": "fixture", "features": {"duration": 20, "hook": 0.28, "motion": 0.26},
    "context": {"platform": "tiktok"}, "evidence": {"records": []},
}


def outcome(packets):
    result = packets[-1]["result"].copy()
    assert result.pop("runtime_ms") > 0
    return result


def test_complete_trace_conserves_counts_and_network_causality():
    trace = []
    population = 10000
    packets = list(simulate(SAMPLE, SEED, population, simulation_id="check", trace=trace.append))
    assert [p["type"] for p in packets] == ["init", *(["tick"] * TICKS), "complete"]
    json.dumps(packets, allow_nan=False)
    agents = packets[0]["agents"]
    assert len(agents) == population
    segment, neighbors = engine._graph(np.random.default_rng(SEED), population)
    for i, (group, affinity, peer, propensity) in enumerate(agents):
        assert group == segment[i] and 0 <= affinity <= 1
        assert i not in neighbors[i] and len(set(neighbors[i])) == 10
        assert peer == neighbors[i, 0] and propensity > 0
    result = outcome(packets)
    assert result["exposures"] == len(trace) == result["skips"] + result["watches"]
    assert 0 < result["reached"] <= population and result["exposures"] > result["reached"]
    assert result["reached"] == len({e["agent_id"] for e in trace})
    assert result["social"] == sum(e["source"] != -1 for e in trace) > 0
    assert sum(row["population"] for row in result["segments"]) == population
    counts = Counter(e["action"] for e in trace)
    for action in ("skip", "like", "save", "share", "comment"):
        assert counts[action] == result[action + "s"]
    for name in COUNTS:
        assert sum(row[name] for row in result["segments"]) == result[name]

    events, last, interactions = {}, {}, defaultdict(set)
    for row in trace:
        i, source, tick = row["agent_id"], row["source"], row["tick"]
        assert row["simulation_id"] == "check" and row["content_id"] == SAMPLE["id"]
        assert row["seed"] == SEED and row["action"] in ACTIONS
        assert row["exposures"] == last.get(i, {}).get("exposures", 0) + 1 <= 3
        assert row["previous_action"] == last.get(i, {}).get("action", "unseen")
        assert 0 <= row["p_watch"] <= 1 and 0 <= row["memory"] <= 1
        assert sum(row["p_" + a] for a in ACTIONS[2:]) <= .951
        assert (tick, i) not in events
        for prior in interactions[i]:
            assert row["p_" + prior] == 0
        if row["action"] in ACTIONS[2:]:
            assert row["action"] not in interactions[i]
            interactions[i].add(row["action"])
        if source != -1:
            ancestor = events[(tick - 1, source)]
            assert ancestor["action"] == "share" and i in neighbors[source]
            assert row["hop"] == ancestor["hop"] + 1
        else:
            assert row["hop"] == 0
        events[tick, i] = last[i] = row
    assert result["max_hops"] == max(e["hop"] for e in trace)
    updates = []
    for packet in packets[1:-1]:
        updates.extend(packet["updates"])
        assert len(updates) == packet["stats"]["exposures"]
        assert len(packet["events"]) <= 8
        for row in packet["events"]:
            assert events[packet["tick"], row["agent_id"]] == row
    assert updates == [[e["agent_id"], e["action"], e["source"]] for e in trace]


def test_reproducible_matched_population_but_creative_changes_behavior():
    first, second = [], []
    full = list(simulate(SAMPLE, SEED, 3000, trace=first.append))
    fast = list(simulate(SAMPLE, SEED, 3000, trace=second.append, emit_agents=False))
    assert first == second and outcome(full) == outcome(fast)
    assert fast[0]["agents"] == [] and all(not t["updates"] for t in fast[1:-1])
    changed = {**SAMPLE, "id": "revised", "features": {**SAMPLE["features"], "hook": .90}}
    edit = list(simulate(changed, SEED, 3000))
    assert outcome(edit)["population_hash"] == outcome(full)["population_hash"]
    assert [(g, p, s) for g, _, p, s in full[0]["agents"]] == [
        (g, p, s) for g, _, p, s in edit[0]["agents"]]
    assert outcome(edit)["watches"] > outcome(full)["watches"]
    other = list(simulate(SAMPLE, SEED + 1, 3000))
    assert outcome(other)["population_hash"] != outcome(full)["population_hash"]
    # Target popularity metadata cannot affect the model or dynamics.
    leaked = {**SAMPLE, "views": 100_000, "likes": 8000,
              "features": {**SAMPLE["features"], "views": 1e9, "likes": 1e8}}
    assert outcome(list(simulate(leaked, SEED, 3000))) == outcome(full)


def test_ablations_and_inactive_population():
    def run(**kwargs):
        return outcome(list(simulate(SAMPLE, SEED, 4000, **kwargs)))
    assert run(feed_scale=0)["exposures"] == 0
    disabled = run(share_scale=0)
    assert disabled["shares"] == disabled["social"] == 0
    no_network = run(social_scale=0)
    assert no_network["social"] == 0 and no_network["shares"] > 0
    assert run(share_scale=2)["shares"] > run()["shares"]


def test_report_model_reaches_actions_and_freezes_reference_context():
    data = Path(__file__).resolve().parents[1] / "data"
    records = [r for r in json.loads((data / "oriane.json").read_text())
               if r["platform"] == "tiktok" and r["topic"] == "Energy drinks"]
    reference = json.loads((data / "oriane_duration.json").read_text())["bands"][0]
    evidence = {"records": records, "status": "reports", "duration_reference": reference}
    original = {**SAMPLE, "evidence": evidence}
    summary = benchmark(original)
    assert 0 < summary["reference_count"] == len(records)
    assert 0 < summary["reference_weight"] <= .5
    observed = summary["empirical_rate"]
    first_stage = BASE_RATE + summary["reference_weight"] * (min(observed, .25) - BASE_RATE)
    assert summary["prior_rate"] == pytest.approx(
        first_stage * .5 + (reference["red_bull"] + reference["monster"]) * .25)
    assert benchmark({**original, "features": {"duration": 95}}) == summary
    with_refs, without_refs = [], []
    list(simulate(original, SEED, 1000, trace=with_refs.append))
    list(simulate(SAMPLE, SEED, 1000, trace=without_refs.append))
    assert with_refs[0]["p_watch"] == without_refs[0]["p_watch"]
    assert with_refs[0]["p_share"] != without_refs[0]["p_share"]


def test_estimator_robustness_and_ineligible_data():
    assert np.all(creative_vector({}) == 0)
    fixture = [{"id": str(i), "views": 1000, "creator": name, "engagement_rate": rate,
                "platform": "tiktok"} for i, (name, rate) in enumerate([
                    ("A", .10), ("B", .12), ("C", .95), ("c", .95), ("@C", .95)])]
    def estimate(rows):
        return benchmark({**SAMPLE, "evidence": {"records": rows}})
    base = estimate(fixture)
    assert base["creator_count"] == 3 and base["empirical_rate"] == .12
    assert estimate(fixture[:-1])["metric"] == "assumed"
    effects = [{"id": SAMPLE["id"]}, {"matched_topic": False}, {"platform": "youtube"},
               {"creator": None}, {"views": 45}, {"engagement_rate": float("nan")},
               {"engagement_rate": 1.2}, {"views": 0}]
    exclusions = [{**fixture[0], "id": f"bad{i}", **override} for i, override in enumerate(effects)]
    assert estimate(fixture + exclusions + fixture) == base
    fallback = [{**r, "engagement_rate": None, "likes": 70} for r in fixture]
    assert estimate(fallback)["metric"] == "likes_per_view"
    assert estimate([])["prior_rate"] == BASE_RATE


def test_oasis_functions_materially_affect_the_feed(monkeypatch):
    original = outcome(list(simulate(SAMPLE, SEED, 10_000)))
    monkeypatch.setattr(engine, "normalize_similarity_adjustments",
                        lambda scores, base, pos, neg: np.zeros_like(base))
    neutral = outcome(list(simulate(SAMPLE, SEED, 10_000)))
    assert neutral["exposures"] != original["exposures"]
    monkeypatch.setattr(engine, "calculate_hot_score", lambda *args: 0)
    cold = outcome(list(simulate(SAMPLE, SEED, 10_000)))
    assert cold["exposures"] != neutral["exposures"]


@pytest.mark.parametrize("n", [100, 100_000])
def test_scale(n):
    packets = list(simulate(SAMPLE, SEED, n))
    assert len(packets[0]["agents"]) == n
    result = outcome(packets)
    assert sum(s["population"] for s in result["segments"]) == n
    assert result["exposures"] == sum(len(t["updates"]) for t in packets[1:-1])


@pytest.mark.parametrize("kwargs", [{"population": 99}, {"population": 100_001},
                                    {"seed": -1}, {"share_scale": 3.1},
                                    {"social_scale": float("nan")}, {"feed_scale": -1}])
def test_limits(kwargs):
    with pytest.raises(ValueError):
        next(simulate(SAMPLE, **{"seed": SEED, "population": 100, **kwargs}))
