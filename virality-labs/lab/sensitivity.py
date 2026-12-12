"""Matched sensitivity checks using only the two cuts and their frozen evidence."""
from statistics import mean

from .decision import LABELS, measure
from .model import benchmark, creative_vector
from .simulation import simulate


def _opening(asset, scale):
    # In creative_vector the opening is centered on 0.5. Setting its centered
    # value to zero (or reversing it) affects both affinity and the watch logit.
    # Missing measurements contribute zero in every condition.
    features = asset["features"]
    hook = 0.5 + scale * float(creative_vector(features)[0])
    return {**asset, "features": {**features, "hook": hook}}


def _trial(asset, seed, population, social):
    for packet in simulate(asset, seed, population, social_scale=social, emit_agents=False):
        if packet["type"] == "complete":
            result = packet["result"]
            if not result["exposures"]:
                raise ValueError("A rate requires at least one exposure.")
            return result
    raise ValueError("Incomplete simulation.")


def check_pair(a: dict, b: dict, run: dict) -> dict:
    """Use decision.decide's cuts, objective and seed schedule, without writing state.

    Original and revised are mean rates per exposure, including repeat exposures.
    Each seed has equal weight. delta_pp is revised minus original in percentage
    points. Pairs contain [seed, original rate, revised rate] for the selected
    objective. All three metric deltas use the same draws and exposure counts.
    """
    if (not a.get("id") or b.get("parent_id") != a["id"]
            or a.get("context") != b.get("context") or a.get("evidence") != b.get("evidence")
            or benchmark(a) != benchmark(b)):
        raise ValueError("Cuts need the same context and references.")
    edit = b.get("edit") or {}
    if (run.get("asset_id", a["id"]) != a["id"] or run.get("status", "complete") != "complete"
            or ("id" in run and edit.get("simulation_id", run["id"]) != run["id"])):
        raise ValueError("The original run must match the edit.")
    objective = a.get("context", {}).get("objective")
    if objective not in LABELS:
        raise ValueError("Unknown comparison objective.")
    seed, population = run.get("seed"), run.get("population")
    if type(seed) is not int or not 0 <= seed < 2**53:
        raise ValueError("Invalid seed.")
    if type(population) is not int or not 100 <= population <= 100_000:
        raise ValueError("Invalid population.")
    n = 30 if population <= 10_000 else 10
    original, revised = [cut["features"].get("extractors", {}) for cut in (a, b)]
    warning = any(original.get(k) != revised.get(k) or original.get(k) == "failed"
                  for k in ("speech", "ocr"))

    aim = edit.get("audience_test") or {}
    target = aim.get("audience")
    metric_key = {"watch":"retention","shares":"shares","engagement":"engagement"}.get(aim.get("goal"))
    def target_rate(result):
        row = result if target == "All viewers" else next(
            (s for s in result["segments"] if s["name"] == target), None)
        return measure(row, metric_key) if row and row["exposures"] else None

    cases = []
    hashes = {}
    stored = run.get("result") or {}
    for key, label, opening, social in (
        ("baseline", "Default model", 1, 1),
        ("no_opening", "No opening response", 0, 1),
        ("no_social", "No peer delivery", 1, 0),
        ("reverse_opening", "Reversed opening response", -1, 1),
    ):
        cuts = (a, b) if opening == 1 else (_opening(a, opening), _opening(b, opening))
        rates = {metric: [] for metric in LABELS}
        matched = []
        for i in range(n):
            current = (seed + i) % (2**53)
            x, y = [_trial(cut, current, population, social) for cut in cuts]
            expected = hashes.setdefault(current, x["population_hash"])
            if x["population_hash"] != expected or y["population_hash"] != expected:
                raise ValueError("Population mismatch.")
            if key == "baseline" and i == 0 and any(
                    stored[k] != x[k] for k in ("population_hash", "exposures", "watches",
                                               "likes", "saves", "comments", "shares") if k in stored):
                raise ValueError("The saved original does not reproduce.")
            if target and metric_key:
                a_rate, b_rate = target_rate(x), target_rate(y)
                if a_rate is not None and b_rate is not None:
                    matched.append([current, a_rate, b_rate])
            for metric, rows in rates.items():
                rows.append([current, measure(x, metric), measure(y, metric)])
        left = {m: mean(x for _, x, _ in rows) for m, rows in rates.items()}
        right = {m: mean(y for _, _, y in rows) for m, rows in rates.items()}
        delta = {m: (right[m] - left[m]) * 100 for m in rates}
        pairs = rates[objective]
        wins = sum(y > x for _, x, y in pairs)
        losses = sum(y < x for _, x, y in pairs)
        cases.append(dict(id=key, label=label, original=left[objective], revised=right[objective],
                          delta_pp=delta[objective], wins=wins, losses=losses, ties=n - wins - losses,
                          pairs=pairs, watch_pp=delta["retention"], share_pp=delta["shares"],
                          engagement_pp=delta["engagement"]))
        if len(matched) == n:
            # Exclude seeds used to choose the opening from the confirmation set.
            held = [p for p in matched if p[0] not in {
                (aim["seed"] + j) % 2**53 for j in range(aim["seeds"])}]
            if held:
                av = mean(r[1] for r in held)
                bv = mean(r[2] for r in held)
                cases[-1]["target"] = dict(audience=target, metric=LABELS[metric_key],
                    original=av, revised=bv, delta_pp=(bv-av)*100, pairs=held,
                    wins=sum(y > x for _,x,y in held), seeds=len(held))
    return dict(metric=LABELS[objective], objective=objective, seed=seed, seeds=n,
                population=population, extraction_warning=warning, cases=cases,
                limitation="Rates use simulated exposures, including repeats. Reversing the opening response tests an extreme assumption. Real viewer response remains unknown.")
