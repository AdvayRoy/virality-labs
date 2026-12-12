"""Paired opening sensitivity using normalized source windows, without rendering edits."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import file_digest
from math import floor, isfinite
import re
from statistics import mean

import numpy as np

from . import editing, media, simulation

WINDOW = 2
MAX_START = 5
MAX_CHOICES = 5


def _series(path, has_audio):
    """Use media.descriptors' RGB and PCM conventions, bounding both streams to 7s."""
    cmd = media.decode(path)
    cmd[cmd.index("-t")+1] = str(MAX_START + WINDOW)
    streams = [[*cmd, "-an", "-vf", f"fps={media.RATE},scale=180:180:flags=area",
                "-pix_fmt", "rgb24", "-f", "rawvideo", "-"]]
    if has_audio:
        streams.append([*cmd, "-vn", "-ac", "1", "-ar", "16000", "-f", "s16le", "-"])
    # One decode per track for every candidate, including the baseline.
    with ThreadPoolExecutor(max_workers=2) as pool:
        raw, *audio = pool.map(media.execute, streams)
    rgb = np.frombuffer(raw, np.uint8).reshape(-1, *media.SHAPE, 3)
    gray = (rgb @ np.array([.2126, .7152, .0722], np.float32)) / 255
    contrast = gray.std(axis=(1, 2))
    diff = np.abs(np.diff(gray, axis=0)).mean(axis=(1, 2))
    motion = np.clip(np.r_[0, diff]*3.8, 0, 1)
    power = np.zeros(len(rgb))
    if has_audio:
        pcm = np.frombuffer(audio[0], dtype="<i2").astype(np.float32) / 32768
        for i in range(len(rgb)):
            chunk = pcm[i*16000//media.RATE:(i+1)*16000//media.RATE]
            if len(chunk):
                power[i] = np.clip(np.sqrt(np.mean(chunk**2))*5, 0, 1)
    return motion, contrast, power


def _windows(path, features):
    motion, contrast, power = _series(path, features["has_audio"])
    duration = features["duration"]
    if not len(power) or abs(len(power)/media.RATE - min(duration, MAX_START+WINDOW)) > .8:
        raise media.MediaError("Incomplete source for the opening comparison.")
    limit = max(0, min(len(power) - media.RATE*WINDOW,
                       floor(media.RATE * min(MAX_START, duration/2, duration-WINDOW))))
    scores = []
    for i in range(limit + 1):
        window = slice(i, i + media.RATE*WINDOW)
        movement = motion[window].copy()
        # A cut cannot inherit motion from the frame immediately before it.
        movement[0] = 0
        score = (.55 * movement.mean() + .25 * min(1, 3.5 * contrast[window].mean())
                 + .20 * power[window].mean())
        scores.append(round(float(score), 4))
    if scores[0] != features["hook"]:
        raise media.MediaError("Opening measurement changed. Analyze the source again.")
    return scores


def _select(scores, asset, result):
    """Select before simulation. Keep the proposed trim, then spaced activity peaks."""
    picks = [0]
    plan = editing.plan(asset, result)
    proposed = [plan["segments"][0]["start"]]
    proposed += [r.get("time") for r in asset.get("recommendations", [])
                 if r.get("title") == "Tighten the opening"]
    for t in proposed:
        if isinstance(t, (float, int)) and isfinite(t) and 0 < round(t*media.RATE) < len(scores):
            picks.append(round(t*media.RATE))
            break
    spacing = max(1, min(media.RATE, (len(scores)-1)//(MAX_CHOICES-1)))
    while len(picks) < MAX_CHOICES:
        distance = [min(abs(i-j) for j in picks) for i in range(len(scores))]
        remaining = [i for i, d in enumerate(distance) if d >= spacing]
        if not remaining:
            break
        picks.append(max(remaining, key=lambda i: (scores[i], distance[i])))
    return picks


def _trial(asset, seed, population):
    for packet in simulation.simulate(asset, seed, population, emit_agents=False):
        if packet["type"] == "complete":
            result = packet["result"]
            if not result["exposures"] or any(not s["exposures"] for s in result["segments"]):
                raise media.MediaError("Too few simulated exposures. Increase the audience size.")
            return result
    raise media.MediaError("The opening comparison did not finish.")


def audition(asset: dict, run: dict) -> dict:
    """Equal-weight paired rates per simulated exposure. Only features.hook varies."""
    uid = asset.get("id", "")
    seed, population = run.get("seed"), run.get("population")
    if (not re.fullmatch(r"[0-9a-f]{32}", uid) or run.get("asset_id") != uid
            or run.get("status") != "complete" or type(seed) is not int or not 0 <= seed < 2**53
            or type(population) is not int or not 100 <= population <= 100_000):
        raise media.MediaError("Use a completed simulation for this source.")
    path = media.STORE / uid / "video.mp4"
    if path.is_symlink() or path.parent.is_symlink() or not path.is_file():
        raise media.MediaError("The normalized source is unavailable.")
    with path.open("rb") as stream:
        if file_digest(stream, "sha256").hexdigest() != asset["sha256"]:
            raise media.MediaError("The normalized source has changed.")
    features = asset["features"]
    scores = _windows(path, features)
    stored = run.get("result") or {}
    starts = _select(scores, asset, stored)
    seeds = 5 if population <= 10_000 else 3
    trials = {}
    candidates = []
    for index in starts:
        hook = scores[index]
        # Identical rounded measurements have the exact same response.
        if hook not in trials:
            variant = {**asset, "features": {**features, "hook": hook}}
            trials[hook] = [_trial(variant, (seed+i) % 2**53, population) for i in range(seeds)]
        current, original = trials[hook], trials[scores[0]]
        if index == 0 and any(k in stored and stored[k] != original[0][k]
                              for k in ("population_hash", "exposures", "watches", "likes", "shares")):
            raise media.MediaError("The original run no longer reproduces. Run it again.")
        if any(c["population_hash"] != a["population_hash"] for c, a in zip(current, original)):
            raise media.MediaError("Audience changed across opening comparisons.")
        rates = [r["watches"]/r["exposures"] for r in current]
        base = [r["watches"]/r["exposures"] for r in original]
        segments = []
        for j in range(len(simulation.SEGMENTS)):
            pairs = [(c["segments"][j], a["segments"][j]) for c, a in zip(current, original)]
            segments.append(100 * mean(c["watches"]/c["exposures"] - a["watches"]/a["exposures"]
                                       for c, a in pairs))
        candidates.append(dict(start=round(index/media.RATE, 3), hook=hook,
                               watch_rate=mean(rates), delta_pp=100*(mean(rates)-mean(base)),
                               wins=sum(x > y for x, y in zip(rates, base)), segment_pp=segments))
    return dict(seed=seed, seeds=seeds, population=population, labels=list(simulation.SEGMENTS),
                candidates=candidates, limitation=(
                    "Only the opening activity score changes. Duration, other features and references "
                    "stay fixed. Simulated watch rates include repeat exposures. A rendered trim can "
                    "behave differently. Real viewer response is unknown."))
