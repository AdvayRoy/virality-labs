"""Independent E01-E05 panel audit. Run from the app directory with Python 3.11+.

No live calls, duration charts or watch labels. All model fits and feature
transformations use only fold-local training records. See evaluation-method.md.
"""
from __future__ import annotations

import csv
import hashlib
import json
import platform
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from lab.model import benchmark
from lab.simulation import simulate

PRIMARY = "Energy drinks"
CUT = "2026-04-01"
AGENTS = 10_000
SEEDS = [19, 117, 2026]
BOOT_SEED, N_BOOT = 15177, 5000
PENALTY = 10.0
PANEL = ROOT / "data/oriane.json"
THUMBS = ROOT / "data/oriane_appearance.json"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require(ok, error):
    if not ok:
        raise ValueError(error)


def keyed(instances, key):
    groups = defaultdict(list)
    for row in instances:
        groups[row[key]].append(row)
    return groups


def read_panel():
    rows = json.loads(PANEL.read_text())
    manifest = json.loads((HERE / "manifest.json").read_text())
    require(digest(PANEL) == manifest["files"]["data/oriane.json"], "Panel checksum mismatch")
    require(len(rows) == manifest["rows"], "Unexpected row count")
    require(len({r["id"] for r in rows}) == len({r["url"] for r in rows}) == len(rows),
            "ID or URL repeated in frozen panel")
    require(not set(r["id"] for r in rows) & {r["id"] for r in manifest["excluded_conflicting_ids"]},
            "Conflicting source row in panel")
    appearance = {}
    if THUMBS.exists():
        payload = json.loads(THUMBS.read_text())
        require(payload["panel_sha256"] == digest(PANEL), "Stale thumbnail snapshot")
        require(set(payload["records"]) <= {r["id"] for r in rows if r["thumbnail"]}, "Unexpected thumbnail ID")
        appearance = payload["records"]
    handles = {r["creator"].strip().lstrip("@").casefold() for r in rows}
    require("" not in handles and len(handles) == manifest["creators"], "Handle audit failed")
    # Connected components, including transitively shared hashes, stay on one side.
    parent = {h: h for h in handles}

    def root(h):
        while parent[h] != h:
            h = parent[h]
        return h

    duplicate_keys = {}
    n_dup = Counter()
    for row in rows:
        row["handle"] = row["creator"].strip().lstrip("@").casefold()
        row["appearance"] = appearance.get(row["id"], {})
        require(row["platform"] == row["id"].split("_", 1)[0], "Wrong platform")
        require(row["views"] >= 100 and (row["engagement_rate"] is None or 0 <= row["engagement_rate"] <= 1),
                "Invalid outcome or insufficient observed views")
        for field, fingerprint in (("text", row["text_hash"]), ("image", row["appearance"].get("sha256"))):
            if fingerprint:
                key = (field, fingerprint)
                if key in duplicate_keys:
                    n_dup[field] += 1
                    parent[root(row["handle"])] = root(duplicate_keys[key])
                duplicate_keys[key] = row["handle"]
    for row in rows:
        row["group"] = root(row["handle"])
    labeled = [r for r in rows if r["engagement_rate"] is not None]
    return labeled, dict(
        rows=len(rows), creators=len(handles), labeled=len(labeled),
        labeled_creators=len({r["handle"] for r in labeled}),
        dates=sum(bool(r["published_at"]) for r in rows),
        unique_urls=len(rows), distinct_ids=len(rows),
        excess_duplicates=manifest["excess_duplicates"],
        conflicts_excluded=len(manifest["excluded_conflicting_ids"]),
        exact_text_repeats=n_dup["text"], exact_thumbnail_repeats=n_dup["image"],
        text_rows=sum(bool(r["text_hash"]) for r in rows), thumbnail_rows=len(appearance),
        group_count=len({root(h) for h in handles}),
        definitions=dict(Counter(r["engagement_basis"] for r in labeled)),
        panel_sha256=digest(PANEL), thumbnail_sha256=digest(THUMBS) if THUMBS.exists() else None,
    )


def folds(rows, scheme):
    if scheme == "chronology":
        test = [r for r in rows if r["published_at"] >= CUT]
        held_out = {r["group"] for r in test}
        train = [r for r in rows if r["published_at"] < CUT and r["group"] not in held_out]
        require(max(r["published_at"] for r in train) < min(r["published_at"] for r in test), "Look-ahead")
        yield train, test
    else:
        for group, test in sorted(keyed(rows, "group").items()):
            yield [r for r in rows if r["group"] != group], test


def ridge(train, target, modality):
    """Exploratory surrogate. Contrast each modality against the exact same rows."""
    def features(row):
        x = [float(row["platform"] == "tiktok")]
        if modality in ("text", "text_visual"):
            x.extend([np.log1p(row["text_words"]), np.log1p(row["hashtags_count"]), float(row["text_question"])])
        if modality in ("visual", "text_visual"):
            x.extend(row["appearance"][k] for k in ["brightness", "contrast", "chroma"])
        return x

    X = np.array([features(r) for r in train])
    y = np.array([r["engagement_rate"] for r in train])
    # Folds with a constant input cannot identify that coefficient.
    mu = X.mean(axis=0)
    scale = X.std(axis=0)
    scale[scale < 1e-10] = 1
    Z = (X - mu) / scale
    weights = np.linalg.solve(Z.T @ Z + PENALTY * np.eye(Z.shape[1]), Z.T @ (y - y.mean()))
    return float(np.clip(y.mean() + ((np.array(features(target)) - mu) / scale) @ weights, 0, 1))


def infer(train, target, scheme):
    """Only platform, panel assignment and exclusion identifiers enter the core target."""
    pool = sorted((r for r in train if r["platform"] == target["platform"]), key=lambda r: r["id"])
    # Apply the same 16-row retrieval limit as published reports. With no raw
    # footage or OCR, rows matching a topic and platform tie and sort by ID.
    refs = [{k: r[k] for k in ("id", "platform", "creator", "views", "engagement_rate", "engagement_basis")}
            for r in pool[:16]]
    asset = dict(id=target["id"], context=dict(platform=target["platform"]), features={},
                 evidence=dict(status="reports", records=refs))
    prior = benchmark(asset)
    require(prior["metric"] in ("engagement_rate", "assumed"), "Unexpected outcome definition")
    require(set(prior["reference_ids"]) <= {r["id"] for r in train}, "Leaked evidence")
    scores, counts = [], {}
    for seed in SEEDS:
        result = list(simulate(asset, seed, AGENTS, emit_agents=False))[-1]["result"]
        require(result["model"] == prior and result["watches"] > 0, "Inconsistent simulator prior")
        interactions = result["likes"] + result["comments"] + result["shares"]
        counts.update({f"acts_{seed}": interactions, f"watches_{seed}": result["watches"]})
        scores.append(interactions / result["watches"])
    base = median(r["engagement_rate"] for r in train)
    item = dict(
        scheme=scheme, topic=target["topic"], id=target["id"], group=target["group"],
        handle=target["handle"], platform=target["platform"], published_at=target["published_at"],
        n_train=len(train), platform_train=len(pool), empirical_n=prior["reference_count"],
        reference_ids="|".join(prior["reference_ids"]), observed=target["engagement_rate"],
        report_median=base, platform_median=median(r["engagement_rate"] for r in pool) if pool else base,
        prior=prior["prior_rate"], simulation=float(np.mean(scores)), **counts,
    )
    for name, keys in [("text", ["text_hash"]), ("visual", ["appearance"]),
                       ("text_visual", ["text_hash", "appearance"])]:
        sub = [r for r in train if all(r[k] for k in keys)]
        can_fit = all(target[k] for k in keys) and len(sub) >= 5 and len(keyed(sub, "group")) >= 3
        item[name + "_control"] = ridge(sub, target, "platform") if can_fit else None
        item[name] = ridge(sub, target, name) if can_fit else None
    return item


def paired(items, left, right):
    """Bootstrap whole creator components, preserving pairing and row weights."""
    by_group = list(keyed(items, "group").values())
    sizes = np.array([len(g) for g in by_group])
    sums = np.array([sum(abs(r[left] - r["observed"]) - abs(r[right] - r["observed"]) for r in g)
                     for g in by_group])
    idx = np.random.default_rng(BOOT_SEED).integers(len(by_group), size=(N_BOOT, len(by_group)))
    draws = 100 * sums[idx].sum(axis=1) / sizes[idx].sum(axis=1)
    return dict(delta_pp=float(100 * sums.sum() / sizes.sum()), ci95_pp=np.quantile(draws, [.025, .975]).tolist())


def mae(items, field):
    return 100 * sum(abs(r[field] - r["observed"]) for r in items) / len(items)


def ablate(items, name):
    valid = [r for r in items if r[name] is not None]
    if not valid:
        return {"n": 0}
    control = name + "_control"
    return dict(n=len(valid), creators=len(keyed(valid, "handle")), control_pp=mae(valid, control),
                augmented_pp=mae(valid, name), **paired(valid, name, control))


def assess(rows, scheme, all_predictions):
    predictions = []
    for train, test in folds(rows, scheme):
        require(train and test, "Empty fold")
        for key in ("id", "group", "handle"):
            require(not set(keyed(train, key)) & set(keyed(test, key)), f"Fold overlap in {key}")
        require(len({r["source"] for r in train + test}) == 1, "Different reports mixed")
        predictions.extend(infer(train, target, scheme) for target in test)
    require(len(predictions) == len(keyed(predictions, "id")), "Scored the same object twice")
    if scheme != "chronology":
        require(len(predictions) == len(rows), "Missed holdout")
    all_predictions.extend(predictions)
    metrics = dict(
        n=len(predictions), creators=len(keyed(predictions, "handle")), groups=len(keyed(predictions, "group")),
        empirical_n=sum(p["empirical_n"] > 0 for p in predictions),
        training_range=[min(r["n_train"] for r in predictions), max(r["n_train"] for r in predictions)],
        mae_pp={k: mae(predictions, k) for k in ["report_median", "platform_median", "prior", "simulation"]},
        prior_vs_platform=paired(predictions, "prior", "platform_median"),
        **paired(predictions, "simulation", "prior"),
    )
    return metrics, {name: ablate(predictions, name) for name in ("text", "visual", "text_visual")}


def summaries(result):
    audit, p, time = result["audit"], result["creator"][PRIMARY], result["chronology"]
    score = p["mae_pp"]
    a = result["ablations"]["Beauty"]["text"]
    b = result["ablations"][PRIMARY]["visual"]
    appearance = (f" Beverage thumbnail statistics changed error by {b['delta_pp']:+.2f} points on {b['n']} posts."
                  if b["n"] else " No usable beverage thumbnails.")
    lo, hi = p["ci95_pp"]
    details = [
        ("Dataset integrity", f"{audit['rows']} links from {audit['creators']} handles. Only {audit['labeled']} have engagement rates. Editorial selection favors standout posts."),
        ("Simple baselines", f"On {p['n']} beverage posts, mean absolute error was {score['prior']:.2f} percentage points for the contextual prior and {score['platform_median']:.2f} for the platform median."),
        ("Unseen creators", f"After excluding overlapping handles, {time['training_range'][0]} March beauty posts informed a test on {time['n']} later posts. Prior error was {time['mae_pp']['prior']:.2f} points."),
        ("Creative signals", f"Text statistics changed ridge error by {a['delta_pp']:+.2f} points on {a['n']} beauty posts.{appearance} These are exploratory proxies."),
        ("Simulation validity", f"Simulation changed beverage error by {p['delta_pp']:+.2f} points against the prior. The paired bootstrap interval spans {lo:+.2f} to {hi:+.2f}. No validated lift."),
    ]
    return [dict(id=f"E0{i}", title=t, detail=d, status="Measured" if i < 4 else "Exploratory")
            for i, (t, d) in enumerate(details, 1)]


def main():
    data, audit = read_panel()
    topics = keyed(data, "topic")
    report = dict(audit=audit, primary=PRIMARY, creator={}, ablations={},
                  config=dict(agents=AGENTS, seeds=SEEDS, bootstrap_draws=N_BOOT, bootstrap_seed=BOOT_SEED,
                              dates_split=CUT, ridge_penalty=PENALTY, reference_limit=16,
                              python=platform.python_version(), numpy=np.__version__,
                              code_sha256={p.name: digest(p) for p in [Path(__file__), ROOT/"lab/model.py",
                                             ROOT/"lab/simulation.py", ROOT/"lab/oasis_recsys.py"]}))
    predictions = []
    for topic, rows in sorted(topics.items()):
        print("Evaluating", topic, flush=True)
        report["creator"][topic], report["ablations"][topic] = assess(rows, "creator", predictions)
    report["chronology"], _ = assess(topics["Beauty"], "chronology", predictions)
    report["sensitivity"], _ = assess([r for r in topics[PRIMARY] if r["platform"] == "tiktok"],
                                      "tiktok_only", predictions)
    report["experiments"] = summaries(report)
    with (HERE / "predictions.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(predictions[0]))
        writer.writeheader()
        writer.writerows(predictions)
    report["predictions_sha256"] = digest(HERE / "predictions.csv")
    (HERE / "empirical.json").write_text(json.dumps(report, allow_nan=False, indent=2) + "\n")
    for exp in report["experiments"]:
        print(exp["id"], exp["detail"])


if __name__ == "__main__":
    main()
