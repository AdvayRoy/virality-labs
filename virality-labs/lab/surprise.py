"""One random Oriane post, with an official TikTok player and a dated comparison.

The browser may open TikTok's player. This service never fetches third-party
footage and never passes observed outcomes into a simulated audience.
"""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
import re
import secrets
import sqlite3

import httpx
import numpy as np

from . import benchmark, live, oriane

MAX_CREDITS = 48
RANKS = 50
AFTER = "2026-11-01"
TOPICS = ("Beverages", "Skincare")


def _comparison(row):
    """Compare a newer post with the earlier, frozen study population.

    Keep the exact same cohort for the median and rank. Rank counts compare
    integer ratios directly, so equal fractions stay tied after display rounding.
    """
    topic = row["topic"]
    seconds = round(row["duration"])
    periods = ["2026-08", "2026-10"]
    eligible = [p for p in benchmark.rows()
                if p["topic"] == topic and p["views"] >= 100 and p["window"] in periods]
    matched = [p for p in eligible if abs(p["duration"] - seconds) <= 3]
    duration_match = len(matched) >= 10
    posts = matched if duration_match else eligible
    if len(posts) < 10:
        raise oriane.OrianeError("The historical comparison has too few matching posts.")

    counts = [row.get(field) for field in ("likes", "comments", "shares")]
    historical = [(p["likes"] + p["comments"] + p["shares"], p["views"]) for p in posts]
    quartiles = np.quantile([k / v for k, v in historical], [.25, .5, .75]).tolist()
    observed = delta = ranking = None
    if None not in counts and row.get("views"):
        events, views = sum(counts), row["views"]
        observed = events / views
        delta = 100 * (observed - quartiles[1])
        below = sum(k * views < events * v for k, v in historical)
        tied = sum(k * views == events * v for k, v in historical)
        ranking = dict(below=below, tied=tied, above=len(posts)-below-tied,
                       percentile=100 * (below + tied / 2) / len(posts))

    return dict(topic=topic, window="both", periods=periods,
                scope="duration" if duration_match else "topic",
                lower=max(0, seconds - 3) if duration_match else None,
                upper=seconds + 3 if duration_match else None,
                n=len(posts), creators=len({p["creator"] for p in posts}),
                median_views=float(np.median([v for _, v in historical])),
                quartiles=quartiles, observed_rate=observed, delta_pp=delta,
                empirical_rank=ranking,
                metric="Likes, comments and shares per view",
                limitation="Historical post medians only. Post age, creators and search filters can differ.")


def _draw(api):
    # Keep the actual topic definitions aligned with the two historical searches.
    manifest = json.loads((oriane.ROOT/"data/oriane_study_manifest.json").read_text())
    topic = secrets.choice(TOPICS)
    terms = manifest["terms"][topic]
    offset = secrets.randbelow(RANKS)
    body = oriane._filter("tiktok", caption={"includesExactly":{"values":terms,"operator":"or"}},
                          hasTranscript=True, hasMediaFrames=True, viewsCount={"min":100},
                          publishedAt={"after":AFTER})
    api.cache_scope = "surprise-" + secrets.token_hex(16)
    page = api.run(oriane.Request(operation="contents/search", filters=body,
                                  projection="full", limit=1, offset=offset))
    if not page["rows"]:
        raise oriane.OrianeError(f"No usable post at the sampled rank. Oriane charged {api.charged} credits.")
    row = page["rows"][0]
    try:
        stamp = datetime.fromisoformat(row["published_at"]).astimezone(timezone.utc)
        newer = stamp.date().isoformat() >= AFTER
    except (TypeError, ValueError, OverflowError):
        newer = False
    clip = row["platform_id"]
    if (not newer or row["platform"] != "tiktok" or not re.fullmatch(r"[0-9]{15,22}", clip)
            or not row["creator"] or not row["duration"] or (row["views"] or 0) < 100):
        raise oriane.OrianeError(f"The sampled post lacked eligible metadata. Oriane charged {api.charged} credits.")
    row.update(topic=topic, matched_topic=True, reasons=["Oriane caption match"])
    # Construct the official iframe path from the validated public numeric ID.
    # https://developers.tiktok.com/docs/en/embed-player
    return dict(status="live", record=row, embed_url=f"https://www.tiktok.com/player/v1/{clip}",
                baseline=_comparison(row), retrieved_at=page["provenance"]["retrieved_at"],
                credits_consumed=api.charged, cached=False, partial=page["provenance"]["partial"],
                rank=offset+1, detail=(
                    f"Random rank {offset+1} among the latest {RANKS} qualifying {topic.lower()} search "
                    "positions on TikTok. The search requires 100+ views, a transcript and indexed frames "
                    "from November 2026 onward. Playback depends on TikTok."))


def surprise():
    """One fresh billable request at most. The normal app wallet and ledger apply."""
    if not oriane.configured():
        raise oriane.OrianeError("Oriane access is not configured.")
    try:
        oriane.STORE.mkdir(parents=True, mode=0o700, exist_ok=True)
        headers = {"Authorization":"Bearer " + os.environ["ORIANE_API_KEY"].strip()}
        with live._LOCK, httpx.Client(base_url=oriane.HOST, headers=headers, timeout=18,
                                      trust_env=False, follow_redirects=False) as client, \
                closing(sqlite3.connect(oriane.STORE/"oriane.sqlite", timeout=8)) as db:
            return _draw(live.Search(client, db, per_run=MAX_CREDITS))
    except oriane.OrianeError:
        raise
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, sqlite3.Error, httpx.HTTPError):
        raise oriane.OrianeError("Unable to verify the sampled post. Check Oriane access and the local study.") from None
