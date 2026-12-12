"""Seeded, vectorized audience diffusion with a complete per-impression trace."""
from collections.abc import Callable, Iterator
from datetime import datetime, timedelta
from hashlib import sha256
from time import perf_counter

import numpy as np

from .model import Audience, SEGMENTS, benchmark, creative_vector, sigmoid
from .oasis_recsys import calculate_hot_score, normalize_similarity_adjustments

TICKS = 24
ACTIONS = ("skip", "watch", "like", "save", "comment", "share")
COUNTS = ("reached", "exposures", "watches", "skips", "likes", "saves", "comments", "shares", "social")
N_SEGMENTS = len(SEGMENTS)
START = datetime(2026, 1, 1)  # Fixed synthetic epoch. Only time differences matter.


def _graph(rng, population):
    """Ten distinct directed neighbors, six within a group and one in each other group."""
    members = np.split(rng.permutation(population), np.array([28, 51, 67, 85]) * population // 100)
    segment = np.empty(population, np.int8)
    peers = np.empty((population, 10), np.int32)
    for group, ids in enumerate(members):
        segment[ids] = group
        jumps = rng.choice(len(ids) - 1, 6, replace=False) + 1
        peers[ids, :6] = ids[(np.arange(len(ids))[:, None] + jumps) % len(ids)]
        for offset in range(1, N_SEGMENTS):
            peers[ids, 5 + offset] = rng.choice(members[(group + offset) % N_SEGMENTS], len(ids))
    return segment, peers


def _feed(audience, memory, seen, likes, tick, feed_scale):
    """Use both OASIS recommendation kernels for the probability of a feed slot."""
    similarity = normalize_similarity_adjustments(
        [(0, 0.0), (1, 1.0)], audience.affinity, np.maximum(2 * memory - 1, 0),
        np.maximum(1 - 2 * memory, 0)
    ).clip(0, 1)
    # Compare to a newly posted alternative with 25 votes per 10k agents.
    # Only prior simulated likes are used. No observed views of the upload exist.
    score = calculate_hot_score(round(likes * 10_000 / len(seen)), 0, START)
    rival = calculate_hot_score(25, 0, START + timedelta(minutes=30 * (tick - 1)))
    heat = score - rival
    chance = (0.055 * feed_scale * (0.60 + 0.80 * sigmoid(1.5 * heat))
              * (0.60 + 0.80 * similarity) * audience.activity * np.exp(-1.45 * seen))
    return np.clip(chance, 0, 1), float(heat)


def _counters(total, segment, ids, previous, action, social, sizes):
    group = segment[ids]
    flags = (previous == 0, np.ones_like(previous), action > 0, action == 0,
             action == 2, action == 3, action == 4, action == 5, social)
    for column, flag in enumerate(flags):
        total[:, column] += np.bincount(group[flag.astype(bool)], minlength=N_SEGMENTS)
    segments = [dict(name=name, population=int(sizes[i]), **dict(zip(COUNTS, total[i].tolist())))
                for i, name in enumerate(SEGMENTS)]
    return dict(zip(COUNTS, total.sum(axis=0).tolist())), segments


def _examples(action, social):
    """Include each visible action and one network transfer before filling remaining slots."""
    indices = set(np.unique(action, return_index=True)[1].tolist())
    if social.any():
        indices.add(int(social.argmax()))
    if len(action):
        for index in np.linspace(0, len(action) - 1, min(8, len(action)), dtype=int):
            if len(indices) == 8:
                break
            indices.add(int(index))
    return sorted(indices)


def simulate(asset: dict, seed: int, population: int, *, simulation_id: str = "",
             trace: Callable[[dict], None] | None = None, feed_scale: float = 1.0,
             share_scale: float = 1.0, social_scale: float = 1.0,
             emit_agents: bool = True) -> Iterator[dict]:
    """Yield init, 24 ticks and complete. Call trace exactly once per exposure.

    For matched replays, freeze evidence and context, seed, population and scales.
    The RNG always draws a full population per tick, even for inactive IDs.
    Research runs may omit large UI arrays without changing inputs or outcomes.
    """
    if type(population) is not int or not 100 <= population <= 100_000:
        raise ValueError("Choose 100 to 100,000 agents.")
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Seed must be a nonnegative safe integer.")
    scales = dict(feed_scale=feed_scale, share_scale=share_scale, social_scale=social_scale)
    if any(type(s) not in (int, float) or not 0 <= s <= 3 for s in scales.values()):
        raise ValueError("Sensitivity multipliers must be between zero and three.")

    started = perf_counter()
    rng = np.random.default_rng(seed)
    segment, peers = _graph(rng, population)
    sizes = np.bincount(segment)
    audience = Audience.sample(rng, segment, creative_vector(asset.get("features", {})))
    model = benchmark(asset)
    # Each agent can share at most once. Pre-sample one independent draw per tie.
    tie_draws = rng.random(peers.shape)
    deliver = tie_draws < 0.65 * social_scale * audience.activity[peers]
    fingerprint = sha256()
    for block in (segment, peers, audience.activity, audience.interest, audience.sharing, tie_draws):
        fingerprint.update(block.tobytes())
    agents = []
    if emit_agents:
        agents = [list(row) for row in zip(segment.tolist(), audience.affinity.round(5).tolist(),
                                            peers[:, 0].tolist(), audience.sharing.round(5).tolist())]

    seen = np.zeros(population, dtype=np.int8)
    memory = np.full(population, 0.5)
    history = np.zeros((population, 4), dtype=bool)
    last_action = np.full(population, -1, dtype=np.int8)
    parent = np.full(population, -1, dtype=np.int32)
    depth = np.zeros(population, dtype=np.int8)
    total = np.zeros((N_SEGMENTS, len(COUNTS)), dtype=np.int64)
    likes = 0
    max_hops = 0
    elapsed = perf_counter() - started
    yield {"type": "init", "population": population, "seed": seed, "ticks": TICKS,
           "labels": list(SEGMENTS), "agents": agents}

    for tick in range(1, TICKS + 1):
        started = perf_counter()
        # Replays use common random numbers by agent, time and choice. Varying
        # watch or share rates cannot shift later draws to unrelated people.
        offer, attention, choice = rng.random((3, population))
        memory += 0.10 * (0.5 - memory)
        p_feed, heat = _feed(audience, memory, seen, likes, tick, feed_scale)
        ids = np.flatnonzero(((offer < p_feed) | (parent >= 0)) & (seen < 3))
        source = parent[ids]
        social = source >= 0
        previous, before, old_action = seen[ids], memory[ids], last_action[ids]
        hops = np.zeros(len(ids), dtype=np.int8)
        hops[social] = depth[source[social]] + 1
        max_hops = max(max_hops, int(hops.max(initial=0)))

        p_watch, probs = audience.respond(ids, social, previous, before, history[ids],
                                           model["prior_rate"], share_scale)
        watched = attention[ids] < p_watch
        selected = (choice[ids, None] >= np.cumsum(probs, axis=1)).sum(axis=1)
        engaged = (selected < 4) & watched
        action = np.where(watched, 1, 0)
        action[engaged] = selected[engaged] + 2
        history[ids[engaged], selected[engaged]] = True
        seen[ids] += 1
        last_action[ids] = action
        depth[ids] = hops
        memory[ids] = 0.62 * before + 0.38 * np.where(engaged, 1.0, watched * 0.75)
        stats, segments = _counters(total, segment, ids, previous, action, social, sizes)
        likes = stats["likes"]

        # Shares reach their neighbors on the next tick only. When senders
        # collide, retain the sender with the smallest pre-sampled tie draw.
        parent.fill(-1)
        senders = ids[action == 5]
        if len(senders):
            row, col = np.nonzero(deliver[senders])
            src = senders[row]
            dst = peers[src, col]
            order = tie_draws[src, col].argsort(kind="stable")
            targets, first = np.unique(dst[order], return_index=True)
            parent[targets] = src[order[first]]

        def event(j):
            i = int(ids[j])
            return {
                "simulation_id": simulation_id, "seed": seed, "content_id": asset.get("id", ""),
                "tick": tick, "agent_id": i, "segment": SEGMENTS[segment[i]],
                "source": int(source[j]), "hop": int(hops[j]),
                "previous_action": ACTIONS[old_action[j]] if old_action[j] >= 0 else "unseen",
                "action": ACTIONS[action[j]], "exposures": int(seen[i]),
                "affinity": round(float(audience.affinity[i]), 6),
                "memory_before": round(float(before[j]), 6),
                "memory": round(float(memory[i]), 6),
                "p_feed": round(float(p_feed[i]), 6), "p_watch": round(float(p_watch[j]), 6),
                "p_like": round(float(probs[j, 0]), 6), "p_save": round(float(probs[j, 1]), 6),
                "p_comment": round(float(probs[j, 2]), 6), "p_share": round(float(probs[j, 3]), 6),
            }

        examples = _examples(action, social)
        if trace is not None:
            for j in range(len(ids)):
                trace(event(j))
        updates = [[i, ACTIONS[a], p] for i, a, p in zip(ids.tolist(), action.tolist(), source.tolist())] if emit_agents else []
        packet = {"type": "tick", "tick": tick, "stats": stats, "segments": segments,
                  "updates": updates, "events": [event(j) for j in examples], "heat": round(heat, 6)}
        elapsed += perf_counter() - started
        yield packet

    yield {"type": "complete", "result": {
        **stats, "population": population, "seed": seed, "ticks": TICKS,
        "segments": segments, "model": model, "max_hops": max_hops, "settings": scales,
        "population_hash": fingerprint.hexdigest(), "runtime_ms": round(elapsed * 1000, 3),
    }}
