"""Oriane evidence. Public report examples are kept distinct from account searches."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import sqlite3
import time
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
from statistics import median
from typing import Literal
from urllib.parse import urlsplit

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from data.oriane_appearance import closest

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / ".runtime"
HOST = "https://connect.oriane.xyz"
REPORTS = ROOT / "data/oriane.json"
BANDS = ROOT / "data/oriane_duration.json"
APPEARANCE = ROOT / "data/oriane_appearance.json"
PLATFORMS = Literal["instagram", "tiktok", "youtube"]
# Short, human-readable topic summaries of the published energy report captions.
# No original captions or unverified observations about the footage.
BEVERAGE_NOTES = {
    "tiktok_7646771110343609630": "Mini fridge project",
    "tiktok_7638132119553854741": "Reaction video",
    "tiktok_7647604352038784286": "Balboni reference",
    "tiktok_7647822153273920790": "Delivery service",
    "tiktok_7656107931729022222": "Korean coffee taste test",
    "tiktok_7653505213885648150": "Comedy sketch",
    "instagram_DaKYmgrRmow": "Competitive POV",
    "instagram_DZQEbgvRroH": "Football replay",
    "instagram_DanNcnMKbDc": "Outbreak announcement",
    "instagram_DbilEseBSRa": "Formula One and Snapchat",
    "instagram_DZDEvOTxmYq": "X Games",
}
TOPICS = {
    "Energy drinks": {"drink", "drinks", "energy", "soda", "beverage", "beverages", "cola", "lemonade",
                      "redbull", "monster", "mocktail", "coffee", "juice", "sparkling", "seltzer"},
    "Beauty": {"beauty", "cosmetics", "makeup", "lipstick", "skincare", "skin", "grwm", "dior"},
    "Fragrance": {"fragrance", "fragrances", "scent", "perfume", "parfum", "herrera"},
    "Dubai": {"dubai", "uae", "emirates", "travel", "tourism", "vacation", "hotels", "hospitality"},
    "Tech careers": {"tech", "technology", "recruitment", "software", "jobs", "hiring", "careers",
                     "recruiter", "resume", "interview", "career", "programming", "developer"},
}


def configured() -> bool:
    """Whether a credential was supplied. Only successful requests verify access."""
    return bool(os.environ.get("ORIANE_API_KEY", "").strip())


def _opted_in(name):
    return os.environ.get(name, "").lower() == 'true'


def _terms(text):
    return [s for s in dict.fromkeys(re.findall(r"[^\W\d_]{3,30}", str(text or "").casefold()))
            if s not in {"general", "the", "from", "and", "for", "with", "this", "that", "you", "your", "are"}]


def _median(values):
    keep = [v for v in values if v is not None]
    return median(keep) if keep else None


def _rank(rows, features, context, live, appearance=None):
    """Relevance only. View and engagement outcomes never enter this ranking."""
    category = set(_terms(context.get("category")))
    screen = set(_terms(features.get("ocr")))
    speech = set(_terms(features.get("transcript")))
    signals = screen | speech
    platform = context.get("platform")
    handle = (context.get("creator") or "").strip().lstrip("@").casefold()
    for row in rows:
        reasons = row.setdefault("reasons", [])
        topic = TOPICS.get(row["topic"], set())
        keywords = set(row.get("keywords", []))
        if live:
            keywords.update(_terms(row["caption"]))
        creator = handle and handle == row["creator"].casefold()
        category_match = bool(category & (topic | keywords))
        lexical = bool(signals & (keywords | topic))
        row["matched_topic"] = bool(category_match or lexical or (live and row.get("matched_topic")))
        score = 0
        if platform == row["platform"]:
            score += 4
            reasons.append("Same platform")
        if creator:
            score += 8
            reasons.append("Same creator")
        if category_match:
            score += 5
            reasons.append("Topic overlap")
        if row.get("language") and row["language"] == context.get("language"):
            score += 1
            reasons.append("Language match")
        if row["topic"] == "Dubai" and context.get("region") == "AE":
            reasons.append("Dubai reference")
            score += 1
        for terms, label in [(screen, "On-screen"), (speech, "Speech")]:
            if terms & keywords:
                score += 2
                reasons.append(label + " keywords")
            elif terms & topic:
                score += 1
                reasons.append(label + " topic")
        if row.get("duration") and abs(row["duration"] - features["duration"]) <= 3:
            score += 2
            reasons.append("Similar duration")
        visual = (appearance or {}).get(row["id"])
        if visual:
            # Visual similarity breaks ties within a topic, never defines a topic.
            row["appearance"] = visual
            reasons.append(f"Closest palette at {visual['time']:.1f}s")
            score += 0.9 * visual["intersection"]
        row["relevance"] = round(score, 4)
        row["reasons"] = list(dict.fromkeys(reasons))
    same = [r for r in rows if r["platform"] == platform]
    candidates = [r for r in same if r["matched_topic"] or (handle and r["creator"].casefold() == handle)]
    # Off-topic browsing is never a calibration sample.
    ranked = sorted(candidates or same, key=lambda r: (-r["relevance"], r["id"]))
    return ranked[:16]


def _package(records, detail, *, live=False, **extras):
    cohort = [r for r in records if r["matched_topic"]]
    status = ("live" if live else "reports") if records else "empty"
    benchmark = dict(count=len(cohort), median_views=_median(r.get("views") for r in cohort),
                     median_engagement=_median(r.get("engagement_rate") for r in cohort))
    return dict(status=status, detail=detail, records=records, benchmark=benchmark, **extras)


def _frames(features, folder):
    if folder:
        for frame in features.get("keyframes", []):
            name = Path(frame["url"]).name
            path = folder / name
            if (re.fullmatch(r"frame-\d+\.jpg", name) and not path.is_symlink()
                    and path.is_file() and path.stat().st_size <= 1_000_000):
                image = path.read_bytes()
                if image.startswith(b'\xff\xd8'):
                    yield frame, image


def published(features: dict, context: dict, message: str = "", folder: Path | None = None) -> dict:
    """No network. Report selection is editorial, useful for comparison only."""
    panel = json.loads(REPORTS.read_text())
    appearance = None
    if folder and APPEARANCE.is_file():
        descriptor = json.loads(APPEARANCE.read_text())
        if descriptor["panel_sha256"] == hashlib.sha256(REPORTS.read_bytes()).hexdigest():
            appearance = closest(((frame["time"], raw) for frame, raw in _frames(features, folder)),
                                 descriptor["records"])
    rows = _rank(panel, features, context, False, appearance)
    for row in rows:
        if row["id"] in BEVERAGE_NOTES:
            row["caption"] = row["caption"].split(" · ")[0] + " · " + BEVERAGE_NOTES[row["id"]]
    matched = [r for r in rows if r["matched_topic"]]
    extras = {}
    if any(r['topic'] == 'Energy drinks' for r in matched):
        refs = json.loads(BANDS.read_text())
        seconds = features['duration']
        index = 0 if seconds < 30 else 1 if seconds < 60 else 2 if seconds <= 90 else 3
        extras["duration_reference"] = {**refs, **refs["bands"][index]}
    if not rows:
        detail = "No examples for this platform in the published panel."
    elif not matched:
        detail = "Platform examples only. No topic match, so these clips do not inform the simulation."
    else:
        detail = f"{len(matched)} topic matches in curated reports. Selection favors standout posts."
    if any(r.get("rounded_counts") for r in rows):
        detail += " Some counts are rounded."
    return _package(rows, (message + " " + detail).strip(), **extras)


class Query(BaseModel):
    platform: PLATFORMS
    category: str = Field(default="", max_length=100)
    language: str = Field(default="", max_length=32)
    region: str = Field(default="", max_length=64)
    creator: str = Field(default="", max_length=160)


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operation: Literal["contents/search", "profiles/search", "assets"]
    filters: dict
    projection: Literal["basic", "default", "full"] = "basic"
    limit: int = Field(default=1, ge=1, le=100)
    offset: int = Field(default=0, ge=0, le=500)
    anchor: str | None = None
    sort: Literal["publishedAt:desc", "visualSimilarity:desc", "createdAt:desc"] = "publishedAt:desc"

    def parameters(self):
        if self.operation == "assets":
            return {}
        params = dict(limit=self.limit, offset=self.offset, sort=self.sort, projection=self.projection)
        if self.anchor:
            params["aiSearchAnchor"] = self.anchor
        return params

    @property
    def reason(self):
        if self.operation == "assets":
            return "create_asset"
        noun = self.operation.split("/")[0]
        return f"search_{noun}_{self.projection}"


class Price(BaseModel):
    reason: str
    unit: Literal["row", "call"]
    credits: int = Field(ge=1)


class Wallet(BaseModel):
    workspaceId: str
    allowanceBalance: int = Field(ge=0)


class Media(BaseModel):
    type: str
    duration: float | None = Field(None, ge=0, allow_inf_nan=False)
    transcript: str | None = None
    onScreenText: list[str] | None = None


Count = int | None


class Content(BaseModel):
    id: str = Field(pattern=r"^[A-Za-z0-9_-]{1,100}$")
    platform: PLATFORMS
    platformId: str = Field(pattern=r"^[\w-]{1,100}$")
    profileHandle: str = Field(pattern=r"^@?[\w.-]{1,100}$")
    format: Literal["video"]
    media: list[Media]
    title: str | None = None
    caption: str | None = None
    thumbnailMediaUrl: str | None = None
    publishedAt: str | None = None
    viewsCount: Count = Field(None, ge=0)
    likesCount: Count = Field(None, ge=0)
    commentsCount: Count = Field(None, ge=0)
    sharesCount: Count = Field(None, ge=0)
    profileFollowersCount: Count = Field(None, ge=0)
    interactionsCount: Count = Field(None, ge=0)
    engagementRatePerViews: float | None = Field(None, ge=0, allow_inf_nan=False)
    popularComments: list[dict] | None = None
    commentsGlobalSentimentPolarity: float | None = Field(None, ge=-1, le=1)
    audioTitle: str | None = None
    captionLanguage: str | None = None
    matchedQueries: list[str] | None = None

    def public(self):
        handle = self.profileHandle.lstrip('@')
        clip = self.platformId
        thumb = self.thumbnailMediaUrl or ""
        url = urlsplit(thumb)
        if url.scheme != "https" or url.query or url.fragment or url.netloc not in {
            "social-catalog-static.oriane.xyz", "oriane-contents.s3.us-east-1.amazonaws.com"
        }:
            thumb = None
        if self.platform == 'tiktok':
            link = f"https://www.tiktok.com/@{handle}/video/{clip}"
        elif self.platform == 'youtube':
            link = f"https://www.youtube.com/watch?v={clip}"
        else:
            # A numeric Instagram platform ID need not be a public shortcode.
            code = re.search(r"/instagram/([\w-]+)/", url.path) if thumb else None
            slug = code[1] if code else clip
            if slug.isdigit():
                return None
            link = f"https://www.instagram.com/reel/{slug}/"
        media = next((m for m in self.media if m.type == "video"), None)
        if not media:
            return None
        rate = self.engagementRatePerViews
        if rate is not None:
            rate /= 100
        elif self.viewsCount and self.interactionsCount is not None:
            rate = self.interactionsCount / self.viewsCount
        caption = re.sub(r"\S+@\S+\.\S+|https?://\S+", "", self.caption or self.title or "")
        matches = [s for s in self.matchedQueries or [] if s in {"Speech", "Screen", "Caption"}]
        return dict(id=self.id, url=link, creator=handle, platform=self.platform,
                    caption=caption[:220].strip(), topic="Oriane search", thumbnail=thumb,
                    source=HOST + "/rest/docs", published_at=self.publishedAt,
                    views=self.viewsCount, likes=self.likesCount, comments=self.commentsCount,
                    shares=self.sharesCount, followers=self.profileFollowersCount, duration=media.duration,
                    engagement_rate=rate, engagement_basis="interactions_per_view" if rate is not None else None,
                    language=self.captionLanguage, audio_title=(self.audioTitle or "")[:100],
                    comment_sentiment=self.commentsGlobalSentimentPolarity,
                    popular_comment_count=len(self.popularComments) if self.popularComments is not None else None,
                    keywords=_terms((media.transcript or "") + " " + " ".join(media.onScreenText or []))[:24],
                    reasons=matches)


class OrianeError(Exception):
    """Messages are safe for the client. Never expose headers or vendor response bodies."""


def _sha(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def _filter(platform, **fields):
    return {"operator": "and", "filters": {"platform": {"includes": [platform]},
            "format": {"includes": ["video"]}, **fields}}


def _content_query(query, features, *, localized=True):
    body = _filter(query.platform)
    terms = _terms(query.category)[:4]
    groups = []
    for field, name, extra in [("caption", "Caption", None), ("transcript", "Speech", "transcript"),
                               ("onScreenText", "Screen", "ocr")]:
        words = terms.copy()
        if extra and _opted_in("ORIANE_ALLOW_TEXT_SEARCH"):
            words.extend(_terms(features.get(extra))[:3])
        if words:
            groups.append({"name": name, "operator": "and",
                           "filters": {field: {"includesExactly": {"values": list(dict.fromkeys(words)), "operator": "or"}}}})
    queries = []
    if groups:
        queries.append({"operator": "or", "queries": groups})
    if localized:
        if re.fullmatch("[A-Za-z]{2}", query.region):
            body["filters"]["locationCountryCode"] = {"includes": [query.region.upper()]}
        if re.fullmatch("[a-z]{2}", query.language):
            queries.append({"operator": "or", "filters": {field: {"includes": [query.language]}
                            for field in ["captionLanguage", "transcriptLanguage"]}})
    if queries:
        body["queries"] = queries
    return body, bool(groups)


def retrieve(features: dict, context: dict, folder: Path) -> dict:
    if not configured():
        return published(features, context, folder=folder)
    try:
        query = Query.model_validate(context)
        STORE.mkdir(mode=0o700, parents=True, exist_ok=True)
        headers = {"Authorization": "Bearer " + os.environ["ORIANE_API_KEY"].strip()}
        with httpx.Client(base_url=HOST, headers=headers, timeout=18, follow_redirects=False, trust_env=False) as client, \
                closing(sqlite3.connect(STORE / 'oriane.sqlite', timeout=8)) as database:
            return _live(Oriane(client, database), query, features, folder)
    except OrianeError as error:
        message = str(error)
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, sqlite3.Error, httpx.HTTPError):
        message = "Live search unavailable. Check local storage, credentials and API schema."
    return published(features, context, message, folder)


class Oriane:
    """Serialize chargeable requests, committing a reservation before each POST.

    An ambiguous timeout retains the maximum reservation. A known successful charge
    releases unused headroom. We never automatically retry a billable operation.
    """
    def __init__(self, client: httpx.Client, db: sqlite3.Connection, *, per_run=200):
        self.client, self.db = client, db
        self.deadline = time.monotonic() + 35
        self.log, self.charged, self.pending = [], 0, 0
        db.executescript("""
            CREATE TABLE IF NOT EXISTS ledger (
                fingerprint TEXT PRIMARY KEY, workspace TEXT, credits INTEGER,
                result TEXT, saved REAL
            );
            CREATE TABLE IF NOT EXISTS pause (id INTEGER PRIMARY KEY, until REAL);
        """)
        limit = int(os.environ.get("ORIANE_CREDIT_BUDGET", "200"))
        if limit <= 0:
            raise OrianeError("Live credit budget disabled.")
        workspace = self._http("workspace", {"projection": "basic"})["data"]["id"]
        wallet = Wallet.model_validate(self._http("wallet")["data"])
        if wallet.workspaceId != workspace:
            raise OrianeError("Wallet workspace mismatch.")
        self.workspace = _sha(workspace)
        self.prices = {p.reason: p.credits for p in map(Price.model_validate, self._http("wallet/pricing")["data"])
                       if p.unit == ("call" if p.reason == "create_asset" else "row")}
        # No extra balance, new purchases or task-based acquisition.
        self.limit = limit
        self.headroom = min(per_run, wallet.allowanceBalance // 10)
        self.cache_scope = None

    def _http(self, operation, params=None, body=None):
        for attempt in range(2):
            pause = self.db.execute("SELECT until FROM pause WHERE id = 1").fetchone()
            if pause and pause[0] > time.time():
                raise OrianeError("Oriane rate limit active. Try again later.")
            if time.monotonic() >= self.deadline:
                raise OrianeError("Oriane search time limit reached.")
            try:
                response = self.client.request("POST" if body is not None else "GET", "/rest/" + operation,
                                               params=params, json=body)
            except httpx.TransportError:
                if attempt or body is not None:
                    raise OrianeError("Oriane connection failed.") from None
                time.sleep(0.3)
                continue
            if response.status_code == 429:
                header = response.headers.get("Retry-After", "")
                seconds = max(60, int(header)) if re.fullmatch("[0-9]{1,7}", header) else 120
                with self.db:
                    self.db.execute("INSERT OR REPLACE INTO pause VALUES(1,?)", (time.time() + seconds,))
                raise OrianeError("Oriane rate limit reached. Live queries paused.")
            if response.status_code in {502, 503, 504} and body is None and not attempt:
                time.sleep(0.3)
                continue
            if response.status_code not in {200, 201, 206}:
                raise OrianeError(f"Oriane returned HTTP {response.status_code}.")
            payload = response.json()
            if not isinstance(payload, dict) or payload.get("data") is None:
                raise OrianeError("Unexpected Oriane response shape.")
            if response.status_code == 206:
                payload["partial"] = True
            return payload

    def _reserve(self, request, fingerprint):
        rate = self.prices.get(request.reason)
        if not rate:
            raise OrianeError("No current wallet rate for " + request.reason + ".")
        maximum = request.limit * rate
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            item = self.db.execute("SELECT result FROM ledger WHERE fingerprint=?", (fingerprint,)).fetchone()
            if item:
                if item[0] is None:
                    raise OrianeError("An identical request has an unresolved reservation.")
                return json.loads(item[0]), 0
            spent = self.db.execute("SELECT COALESCE(SUM(credits),0) FROM ledger WHERE workspace=?",
                                    (self.workspace,)).fetchone()[0]
            if maximum > min(self.headroom - self.charged - self.pending, self.limit - spent):
                raise OrianeError("Oriane credit cap reached. No additional calls made.")
            self.db.execute("INSERT INTO ledger VALUES(?,?,?,NULL,?)",
                            (fingerprint, self.workspace, maximum, time.time()))
        self.pending += maximum
        return None, maximum

    @staticmethod
    def decode_content(row, projection):
        return Content.model_validate(row).public()

    def run(self, request: Request):
        if time.monotonic() >= self.deadline:
            raise OrianeError("Oriane search time limit reached.")
        key = [self.workspace, request.model_dump()]
        if self.cache_scope is not None:
            key.append(self.cache_scope)
        stamp = _sha(key)
        page, reserved = self._reserve(request, stamp)
        if page is not None:
            self.log.append({**page["provenance"], "cached": True})
            return page
        payload = self._http(request.operation, request.parameters(), request.filters)
        data, meta = payload["data"], payload["metadata"]
        paid = meta.get("creditsConsumed", reserved)
        if type(paid) is not int or paid < 0:
            raise OrianeError("Unable to verify Oriane charge.")
        self.pending -= reserved
        self.charged += paid
        if paid > reserved:
            with self.db:
                self.db.execute("UPDATE ledger SET credits=? WHERE fingerprint=?", (paid, stamp))
            raise OrianeError("Price changed. Verify wallet before continuing.")
        projection = request.projection if request.operation != "assets" else None
        provenance = dict(operation=request.operation, projection=projection, parameters=request.parameters(),
                          filter_hash=_sha(request.filters), request_id=meta.get("requestId"), credits=paid,
                          retrieved_at=datetime.now(timezone.utc).isoformat(), partial=bool(payload.get("partial")))
        if request.operation == "assets":
            if not re.fullmatch(r"[A-Za-z0-9_-]{32}", data["id"]):
                raise OrianeError("Invalid visual asset ID.")
            page = dict(asset_id=data["id"])
        else:
            rows = []
            if not isinstance(data.get("results"), list) or len(data["results"]) > request.limit:
                raise OrianeError("Unexpected result count.")
            for row in data["results"]:
                if request.operation == "profiles/search":
                    if isinstance(row.get("followersCount"), int):
                        rows.append({"creator": row["handle"], "followers": row["followersCount"]})
                else:
                    try:
                        video = self.decode_content(row, request.projection)
                    except (ValidationError, ValueError):
                        video = None
                    if video:
                        rows.append(video)
            page = dict(rows=rows, count=len(data["results"]), pagination=meta.get("pagination", {}),
                        aggregates={k: v for k, v in (data.get("aggregations") or {}).items()
                                    if k in ("averageViewsCount", "averageInteractionsCount")})
            provenance.update(returned=page["count"], usable=len(rows), aggregates=page["aggregates"])
        page["provenance"] = provenance
        self.log.append({**provenance, "cached": False})
        with self.db:
            self.db.execute("UPDATE ledger SET credits=?, result=? WHERE fingerprint=?",
                            (paid, json.dumps(page, allow_nan=False), stamp))
        return page

    def search(self, filters, *, pages=1, limit=6, projection="basic", sort="publishedAt:desc"):
        anchor = None
        for i in range(pages):
            page = self.run(Request(operation="contents/search", filters=filters, limit=limit,
                                    offset=i*limit, projection=projection, anchor=anchor, sort=sort))
            yield from page["rows"]
            pagination = page["pagination"]
            if page['count'] < limit or (i + 1) * limit >= pagination.get('totalCount', 0):
                break
            anchor = pagination.get("aiSearchAnchor")


def _visual_inputs(query, features, folder):
    terms = _terms(query.category)
    if terms:
        yield "Visual theme", {"type": "text", "text": " ".join(terms[:8])}
    if not _opted_in("ORIANE_ALLOW_FRAME_UPLOAD"):
        return
    frames = list(_frames(features, folder))
    if not frames:
        return
    selected = [frames[0]]
    if len(frames) > 1:
        selected.append(max(frames[1:], key=lambda x: x[0]["motion"]))
    for frame, image in selected:
        yield f"Frame {frame['time']:.1f}s", {"type": "image", "image": {
            "type": "base64", "mediaType": "image/jpeg", "base64": base64.b64encode(image).decode()}}


def _live(api: Oriane, query: Query, features, folder):
    pool, profiles, note = {}, [], ""

    def add(iterator, reason, matched):
        for row in iterator:
            if row["platform"] != query.platform:
                continue
            key = row["id"]
            if key in pool:
                pool[key]["reasons"].append(reason)
                pool[key]["matched_topic"] |= matched
            else:
                row["reasons"].append(reason)
                row["matched_topic"] = matched
                pool[key] = row

    try:
        body, topical = _content_query(query, features)
        add(api.search(body, limit=6, pages=2), "Recent posts", topical)
        broad, _ = _content_query(query, features, localized=False)
        # Separately sample activity bands. Never use view counts to rank a creative.
        for bounds, reason in [({"max": 9999}, "Lower reach"), ({"min": 10000, "max": 99999}, "Middle reach"),
                               ({"min": 100000}, "Higher reach")]:
            band = {**broad, "filters": {**broad["filters"], "viewsCount": bounds}}
            add(api.search(band, limit=4), reason, topical)
        handle = query.creator.strip().lstrip('@')
        if re.fullmatch(r"[\w.-]{1,64}", handle):
            exact = {"exactMatch": {"values": [handle]}}
            profile = {"operator": "and", "filters": {"platform": {"includes": [query.platform]}, "handle": exact}}
            profiles = api.run(Request(operation="profiles/search", filters=profile, sort="createdAt:desc"))["rows"]
            add(api.search(_filter(query.platform, profileHandle=exact), limit=4), "Creator history", False)
        for reason, asset in _visual_inputs(query, features, folder):
            asset_id = api.run(Request(operation="assets", filters=asset))["asset_id"]
            visual = {"includes": {"values": [{"assetId": asset_id, "minScore": 0.4}]}}
            add(api.search(_filter(query.platform, visualSimilarity=visual), limit=4, sort="visualSimilarity:desc"),
                reason, True)
        # A single deep projection provides text and comment summaries. Never cache raw comments.
        if pool:
            best = _rank([dict(r, reasons=r["reasons"].copy()) for r in pool.values()],
                         features, query.model_dump(), True)[0]
            single = _filter(query.platform, id={"includes": [best["id"]]})
            for row in api.search(single, projection="full", limit=1):
                if row["id"] == best["id"]:
                    row["reasons"].extend(pool[row["id"]]["reasons"])
                    row["matched_topic"] = best["matched_topic"]
                    pool[row["id"]] = row
    except OrianeError as error:
        if not pool:
            raise
        note = " " + str(error)
    if not pool:
        return published(features, query.model_dump(), "No usable live matches.", folder)
    rows = _rank(list(pool.values()), features, query.model_dump(), True)
    if any(p["partial"] for p in api.log):
        note += " Oriane returned partial data."
    detail = f"{len(rows)} references from {len(pool)} unique Oriane results. Reach bands sampled separately."
    if api.log and all(p["cached"] for p in api.log):
        detail += " Cached search."
    if not any(row["matched_topic"] for row in rows):
        detail += " Platform examples only. No topic match for calibration."
    return _package(rows, detail + note, live=True, profiles=profiles, provenance=api.log,
                    credits_consumed=api.charged)
