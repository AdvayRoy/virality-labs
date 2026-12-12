"""NEURASCOPE. A robust contextual estimator and explicit synthetic response rules.

The coefficient tables are assumptions. The only fitted component is the
aggregate reference prior. No individual behavior labels are available.
"""
from collections import defaultdict
from dataclasses import dataclass
from math import isfinite, log
from statistics import median

import numpy as np

SEGMENTS = ("Fast scrollers", "Visual explorers", "Sound seekers", "Story followers", "Connectors")
# Five viewing styles. Columns correspond to the features in creative_vector.
WEIGHTS = np.array([
    [1.45,  0.72, 0.10, 0.18, 0.05,  0.80],
    [0.88,  1.25, 0.65, 0.08, 0.02,  0.15],
    [0.53,  0.18, 0.04, 1.50, 0.16,  0.04],
    [0.46, -0.34, 0.08, 0.28, 1.18, -0.32],
    [0.70,  0.46, 0.14, 0.25, 0.58,  0.11],
])
BASE_RATE = 0.06
LIKE_FRACTION = 0.70


def _number(value) -> bool:
    return type(value) in (float, int) and isfinite(value)


def _rate(record: dict, metric: str) -> float | None:
    views = record.get("views")
    if not _number(views) or views < 100:
        return None
    rate = record.get("engagement_rate")
    if metric == "likes_per_view":
        likes = record.get("likes")
        rate = likes / views if _number(likes) else None
    return float(rate) if _number(rate) and 0 <= rate <= 1 else None


def benchmark(asset: dict) -> dict:
    """Fit to comparable rows only. Evaluation callers must pass training rows only."""
    context = asset.get("context", {})
    platform = str(context.get("platform") or "").lower()
    evidence = asset.get("evidence", {})
    prior = BASE_RATE
    output = {
        "name": "NEURASCOPE", "version": "1.0",
        "basis": "Assumed response rates", "metric": "assumed",
        "reference_count": 0, "creator_count": 0, "reference_ids": [],
        "empirical_rate": None, "prior_rate": prior, "reference_weight": 0.0,
        "duration_reference": None,
    }
    for metric in ("engagement_rate", "likes_per_view"):
        ids, rates, definitions = set(), defaultdict(list), set()
        for record in evidence.get("records", []):
            rid = str(record.get("id") or "")
            creator = str(record.get("creator") or "").strip().lstrip("@").casefold()
            if (not rid or rid in ids or rid == asset.get("id") or not creator
                    or not platform or str(record.get("platform", "")).lower() != platform
                    or not record.get("matched_topic", True)):
                continue
            rate = _rate(record, metric)
            if rate is None:
                continue
            rates[creator].append(rate)
            definitions.add(str(record.get("engagement_basis") or "unspecified"))
            ids.add(rid)
        if len(ids) < 5 or len(rates) < 3:
            continue
        # One vote per creator prevents prolific authors dominating a small pool.
        observed = median(median(values) for values in rates.values())
        target = observed if metric == "engagement_rate" else observed / LIKE_FRACTION
        weight = len(rates) / (len(rates) + 8)
        if evidence.get("status") == "reports":
            weight = min(weight, 0.5)
        prior = BASE_RATE + weight * (min(target, 0.25) - BASE_RATE)
        label = "reported engagement" if metric == "engagement_rate" else "likes per view"
        output.update({
            "basis": f"Oriane · {label} by creator", "metric": metric,
            "reference_count": len(ids), "creator_count": len(rates),
            "reference_ids": sorted(ids), "empirical_rate": observed,
            "reference_weight": weight, "definitions": sorted(definitions),
        })
        break

    # Optional contextual reference fixed at the original video's duration band.
    # No stratum counts are published. Never infer a pooled rate from these figures.
    duration = evidence.get("duration_reference") or {}
    pair = [duration.get("red_bull"), duration.get("monster")]
    if duration.get("band") and all(_number(r) and 0 <= r <= 1 for r in pair):
        midpoint = sum(pair) / 2
        prior = 0.5 * prior + 0.5 * min(midpoint, 0.25)
        output["duration_reference"] = {
            "band": duration["band"], "midpoint": midpoint, "source": duration.get("source"),
        }
        output["basis"] = ("Oriane · duration band + creator rates" if output["reference_count"]
                           else "Oriane · duration band + assumptions")
        if output["metric"] == "assumed":
            output["metric"] = "duration_band"
    output["prior_rate"] = float(prior)
    return output


def creative_vector(features: dict) -> np.ndarray:
    """Centered channels. A missing measurement adds zero to viewer preferences."""
    def centered(key: str, center: float = 0.5) -> float:
        value = features.get(key)
        return min(1.0, max(0.0, value)) - center if _number(value) else 0.0

    duration = features.get("duration")
    seconds = duration if _number(duration) and duration > 0 else None
    brevity = np.clip(log(20 / seconds) / 3, -0.5, 0.5) if seconds else 0.0
    light = 0.25 - abs(centered("brightness")) if _number(features.get("brightness")) else 0.0
    # Word density is a coarse structure proxy. An absent transcript is unknown.
    # Reference trials carry a pre-excerpt count. An older saved excerpt cannot
    # establish full text density. Local uploads still use their own extraction.
    if "word_count" in features:
        count = features["word_count"]
        words = count if type(count) is int and count > 0 else 0
    else:
        words = len((features.get("transcript") or "").split()) + len((features.get("ocr") or "").split())
    density = min(words / (seconds * 3), 1.0) - 0.5 if words and seconds else 0.0
    pace = 0.65 * centered("motion", 0.35) + 0.35 * centered("cut_rate", 0.30)
    audio = -0.40 if features.get("has_audio") is False else centered("audio_energy", 0.4)
    return np.array([centered("hook"), pace, light, audio, density, brevity])


def sigmoid(value):
    return 1.0 / (1.0 + np.exp(-value))


@dataclass(frozen=True)
class Audience:
    affinity: np.ndarray
    watch_logit: np.ndarray
    engagement: np.ndarray
    sharing: np.ndarray
    activity: np.ndarray
    interest: np.ndarray

    @classmethod
    def sample(cls, rng, segment: np.ndarray, creative: np.ndarray):
        """Use the same latent traits for identical seeds across both edits."""
        n = len(segment)
        interest = rng.beta(2.2, 2.2, n)  # latent interest in the chosen topic
        preference = WEIGHTS[segment] + rng.normal(0, 0.18, (n, len(creative)))
        fit = np.sum(preference * creative, axis=1)
        affinity = sigmoid(3.6 * (interest - 0.5) + fit)
        attention = np.array([-0.45, 0.16, 0.0, 0.24, 0.07])[segment] + rng.normal(0, 0.37, n)
        watch_logit = 0.30 + attention + 2.6 * (affinity - 0.5) + 0.58 * creative[0]
        engagement = np.clip(rng.lognormal(-0.09, 0.42, n), 0.2, 3)
        sharing = np.array([0.72, 0.95, 0.86, 0.85, 1.92])[segment]
        sharing = np.clip(sharing * rng.lognormal(-0.10, 0.45, n), 0.15, 4)
        activity = rng.uniform(0.62, 1.38, n)
        return cls(affinity, watch_logit, engagement, sharing, activity, interest)

    def respond(self, ids, social, previous, memory, history, prior, share_scale):
        """Watch first, then at most one action conditional on watching.

        The four action probabilities are ordered like, save, comment, share.
        History suppresses duplicate actions on the same creative.
        """
        p_watch = sigmoid(self.watch_logit[ids] + 0.55 * social
                          + 1.30 * (memory - 0.5) - 0.72 * previous)
        response = (prior * self.engagement[ids] * np.exp(
            1.4 * (self.affinity[ids] - 0.5) + 0.30 * social - 0.25 * previous
        ))
        weights = np.tile([LIKE_FRACTION, 0.18, 0.10, 0.20], (len(ids), 1))
        weights[:, 3] *= self.sharing[ids] * share_scale
        probs = response[:, None] * weights * ~history
        probs /= np.maximum(1.0, probs.sum(axis=1, keepdims=True) / 0.95)
        return p_watch, probs
