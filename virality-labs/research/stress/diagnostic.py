"""Offline, paired sensitivity study for the locked SOL original and Devin CLI edit."""
import csv
import hashlib
import json
import sys
from dataclasses import dataclass, replace
from pathlib import Path
from statistics import mean
from types import FunctionType

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True
from lab.model import Audience, benchmark
from lab.simulation import COUNTS, simulate

POP = 10_000
SEEDS = range(42, 72)
FIELDS = (*COUNTS, "max_hops")
# Pin the coefficient implementation as well as the study against silent drift.
LOCK = {
    "research/inputs.json": "b4e8ebc49bd8e159a41ad499ac1b335f98c97178958dc8342b1be0f743a229d1",
    "research/paired.csv": "eba7176fd5e95b74cc38287107bdcc3b782e9df772ed6105e976154d9a3a79c5",
    "lab/model.py": "d960503493ea05856343ff3ebfcc7402db664109b67426ee82576ae6cf7b1058",
    "lab/simulation.py": "477281a80f779290fad808a04df21d538a815cdbccb2d3b4fae06a5c0e6a81c7",
    "lab/oasis_recsys.py": "6b2ad7748a2a3267f2c60e63521f6ddba11372dd0b6892eeb2fabf868d1fc6db",
}


def require(test, detail):
    if not test:
        raise ValueError(detail)


def verify():
    for name, digest in LOCK.items():
        require(hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, f"Changed input {name}")


@dataclass(frozen=True)
class Case:
    id: str
    label: str
    direct: float = 1       # watch logit coefficient on the opening
    opening: float = 1      # opening column in the preference dot product
    fit: float = 1          # all six columns, including individual deviations
    brevity: float = 1      # brevity column
    pace: float = 1         # motion and cut-rate column
    social: float = 1       # chance of delivery per directed tie


CASES = [
    Case("baseline", "Published model"),
    Case("half_opening", "Half opening response", direct=.5, opening=.5),
    Case("no_direct", "No direct opening effect", direct=0),
    Case("no_opening_fit", "No opening preference", opening=0),
    Case("no_opening", "No opening response", direct=0, opening=0),
    Case("reverse_opening", "Reversed opening response", direct=-1, opening=-1),
    Case("half_fit", "Half creative preference", fit=.5),
    Case("no_fit", "No creative preference", fit=0),
    Case("no_brevity", "No brevity preference", brevity=0),
    Case("receipt_duration", "Use edit receipt duration"),
    Case("no_pace", "No pace preference", pace=0),
    Case("no_opening_pace", "No opening or pace effect", opening=0, direct=0, pace=0),
    Case("no_social", "No peer delivery", social=0),
    Case("more_social", "1.5× peer delivery scale", social=1.5),
    Case("null", "No creative response", fit=0, direct=0),
    Case("identical", "Original against itself"),
    Case("swap", "Swap the two cuts"),
]


def simulator(case):
    """Keep the original stochastic draw order, network, feed and action rules."""
    if (case.direct, case.opening, case.fit, case.brevity, case.pace) == (1, 1, 1, 1, 1):
        return simulate

    class Sampler:
        @staticmethod
        def sample(rng, segment, creative):
            # Scaling the channel scales every corresponding preference, including
            # the normally distributed individual term. Always draw all six.
            x = creative * case.fit
            x[0] *= case.opening
            x[1] *= case.pace
            x[5] *= case.brevity
            people = Audience.sample(rng, segment, x)
            # Audience.sample also adds 0.58*x[0] to watch logit. Replace only
            # that term, independently of the indirect path through affinity.
            adjustment = .58 * (case.direct * creative[0] - x[0])
            return replace(people, watch_logit=people.watch_logit + adjustment)

    # Resolve Audience in a private namespace. No mutation of imported modules.
    local = FunctionType(simulate.__code__, {**simulate.__globals__, "Audience": Sampler},
                         simulate.__name__, simulate.__defaults__, simulate.__closure__)
    local.__kwdefaults__ = simulate.__kwdefaults__
    return local


def run(engine, asset, seed, case):
    for packet in engine(asset, seed, POP, social_scale=case.social, emit_agents=False):
        if packet["type"] == "complete":
            r = packet["result"]
            require(r["exposures"] == r["watches"] + r["skips"] > 0, "Exposure count")
            require(r["population"] == POP and r["ticks"] == 24, "Run size")
            require(case.social or r["social"] == 0, "Peer leakage")
            return r
    raise RuntimeError("Incomplete simulation")


def rate(result, *actions):
    return sum(result[k] for k in actions) / result["exposures"]


def summarize(case, pairs):
    deltas = [r["delta_pp"] for r in pairs]
    lo, hi = np.quantile(deltas, [.05, .95])
    metrics = {k: mean(r[k] for r in pairs) for k in ("a_rate", "b_rate", "delta_pp", "watch_pp", "share_pp")}
    metrics.update(lo_pp=lo, hi_pp=hi)
    return dict(id=case.id, label=case.label, wins=sum(d > 0 for d in deltas),
                ties=sum(d == 0 for d in deltas), **{k: round(float(v), 6) for k, v in metrics.items()})


def main():
    verify()
    a, b = json.loads((ROOT / "research/inputs.json").read_text())
    demo = ROOT / "data/demo"
    receipt = json.loads((demo / "devin.json").read_text())
    for cut, field, filename in [(a, "source", "source.mp4"), (b, "output", "edited.mp4")]:
        digest = hashlib.sha256((demo / filename).read_bytes()).hexdigest()
        require(cut["sha256"] == receipt[field + "_sha256"] == digest, filename)
    require(a["context"] == b["context"] and a["evidence"] == b["evidence"], "Unmatched context")
    require(benchmark(a) == benchmark(b), "Unmatched prior")
    with (ROOT / "research/paired.csv").open(newline="") as f:
        reference = {(int(r["seed"]), r["cut"]): r for r in csv.DictReader(f)}
    require(len(reference) == 2 * len(SEEDS), "Missing study rows")

    raw, cases = [], []
    for case in CASES:
        engine = simulator(case)
        left, right = a, b
        if case.id == "receipt_duration":
            right = {**b, "features": {**b["features"], "duration": receipt["manifest"]["duration"]}}
        elif case.id == "identical":
            right = a
        elif case.id == "swap":
            left, right = b, a

        pairs = []
        for seed in SEEDS:
            x, y = [run(engine, cut, seed, case) for cut in (left, right)]
            for r, cut in [(x, left), (y, right)]:
                ref = reference[seed, "original" if cut is a else "devin"]
                require(r["population_hash"] == ref["population_hash"] == x["population_hash"], "Unpaired seed")
                if case.id in ("baseline", "swap", "identical"):
                    require(all(r[k] == int(ref[k]) for k in FIELDS), f"Replay mismatch {seed}")
            if case.id in ("null", "identical"):
                require(all(x[k] == y[k] for k in (*FIELDS, "segments")), f"Null failure {seed}")
            a_rate, b_rate = [rate(r, "likes", "saves", "shares", "comments") for r in (x, y)]
            row = dict(case=case.id, seed=seed, population_hash=x["population_hash"],
                       a_rate=a_rate, b_rate=b_rate, delta_pp=100 * (b_rate - a_rate),
                       watch_pp=100 * (rate(y, "watches") - rate(x, "watches")),
                       share_pp=100 * (rate(y, "shares") - rate(x, "shares")))
            for side, r in [("a", x), ("b", y)]:
                row.update({f"{side}_{k}": r[k] for k in FIELDS})
            pairs.append(row)
        raw.extend(pairs)
        s = summarize(case, pairs)
        cases.append(s)
        print(f"{case.id:20} {s['delta_pp']:+.4f} pp   {s['wins']} wins   {s['ties']} ties", flush=True)

    verify()
    d = {s["id"]: s["delta_pp"] for s in cases}
    summary = dict(
        title="What drives the SOL result?",
        summary=(f"B’s simulated lead moves from {d['baseline']:+.2f} pp to {d['no_opening']:+.2f} pp "
                 f"without either opening effect. Reversing both yields {d['reverse_opening']:+.2f} pp."),
        metric="engagement per exposure", seeds=len(SEEDS), population=POP, cases=cases,
        limitation="One edit pair. Seed variation tests repeatability under assumptions. Real viewer response remains unknown.",
    )
    with (HERE / "pairs.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(raw[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(raw)
    (HERE / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n")


if __name__ == "__main__":
    main()
