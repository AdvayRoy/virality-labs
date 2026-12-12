"""Replay exact local event logs and check viewer-level transition sampling."""
from collections import Counter, defaultdict
import json

import pytest

from lab.paths import compare
from lab.simulation import simulate


def _save(store, identifier, hook, population=200):
    folder = store / identifier
    folder.mkdir()
    asset = {"id": "cut-" + identifier, "features": {"hook": hook}}
    history = defaultdict(list)
    with (folder / "trace.ndjson").open("w") as trace, (folder / "events.ndjson").open("w") as stream:
        def persist(event):
            history[event["agent_id"]].append(event)
            trace.write(json.dumps(event) + "\n")

        for packet in simulate(asset, 42, population, simulation_id=identifier, trace=persist):
            stream.write(json.dumps(packet) + "\n")
            if packet["type"] == "init":
                init = packet
    run = dict(id=identifier, asset_id=asset["id"], status="complete", seed=42,
               population=population, result=packet["result"])
    return run, history, init


def _level(events):
    actions = {event["action"] for event in events}
    if actions - {"watch", "skip"}:
        return 3
    if "watch" in actions:
        return 2
    return int(bool(events))


def test_all_agents_and_exact_paired_histories_per_changed_cell(tmp_path):
    a, left, init = _save(tmp_path, "a", .2, 5000)
    b, right, _ = _save(tmp_path, "b", .8, 5000)
    report = compare(tmp_path, a, b)
    assert report == compare(tmp_path, a, b)
    assert report["labels"] == init["labels"]
    expected = [[group, _level(left[i]), _level(right[i])]
                for i, (group, *_) in enumerate(init["agents"])]
    assert report["agents"] == expected
    assert len(expected) == 5000
    assert any(len(left[i]) > 1 and _level(left[i]) > _level(left[i][-1:]) for i in left)
    assert {x for _, x, _ in expected} == {0, 1, 2, 3}

    sizes = Counter(tuple(row) for row in expected if row[1] != row[2])
    sampled = Counter()
    flips, sampled_flips = Counter(), Counter()
    seen = set()
    for i, row in enumerate(expected):
        if row[1] != row[2] and left[i] and right[i]:
            first, second = left[i][0], right[i][0]
            if (first["tick"] == second["tick"] and first["source"] == second["source"] == -1
                    and _level([first]) != _level([second])):
                flips[tuple(row)] += 1
                seen.add(i)
    assert flips
    ids = set()
    for sample in report["examples"]:
        i = sample["id"]
        assert i not in ids
        ids.add(i)
        assert sample == {"id": i, "a": left[i], "b": right[i]}
        cell = tuple(expected[i])
        sampled[cell] += 1
        if i in seen:
            sampled_flips[cell] += 1
    assert sampled == {k: min(n, 3) for k, n in sizes.items()}
    assert sampled_flips == {k: min(n, 3) for k, n in flips.items()}
    assert any(not ex["a"] or not ex["b"] for ex in report["examples"])
    assert any(len(ex["a"]) > 1 or len(ex["b"]) > 1 for ex in report["examples"])


def test_identical_inputs_leave_no_transitions(tmp_path):
    a, _, _ = _save(tmp_path, "one", .5)
    b, _, _ = _save(tmp_path, "two", .5)
    report = compare(tmp_path, a, b)
    assert len(report["agents"]) == 200
    assert all(x == y for _, x, y in report["agents"])
    assert report["examples"] == []


@pytest.mark.parametrize("problem", [
    "incomplete", "unknown_id", "wrong_asset", "seed", "hash", "population",
    "segment", "missing_trace", "missing_tick", "duplicate_event", "bad_source",
    "bad_probability", "wrong_group", "missing_viewer", "mismatched_traits", "bad_count",
])
def test_invalid_or_mixed_logs_are_rejected(tmp_path, problem):
    a, _, _ = _save(tmp_path, "a", .25)
    b, _, _ = _save(tmp_path, "b", .75)
    folder = tmp_path / "b"
    trace, stream = folder / "trace.ndjson", folder / "events.ndjson"
    packets = [json.loads(line) for line in stream.read_text().splitlines()]
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    if problem == "incomplete":
        b["status"] = "running"
    elif problem == "unknown_id":
        b["id"] = "../outside"
    elif problem == "wrong_asset":
        b["asset_id"] = "other"
    elif problem == "seed":
        b["seed"] += 1
    elif problem == "hash":
        b["result"]["population_hash"] = "0" * 64
    elif problem == "population":
        b["population"] += 1
    elif problem == "segment":
        rows[-1]["segment"] = "unknown"
    elif problem == "missing_trace":
        rows.pop()
    elif problem == "missing_tick":
        packets.pop(3)
    elif problem == "duplicate_event":
        rows.append(rows[-1])
    elif problem == "bad_source":
        rows[0]["source"] = rows[0]["agent_id"]
    elif problem == "bad_probability":
        rows[-1]["p_watch"] = 1.1
    elif problem == "wrong_group":
        packets[0]["agents"][0][0] = 200
    elif problem == "missing_viewer":
        packets[0]["agents"].pop()
    elif problem == "mismatched_traits":
        packets[0]["agents"][0][3] = 3.98765
    elif problem == "bad_count":
        packets[-1]["result"]["reached"] += 1
        b["result"] = packets[-1]["result"]
    trace.write_text("".join(json.dumps(row) + "\n" for row in rows))
    stream.write_text("".join(json.dumps(packet) + "\n" for packet in packets))
    with pytest.raises(ValueError):
        compare(tmp_path, a, b)
