"""Compare two saved simulations at viewer level without replaying the model."""
from array import array
from bisect import insort
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
from struct import Struct

from .simulation import ACTIONS, COUNTS, SEGMENTS, TICKS

# A viewer's highest observed action. Engagement always includes a watch.
_LEVEL = {"skip": 1, "watch": 2, "like": 3, "save": 3, "comment": 3, "share": 3}
_EVENT_NUMBERS = ("memory", "memory_before", "p_feed", "p_watch", "p_like", "p_save", "p_comment", "p_share")
_LIMIT = 3  # simulation.py caps each viewer at three exposures per video
_TRAIT = Struct("<BId")


@dataclass
class _Track:
    segment: bytearray
    outcome: bytearray
    first_feed: bytearray
    first_level: bytearray
    offsets: array
    traits: bytes


def _check(ok):
    if not ok:
        raise ValueError("The saved audience and exposure histories do not match.")


def _population(init, run):
    n = run["population"]
    _check(init["type"] == "init" and init["population"] == n and init["seed"] == run["seed"]
           and init["ticks"] == TICKS and init["labels"] == list(SEGMENTS) and len(init["agents"]) == n)
    groups, affinity, traits = bytearray(n), array("d"), sha256()
    for i, (group, fit, peer, sharing) in enumerate(init["agents"]):
        _check(type(group) is int and 0 <= group < len(SEGMENTS) and 0 <= fit <= 1
               and type(peer) is int and 0 <= peer < n and peer != i and 0 < sharing <= 4)
        groups[i] = group
        affinity.append(fit)
        # The per-creative affinity may differ. Segment, peer and sharing must match.
        traits.update(_TRAIT.pack(group, peer, sharing))
    track = _Track(groups, bytearray(n), bytearray(n), bytearray(n),
                   array("Q", [0]) * (_LIMIT * n), traits.digest())
    return track, affinity


def _scan(folder, run):
    """Stream both files in lockstep. Store byte offsets instead of event objects."""
    n, result = run["population"], run["result"]
    with (folder / "events.ndjson").open("rb") as stream, (folder / "trace.ndjson").open("rb") as trace:
        def packet():
            return json.loads(stream.readline(n * 96 + 65536))

        track, affinity = _population(packet(), run)
        totals = [dict(name=name, population=track.segment.count(g), **dict.fromkeys(COUNTS, 0))
                  for g, name in enumerate(SEGMENTS)]
        seen, last = bytearray(n), bytearray(n)
        previous_shares = {}
        position = max_hops = 0
        for tick in range(1, TICKS + 1):
            step = packet()
            _check(step["type"] == "tick" and step["tick"] == tick)
            samples = {event["agent_id"]: event for event in step["events"]}
            shares = {}
            previous_id = -1
            for i, action, source in step["updates"]:
                _check(type(i) is int and previous_id < i < n and seen[i] < _LIMIT
                       and type(source) is int and -1 <= source < n and action in _LEVEL)
                previous_id = i
                group = track.segment[i]
                line = trace.readline(8192)
                event = json.loads(line)
                _check(event["simulation_id"] == run["id"] and event["content_id"] == run["asset_id"]
                       and event["seed"] == run["seed"] and event["tick"] == tick and event["agent_id"] == i
                       and event["segment"] == SEGMENTS[group] and event["action"] == action
                       and event["source"] == source and event["exposures"] == seen[i] + 1
                       and event["previous_action"] == (ACTIONS[last[i]] if seen[i] else "unseen")
                       and abs(event["affinity"] - affinity[i]) <= 0.000006
                       and all(0 <= event[k] <= 1 for k in _EVENT_NUMBERS))
                if i in samples:
                    _check(samples.pop(i) == event)
                hop = 0 if source < 0 else previous_shares[source] + 1
                _check(event["hop"] == hop)
                max_hops = max(max_hops, hop)
                if action == "share":
                    shares[i] = hop
                counts = totals[group]
                counts["exposures"] += 1
                counts["social"] += source >= 0
                counts["watches"] += action != "skip"
                if action != "watch":
                    counts[action + "s"] += 1
                if not seen[i]:
                    counts["reached"] += 1
                    if source == -1:
                        track.first_feed[i] = tick
                    track.first_level[i] = _LEVEL[action]
                track.outcome[i] = max(track.outcome[i], _LEVEL[action])
                # Add one to distinguish the first line from an absent exposure.
                track.offsets[_LIMIT * i + seen[i]] = position + 1
                position += len(line)
                last[i] = ACTIONS.index(action)
                seen[i] += 1
            previous_shares = shares
            stats = {k: sum(row[k] for row in totals) for k in COUNTS}
            _check(not samples and totals == step["segments"] and stats == step["stats"])
        end = packet()
        _check(end["type"] == "complete" and end["result"] == result
               and not stream.read(1) and not trace.read(1) and totals == result["segments"]
               and all(result[k] == v for k, v in stats.items()) and max_hops == result["max_hops"])
    return track


def _history(trace, track, i):
    events = []
    for location in track.offsets[_LIMIT * i:_LIMIT * (i + 1)]:
        if location:
            trace.seek(location - 1)
            event = json.loads(trace.readline(8192))
            _check(event["agent_id"] == i)
            events.append(event)
    return events


def compare(store: Path, original: dict, revised: dict) -> dict:
    """Index viewer IDs by row and sample three changes per segment and transition.

    Report the strongest response across all exposures. Prioritize paired first
    feed impressions with different responses, then break ties by viewer ID.
    """
    try:
        for run in (original, revised):
            _check(run["status"] == "complete" and re.fullmatch(r"[a-zA-Z0-9_-]+", run["id"])
                   and type(run["seed"]) is int and 0 <= run["seed"] < 2**53
                   and type(run["population"]) is int and 100 <= run["population"] <= 100_000
                   and run["population"] == run["result"]["population"]
                   and run["seed"] == run["result"]["seed"] and run["result"]["ticks"] == TICKS)
        x, y = original["result"], revised["result"]
        _check(re.fullmatch("[0-9a-f]{64}", x["population_hash"])
               and all(x[k] == y[k] for k in ("seed", "population", "population_hash", "settings", "model")))
        left, right = store / original["id"], store / revised["id"]
        a, b = _scan(left, original), _scan(right, revised)
        _check(a.segment == b.segment and a.traits == b.traits)

        agents, cells = [], {}
        for i, (group, start, end) in enumerate(zip(a.segment, a.outcome, b.outcome)):
            agents.append([group, start, end])
            if start == end:
                continue
            same_feed = a.first_feed[i] != 0 and a.first_feed[i] == b.first_feed[i]
            flip = same_feed and a.first_level[i] != b.first_level[i]
            choices = cells.setdefault((group, start, end), [])
            insort(choices, (not flip, not same_feed, i))
            if len(choices) > 3:
                choices.pop()

        examples = []
        with (left / "trace.ndjson").open("rb") as ta, (right / "trace.ndjson").open("rb") as tb:
            for _, _, i in sorted(item for choices in cells.values() for item in choices):
                examples.append(dict(id=i, a=_history(ta, a, i), b=_history(tb, b, i)))
        return dict(labels=list(SEGMENTS), agents=agents, examples=examples)
    except (OSError, KeyError, TypeError, IndexError, json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("The saved exposure histories are missing or incomplete.") from exc
