"""Read one viewer's actual draws during a deterministic, in-memory replay."""
import numpy as np

from .model import Audience, creative_vector, sigmoid
from .simulation import ACTIONS, SEGMENTS, TICKS, _graph, simulate

_FEATURES = ("Opening", "Pace", "Brightness", "Audio", "Text density", "Brevity")
_ACTIONS = ("like", "save", "comment", "share")


def _contributions(asset, seed, segment, people, i):
    """One neutral channel at a time, retaining the exact same latent viewer.

    At first feed exposure there is no peer, memory is 0.5 and previous count
    is zero. Audience.respond therefore uses sigmoid(watch_logit) directly.
    These are hypothetical differences, even for viewers with no exposure.
    """
    rng = np.random.default_rng(seed)
    groups, _ = _graph(rng, len(segment))
    if not np.array_equal(groups, segment):
        raise ValueError("Could not reproduce the original audience.")
    state = rng.bit_generator.state
    vector = creative_vector(asset.get("features", {}))
    watch = sigmoid(people.watch_logit[i])
    rows = []
    for j, label in enumerate(_FEATURES):
        neutral = vector.copy()
        neutral[j] = 0.0
        rng.bit_generator.state = state
        other = Audience.sample(rng, groups, neutral)
        if other.interest[i] != people.interest[i] or other.activity[i] != people.activity[i]:
            raise ValueError("Could not reproduce the viewer's traits.")
        rows.append(dict(label=label,
                         affinity_pp=float(100 * (people.affinity[i] - other.affinity[i])),
                         watch_pp=float(100 * (watch - sigmoid(other.watch_logit[i])))))
    return rows


def _tick(s, i):
    # The generator is suspended at the tick yield. Read pre-update arrays for
    # impressions because the engine has already updated memory and queued the
    # next tick's deliveries. Copy scalar values only, never retain array views.
    ids = s["ids"]
    j = int(np.searchsorted(ids, i))
    shown = j < len(ids) and ids[j] == i
    source = int(s["source"][j]) if shown else None
    previous = int(s["previous"][j] if shown else s["seen"][i])
    prior = int(s["old_action"][j] if shown else s["last_action"][i])
    memory = float(s["memory"][i])
    reason = ("feed" if source == -1 else "peer") if shown else ("cap" if previous >= 3 else "miss")
    row = dict(tick=s["tick"], p_feed=float(s["p_feed"][i]), feed_draw=float(s["offer"][i]),
               attention_draw=float(s["attention"][i]), action_draw=float(s["choice"][i]),
               previous=previous, previous_action=ACTIONS[prior] if prior >= 0 else "unseen",
               memory_before=float(s["before"][j]) if shown else memory, memory=memory,
               action=ACTIONS[s["action"][j]] if shown else None, source=source, reason=reason,
               hop=int(s["hops"][j]) if shown else None, exposures=int(s["seen"][i]),
               p_watch=float(s["p_watch"][j]) if shown else None)
    for k, name in enumerate(_ACTIONS):
        row["p_" + name] = float(s["probs"][j, k]) if shown else None
    return row


def _summary(shown, closest):
    if not shown:
        return (f"No peer delivered the clip and every feed draw missed. The closest was tick "
                f"{closest['tick']}, with a draw of {closest['feed_draw']:.3%} against a "
                f"{closest['p_feed']:.3%} feed chance.")
    last = shown[-1]
    channel = "the feed" if last["source"] == -1 else f"viewer #{last['source']}"
    relation = "below" if last["attention_draw"] < last["p_watch"] else "at or above"
    return (f"At tick {last['tick']}, {channel} delivered the clip. The watch draw was "
            f"{last['attention_draw']:.3%}, {relation} the {last['p_watch']:.3%} watch threshold.")


def inspect_agent(asset: dict, run: dict, agent_id: int, through: int | None = None) -> dict:
    """Return the first through ticks, checking the entire replay before release.

    p_watch and action probabilities are null when there was no impression.
    Draws are made for the full population every tick, including inactive IDs.
    Action probabilities are conditional on watching, in _ACTIONS order.
    """
    n, seed, saved = run.get("population"), run.get("seed"), run.get("result")
    if run.get("status") != "complete" or not saved or run.get("asset_id") != asset.get("id"):
        raise ValueError("Select a completed simulation for this clip.")
    if type(agent_id) is not int or type(n) is not int or not 0 <= agent_id < n:
        raise ValueError("Unknown viewer.")
    if through is None:
        through = TICKS
    if type(through) is not int or not 1 <= through <= TICKS:
        raise ValueError("Unknown tick.")
    settings = saved.get("settings", {})
    stream = simulate(asset, seed, n, simulation_id=run["id"], emit_agents=False,
                      **{k: settings[k] for k in ("feed_scale", "share_scale", "social_scale") if k in settings})
    ticks = []
    try:
        for packet in stream:
            if packet["type"] == "init":
                # Read-only inspection of this private replay's suspended frame.
                # This intentionally depends on the engine's local signal names.
                people = stream.gi_frame.f_locals["audience"]
                segment = stream.gi_frame.f_locals["segment"]
            elif packet["type"] == "tick" and packet["tick"] <= through:
                ticks.append(_tick(stream.gi_frame.f_locals, agent_id))
            elif packet["type"] == "complete":
                result = packet["result"]
                if any(saved.get(k) != v for k, v in result.items() if k != "runtime_ms"):
                    raise ValueError("The saved simulation could not be reproduced.")
    except (KeyError, AttributeError) as exc:
        raise ValueError("Replay signals are unavailable for this simulation.") from exc
    if len(ticks) != through or packet["type"] != "complete":
        raise ValueError("Incomplete replay.")
    closest = min((row for row in ticks if row["reason"] == "miss"),
                  key=lambda row: row["feed_draw"] - row["p_feed"], default=None)
    shown = [row for row in ticks if row["action"] is not None]
    i = agent_id
    return dict(agent_id=i, segment=SEGMENTS[segment[i]], exposures=len(shown),
                affinity=float(people.affinity[i]), interest=float(people.interest[i]),
                sharing=float(people.sharing[i]), activity=float(people.activity[i]),
                closest_tick=closest["tick"] if closest else None, summary=_summary(shown, closest),
                contributions=_contributions(asset, seed, segment, people, i), ticks=ticks)
