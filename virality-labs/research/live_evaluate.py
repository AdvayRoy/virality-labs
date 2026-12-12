"""Run the authenticated-snapshot replication entirely offline.

Uses the frozen, minimized dataset only. No credentials, API calls, model tuning
or external files. Run python research/live_evaluate.py from the project root.
"""
import json
from collections import Counter
from math import isfinite
from pathlib import Path
from statistics import median
import sys

import numpy as np

from evaluate import paired, mae, require, digest, SEEDS, AGENTS, N_BOOT, BOOT_SEED, PENALTY

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SOURCE = ROOT / "data/oriane_study.json"
sys.path.insert(0, str(ROOT))
from lab.model import benchmark
from lab.simulation import simulate

MANIFEST = SOURCE.with_name("oriane_study_manifest.json")
PAST, LATER = "2026-08", "2026-10"
ACTIONS = ("likes", "comments", "shares")


def positive(x):
    return type(x) in (float, int) and isfinite(x) and x > 0


def can_score(r):
    return positive(r["views"]) and all(type(r.get(k)) in (float, int) and r[k] >= 0 for k in ACTIONS)


def clean(rows):
    counts = Counter(r["id"] for r in rows)
    unique = [r for r in rows if counts[r["id"]] == 1]
    # Withhold every repeated normalized caption, even if the creator differs.
    captions = Counter(r["text_hash"] for r in unique if r.get("text_hash"))
    distinct = [r for r in unique if not r.get("text_hash") or captions[r["text_hash"]] == 1]
    require(all(r["creator"] and r["id"] and r["platform"] == "tiktok" for r in distinct), "Identity or platform mismatch")
    require({r["published_at"][:7] for r in distinct} == {PAST, LATER}, "Unexpected months")
    past = [r for r in distinct if r["published_at"].startswith(PAST)]
    later = [r for r in distinct if r["published_at"].startswith(LATER)]
    test_groups = {r["creator"] for r in later}
    past_counts = Counter(r["creator"] for r in past)
    # Date ordering cannot make current cumulative outcome snapshots historically available.
    history = sum(past_counts[h] >= 5 for h in test_groups)
    eligible = [r for r in past if r["creator"] not in test_groups]
    train = [r for r in eligible if can_score(r)]
    test = [r for r in later if can_score(r)]
    require(len(train) >= 20 and len(test) >= 20, "Too few labeled observations")
    require(max(r["published_at"] for r in train) < min(r["published_at"] for r in test), "Invalid date split")
    for key in ("id", "creator", "text_hash"):
        require(not {r[key] for r in train if r.get(key)} & {r[key] for r in test if r.get(key)}, f"Overlap in {key}")
    audit = dict(
        raw=len(rows), unique_creators=len({r["creator"] for r in rows}),
        excluded_repeated_ids=len(rows)-len(unique), excluded_repeated_text=len(unique)-len(distinct),
        repeated_text_groups=sum(v > 1 for v in captions.values()),
        missing_text_hash=sum(not r.get("text_hash") for r in unique),
        overlapping_creators=len(set(past_counts) & test_groups),
        test_creators_with_five_previous=history, purged_prior_rows=len(past)-len(eligible),
        unusable_labels=len(eligible)+len(later)-len(train)-len(test),
        train=len(train), test=len(test), train_creators=len({r["creator"] for r in train}),
        test_creators=len({r["creator"] for r in test}),
        labeled_dates={name:[min(r["published_at"] for r in group), max(r["published_at"] for r in group)]
                       for name, group in [("train", train), ("test", test)]},
        views_below_100_test=sum(r["views"] < 100 for r in test),
        by_topic={topic:dict(train=sum(r["topic"] == topic for r in train),test=sum(r["topic"] == topic for r in test))
                  for topic in sorted({r["topic"] for r in rows})},
    )
    return train, test, audit


def rate(r):
    return sum(r[k] for k in ACTIONS) / r["views"]


def ablations(train, test):
    """Train-only standardization. One fit per feature set on identical complete cases."""
    def complete(r):
        return positive(r.get("duration")) and all(r.get(k) is not None for k in ("text_words","hashtags_count","text_question"))
    a, b = [list(filter(complete, rs)) for rs in (train, test)]
    if len(a) < 20 or len(b) < 20:
        return dict(train=len(a), test=len(b), detail="Insufficient complete rows")
    topics = sorted({r["topic"] for r in a})
    def features(r):
        return [*[int(r["topic"] == topic) for topic in topics[1:]],
                np.log1p(r["duration"]), np.log1p(r["text_words"]), np.log1p(r["hashtags_count"]), int(r["text_question"])]
    X, Y = [np.array([features(r) for r in rows]) for rows in (a,b)]
    y = np.array([rate(r) for r in a])
    mean, scale = X.mean(axis=0), X.std(axis=0)
    scale[scale < 1e-10] = 1
    X, Y = (X-mean)/scale, (Y-mean)/scale
    raw = [dict(id=r["id"], group=r["creator"], observed=rate(r)) for r in b]
    result = dict(train=len(a), test=len(b), creators=len({r["creator"] for r in b}), predictions=raw)
    for arm, dim in [("topic",len(topics)-1),("duration",len(topics)),("text_duration",X.shape[1])]:
        x = X[:,:dim]
        w = np.linalg.solve(x.T @ x + PENALTY * np.eye(dim), x.T @ (y-y.mean()))
        for row,value in zip(raw,(Y[:,:dim] @ w + y.mean()).clip(min=0)):
            row[arm] = float(value)
        result[arm] = dict(mae_pp=mae(raw,arm))
        if arm != "topic":
            result[arm].update(paired(raw,arm,"topic"))
    result["text_increment"] = paired(raw,"text_duration","duration")
    return result


def simulate_case(target, train, global_median):
    topic = [r for r in train if r["topic"] == target["topic"]]
    duration = target.get("duration")
    def key(r):
        hit = positive(duration) and positive(r.get("duration")) and abs(duration-r["duration"]) <= 3
        return (not hit, r["id"])
    pool = sorted(topic, key=key)[:16]
    refs = [dict(id=r["id"], platform=r["platform"], creator=r["creator"], views=r["views"],
                 engagement_rate=rate(r), engagement_basis="likes_comments_shares_per_view") for r in pool]
    asset = dict(id=target["id"], features=dict(duration=duration) if positive(duration) else {},
                 context={"platform":"tiktok"}, evidence=dict(status="live", records=refs))
    prior = benchmark(asset)
    require(set(prior["reference_ids"]) <= {r["id"] for r in pool}, "Leaked evaluation row")
    counts = []
    for seed in SEEDS:
        final = list(simulate(asset, seed, AGENTS, emit_agents=False))[-1]["result"]
        require(final["model"] == prior and final["watches"] > 0, "Prior mismatch")
        counts.append([sum(final[k] for k in ACTIONS), final["watches"]])
    return dict(
        id=target["id"], group=target["creator"], topic=target["topic"], views=target["views"],
        platform_median=global_median, topic_median=median(map(rate, topic)), local_median=median(map(rate, pool)),
        reference_ids=prior["reference_ids"], prior=prior["prior_rate"],
        counts=counts, simulation=float(np.mean([a/w for a,w in counts])), observed=rate(target),
    )


def metrics(rows):
    return dict(n=len(rows), creators=len({r["group"] for r in rows}),
                empirical_n=sum(bool(r["reference_ids"]) for r in rows),
                mae_pp={k:mae(rows,k) for k in ("platform_median","topic_median","local_median","prior","simulation")},
                simulation_vs_prior=paired(rows,"simulation","prior"),
                prior_vs_topic=paired(rows,"prior","topic_median"),
                simulation_vs_topic=paired(rows,"simulation","topic_median"))


def main():
    rows = json.loads(SOURCE.read_text())
    manifest = json.loads(MANIFEST.read_text())
    require(manifest["sha256"] == digest(SOURCE) and manifest["rows"] == len(rows), "Snapshot mismatch")
    require(all(p["returned"] == manifest["limit"] for p in manifest["pages"]), "Truncated page")
    require(all(can_score(r) and sum(r[k] for k in ACTIONS) == r["interactions"]
                and rate(r) == r["engagement_rate"] for r in rows), "Unexpected interaction definition")
    train, test, audit = clean(rows)
    audit.update(returned=manifest["raw"], collisions_excluded_at_source=manifest["repeated_ids_excluded"],
                 interactions_checked=manifest["complete_count_rows"], interactions_agree=manifest["interaction_sum_agrees"])
    print(audit, flush=True)
    global_median = median(map(rate, train))
    predictions = []
    for i, t in enumerate(test):
        if i % 100 == 0:
            print("Scoring",i,len(test),flush=True)
        predictions.append(simulate_case(t,train,global_median))
    topics = sorted({r["topic"] for r in predictions})
    robust = [r for r in predictions if r["views"] >= 100]
    short = [r for r,t in zip(predictions,test) if positive(t["duration"]) and t["duration"] <= 120]
    report = dict(
        audit=audit, settings=dict(
            source=str(SOURCE.relative_to(ROOT)), agents=AGENTS, seeds=SEEDS, bootstrap_seed=BOOT_SEED,
            bootstrap_draws=N_BOOT, penalty=PENALTY, numpy=np.__version__,
            label="(likes + comments + shares) / views", unit="MAE in percentage points",
            sha256={str(f.relative_to(ROOT)):digest(f) for f in
                    [SOURCE,MANIFEST,Path(__file__).resolve(), HERE/"evaluate.py",ROOT/"lab/model.py",
                     ROOT/"lab/simulation.py",ROOT/"lab/oasis_recsys.py"]}),
        overall=metrics(predictions), by_topic={k:metrics([r for r in predictions if r["topic"] == k]) for k in topics},
        within_duration_limit=metrics(short) if len(short) >= 10 else None,
        views_at_least_100=metrics(robust) if len(robust) >= 10 else None,
        ablation=ablations(train,test), train_ids=[r["id"] for r in train], predictions=predictions,
    )
    (HERE/"live-study.json").write_text(json.dumps(report,indent=2,allow_nan=False)+"\n")
    print(report["overall"])


if __name__ == "__main__":
    main()
