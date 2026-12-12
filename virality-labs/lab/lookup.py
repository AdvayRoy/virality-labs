"""Look up one canonical TikTok video through Oriane, without fetching the pasted URL."""
from contextlib import closing
from datetime import datetime, timezone
from functools import lru_cache
import json
import os
import re
import secrets
import sqlite3
import time

import httpx

from . import live, oriane, outcomes, surprise

MAX_CREDITS = 48
TTL_SECONDS = 15 * 60


@lru_cache(maxsize=1)
def _phrases():
    manifest = json.loads((oriane.ROOT/"data/oriane_study_manifest.json").read_text())
    return {topic: re.compile(r"(?<!\w)(?:" + "|".join(map(re.escape, manifest["terms"][topic])) + r")(?!\w)")
            for topic in surprise.TOPICS}


def _topic(caption):
    """Use the study's exact caption terms. Decline ambiguous or mixed topics."""
    if not isinstance(caption, str) or not caption:
        return "Other"
    text = live._excerpt(caption, len(caption)).casefold()
    text = re.sub(r"@[\w.-]+", " ", text)
    text = re.sub(r"\b(?:(?:baking|washing) soda|soda (?:bread|ash|crystals))\b", " ", text)
    matches = [topic for topic, pattern in _phrases().items() if pattern.search(text)]
    return matches[0] if len(matches) == 1 else "Other"


class _Search(live.Search):
    @staticmethod
    def decode_content(raw, projection):
        row = live.Search.decode_content(raw, projection)
        if row is not None:
            # Classify before the display excerpt is shortened. Only the label
            # is retained. A username, title or unrelated transcript is not a caption.
            row["topic"] = _topic(raw.get("caption"))
        return row


def _scope(api, request, now):
    """Give a request one rolling 15-minute ledger key, even across restarts.

    The short-lived index stores no URL, handle or copy of the result. A second
    request after an ambiguous timeout sees the existing reservation.
    """
    key = oriane._sha(["lookup-v1", api.workspace, request.model_dump()])
    with api.db:
        api.db.execute("BEGIN IMMEDIATE")
        api.db.execute("CREATE TABLE IF NOT EXISTS lookup_cache "
                       "(key TEXT PRIMARY KEY, scope TEXT NOT NULL, expires REAL NOT NULL)")
        api.db.execute("DELETE FROM lookup_cache WHERE expires <= ?", (now,))
        hit = api.db.execute("SELECT scope FROM lookup_cache WHERE key=?", (key,)).fetchone()
        if hit:
            return hit[0]
        scope = "lookup-v1-" + secrets.token_hex(16)
        api.db.execute("INSERT INTO lookup_cache VALUES(?,?,?)", (key, scope, now + TTL_SECONDS))
        return scope


def _eligibility(row):
    if row["topic"] not in surprise.TOPICS:
        return "The caption does not identify a single supported study topic."
    if not row.get("duration") or not re.fullmatch(r"[0-9]{15,22}", row["platform_id"]):
        return "The trial requires a measured duration and a supported TikTok video ID."
    try:
        stamp = datetime.fromisoformat(row.get("published_at"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        recent = stamp.astimezone(timezone.utc).date().isoformat() >= surprise.AFTER
    except (TypeError, ValueError, OverflowError):
        recent = False
    if not recent:
        return "The comparison requires a publication date in November 2026 or later."
    if (row.get("views") or 0) < 100:
        return "The historical comparison requires at least 100 views."
    return ""


def _resolve(api, handle, platform_id):
    filters = oriane._filter(
        "tiktok",
        platformId={"includes":[{"platform":"tiktok", "platformId":platform_id}]},
        profileHandle={"exactMatch":{"values":[handle.casefold()]}},
    )
    request = oriane.Request(operation="contents/search", filters=filters, limit=1, projection="full")
    api.cache_scope = _scope(api, request, time.time())
    page = api.run(request)
    source = api.log[-1]
    rows = page["rows"]
    charge = f" This request used {api.charged} Oriane credits."
    if not rows:
        raise oriane.OrianeError("Oriane could not find this public video. Check the full post link." + charge)
    row = rows[0]
    if (row["platform"] != "tiktok" or row["platform_id"] != platform_id
            or row["creator"].casefold() != handle.casefold()):
        raise oriane.OrianeError("The indexed video ID or creator differs from the pasted link." + charge)

    reason = _eligibility(row)
    if reason:
        row["topic"] = "Other"
    row.update(matched_topic=not reason, reasons=["Verified video ID and creator handle"])
    baseline = None if reason else surprise._comparison(row)
    detail = "Cached Oriane lookup. " if source["cached"] else "Live Oriane lookup. "
    detail += "The video ID and public creator handle match the link. "
    detail += reason or "The caption matches the historical " + row["topic"].lower() + " search."
    return dict(status="live", source="lookup", record=row, baseline=baseline,
                embed_url=f"https://www.tiktok.com/player/v1/{platform_id}",
                retrieved_at=source["retrieved_at"], cached=source["cached"],
                partial=source["partial"], credits_consumed=api.charged,
                trial_eligible=not reason, trial_reason=reason, detail=detail)


def lookup(url: str) -> dict:
    """Return a Surprise-compatible public reference. Only exact ID/handle reach Oriane."""
    if not isinstance(url, str) or re.search(r"[\x00-\x1f\x7f]", url.strip()):
        raise ValueError("Paste a full TikTok video link.")
    handle, platform_id = outcomes.parse_link(url)
    if not oriane.configured():
        raise oriane.OrianeError("Configure Oriane to look up a public post.")
    try:
        oriane.STORE.mkdir(parents=True, mode=0o700, exist_ok=True)
        headers = {"Authorization": "Bearer " + os.environ["ORIANE_API_KEY"].strip()}
        with live._LOCK, httpx.Client(base_url=oriane.HOST, headers=headers, timeout=18,
                                      follow_redirects=False, trust_env=False) as client, \
                closing(sqlite3.connect(oriane.STORE/"oriane.sqlite", timeout=8)) as db:
            return _resolve(_Search(client, db, per_run=MAX_CREDITS), handle, platform_id)
    except oriane.OrianeError:
        raise
    except (OSError, TypeError, ValueError, AttributeError, KeyError, IndexError, sqlite3.Error, httpx.HTTPError):
        raise oriane.OrianeError("Could not verify the post. Check Oriane access and try again later.") from None
