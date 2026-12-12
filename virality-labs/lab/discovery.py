"""One bounded Oriane search for public TikTok videos, before an upload."""
from contextlib import closing
from datetime import datetime
import os
import re
import sqlite3
import time
import unicodedata

import httpx

from . import live, lookup, oriane, outcomes

MAX_CREDITS = 40
LIMIT = 20
TTL_SECONDS = lookup.TTL_SECONDS
FIELDS = {"caption": "Caption", "transcript": "Transcript", "onScreenText": "On-screen text"}
MISSING_FIELDS = ("thumbnail", "caption", "published_at", "duration", "views", "likes",
                  "comments", "shares", "engagement_rate")


def _normalise(term, field):
    if not isinstance(field, str) or field not in FIELDS:
        raise ValueError("Choose caption, transcript or on-screen text.")
    if not isinstance(term, str) or any(unicodedata.category(c) in {"Cc","Cf","Cs"} for c in term):
        raise ValueError("Enter a phrase on one line.")
    phrase = " ".join(unicodedata.normalize("NFKC", term).split())
    if not 2 <= len(phrase) <= 80 or not any(c.isalnum() for c in phrase):
        raise ValueError("Use 2 to 80 characters and include a letter or number.")
    if re.search(r"@|://|www\.|\b[\w-]+\.[a-z]{2,}(?:\b|/)|\d[\d ().-]{7,}\d", phrase, re.I):
        raise ValueError("Use a public search phrase without links, handles or contact details.")
    return phrase


class _Discovery(oriane.Oriane):
    @staticmethod
    def decode_content(raw, projection):
        """Persist only public post metadata, even if the provider adds fields."""
        content = oriane.Content.model_validate(raw)
        if content.platform != "tiktok":
            return None
        row = content.public()
        if not row:
            return None
        _, video_id = outcomes.parse_link(row["url"])
        if row.get("published_at"):
            try:
                datetime.fromisoformat(row["published_at"])
            except ValueError:
                row["published_at"] = None
        if not row.get("duration"):
            row["duration"] = None
        if row["thumbnail"] and re.search(r"[\s\\?#]", row["thumbnail"]):
            row["thumbnail"] = None
        # Recompute the same documented numerator across all results. Do not
        # substitute provider percentages, saves or a default zero for missing data.
        counts = (row["likes"], row["comments"], row["shares"])
        events = sum(counts) if None not in counts else None
        rate = events / row["views"] if events is not None and row["views"] else None
        public = {key: row[key] for key in (
            "id", "url", "platform", "creator", "thumbnail", "source", "published_at",
            "duration", "views", "likes", "comments", "shares", "followers")}
        return dict(**public, caption=live._excerpt(row["caption"], 220),
                    platform_id=video_id, projection=projection, interactions=events,
                    engagement_rate=rate, engagement_basis="interactions_per_view" if rate is not None else None)


def _summarize(rows, term, field):
    """Deduplicate on public video ID and compare the same subset for both medians."""
    records, seen = [], set()
    for row in rows:
        if row["platform_id"] in seen:
            continue
        seen.add(row["platform_id"])
        eligible = (row["views"] or 0) >= 100 and row["engagement_rate"] is not None
        records.append(dict(row, topic=FIELDS[field] + " · " + term, eligible=eligible, rank=None,
                            reasons=["Oriane " + FIELDS[field].lower() + " search"]))
    cohort = [r for r in records if r["eligible"]]
    creators = len({r["creator"].casefold() for r in cohort})
    bench = dict(count=len(cohort), creators=creators,
                 median_views=oriane._median(r["views"] for r in cohort),
                 median_engagement=oriane._median(r["engagement_rate"] for r in cohort))
    if len(cohort) >= 5 and creators >= 3:
        for r in cohort:
            # Competition ranks (1, 1, 3). Compare integer ratios to preserve exact ties.
            r["rank"] = 1 + sum(p["interactions"] * r["views"] > r["interactions"] * p["views"]
                                for p in cohort)
    missing = {key: sum(r.get(key) in (None, "") for r in records) for key in MISSING_FIELDS}
    stats = dict(usable=len(records), creators=len({r["creator"].casefold() for r in records}),
                 eligible=len(cohort), images=len(records) - missing["thumbnail"], missing=missing)
    # Prefer image-backed examples for browsing, preserving provider order in each group.
    records.sort(key=lambda r: not r["thumbnail"])
    return records, bench, stats


def _search(api, term, field):
    filters = oriane._filter("tiktok", **{field:{"includesExactly":{"values":[term], "operator":"or"}}})
    request = oriane.Request(operation="contents/search", filters=filters, projection="basic", limit=LIMIT)
    # The rolling cache index is keyed by workspace and complete request. Its
    # fingerprint includes the field and projection. No raw search phrase is stored.
    api.cache_scope = lookup._scope(api, request, time.time())
    page = api.run(request)
    source = api.log[-1]
    records, benchmark, analysis = _summarize(page["rows"], term, field)
    analysis["returned"] = page["count"]
    provenance = {key:source[key] for key in ("operation", "projection", "retrieved_at",
                  "cached", "returned", "partial", "credits")}
    provenance.update(usable=len(records), label="TikTok · " + FIELDS[field])
    detail = ("Cached Oriane search. " if source["cached"] else "Live Oriane search. ")
    if source["partial"]:
        detail += "Oriane returned partial results. "
    if records:
        detail += ("Latest TikTok matches, thumbnails first. Medians use posts with 100+ views "
                   "and complete likes, comments and shares. Rates divide their sum by views. "
                   "Post ages vary. This page describes a selected sample.")
    elif page["count"]:
        detail += "No usable TikTok video links in this result. Try a different phrase."
    else:
        detail += "No indexed TikTok videos matched. Try a different field or phrase."
    return dict(status="live" if records else "empty", term=term, field=field, records=records,
                benchmark=benchmark, analysis=analysis, credits_consumed=api.charged,
                retrieved_at=source["retrieved_at"], cached=source["cached"], partial=source["partial"],
                detail=detail, provenance=[provenance])


def search(term: str, field: str) -> dict:
    """Return a single page. Any full projection requires a separate explicit lookup."""
    term = _normalise(term, field)
    if not oriane.configured():
        raise oriane.OrianeError("Configure Oriane to search public videos.")
    try:
        oriane.STORE.mkdir(parents=True, mode=0o700, exist_ok=True)
        headers = {"Authorization": "Bearer " + os.environ["ORIANE_API_KEY"].strip()}
        with live._LOCK, httpx.Client(base_url=oriane.HOST, headers=headers, timeout=18,
                                      follow_redirects=False, trust_env=False) as client, \
                closing(sqlite3.connect(oriane.STORE/"oriane.sqlite", timeout=8)) as db:
            return _search(_Discovery(client, db, per_run=MAX_CREDITS), term, field)
    except oriane.OrianeError:
        raise
    except (OSError, TypeError, ValueError, AttributeError, KeyError, IndexError, sqlite3.Error, httpx.HTTPError):
        raise oriane.OrianeError("Could not verify the search. Check Oriane access and try again later.") from None
