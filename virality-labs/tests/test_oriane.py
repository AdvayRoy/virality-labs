"""Local contract tests. No credentials, external calls or claim of live access."""
from contextlib import closing
import hashlib
import json
import sqlite3

import httpx
from PIL import Image
import pytest

from lab import oriane as o

FEATURES = dict(duration=18, ocr="", transcript="")
CONTEXT = dict(platform="tiktok", category="Food & Drink", language="en", region="AE")


@pytest.fixture(autouse=True)
def isolate(tmp_path, monkeypatch):
    monkeypatch.setattr(o, "STORE", tmp_path)
    for key in ("ORIANE_API_KEY", "ORIANE_ALLOW_FRAME_UPLOAD", "ORIANE_ALLOW_TEXT_SEARCH", "ORIANE_CREDIT_BUDGET"):
        monkeypatch.delenv(key, raising=False)


def test_manifest_and_coverage():
    manifest = json.loads((o.ROOT / "research/manifest.json").read_text())
    for name, sha in manifest["files"].items():
        assert hashlib.sha256((o.ROOT / name).read_bytes()).hexdigest() == sha
    rows = json.loads(o.REPORTS.read_text())
    assert len({r["id"] for r in rows}) == len(rows) == manifest["rows"]
    assert manifest["rows"] + len(manifest["excluded_conflicting_ids"]) == manifest["distinct_ids_before_exclusions"]
    assert all(r["url"].startswith("https://www." + r["platform"] + ".com/") for r in rows)
    assert not {r["id"] for r in rows}.intersection(r["id"] for r in manifest["excluded_conflicting_ids"])


def test_public_reference_cohort_and_missing_evidence(tmp_path):
    evidence = o.retrieve(FEATURES, CONTEXT, tmp_path)
    assert evidence["status"] == "reports"
    assert evidence["benchmark"]["count"] == 13
    assert evidence["duration_reference"]["red_bull"] == .047
    assert all(r["matched_topic"] and r["duration"] is None for r in evidence["records"])
    other = o.retrieve(FEATURES, dict(CONTEXT, category="geology"), tmp_path)
    assert other["benchmark"]["count"] == 0 and other["records"]
    assert all(not r["matched_topic"] for r in other["records"])
    assert "duration_reference" not in other
    empty = o.retrieve(FEATURES, dict(CONTEXT, platform="youtube"), tmp_path)
    assert empty["status"] == "empty" and not empty["records"]


def test_ranking_does_not_use_outcomes():
    pool = json.loads(o.REPORTS.read_text())
    first = [r["id"] for r in o._rank(pool, FEATURES, CONTEXT, False)]
    for i, row in enumerate(pool):
        row.update(views=i, engagement_rate=.99, likes=0, comments=0)
    second = [r["id"] for r in o._rank(pool, FEATURES, CONTEXT, False)]
    assert first == second


def test_image_privacy_and_appearance(tmp_path, monkeypatch):
    settings = o.Query(**CONTEXT)
    frames = []
    for i, brightness in enumerate([40, 190, 90]):
        name = f"frame-{i}.jpg"
        Image.new("RGB", (64, 64), (brightness, 45, 65)).save(tmp_path / name)
        frames.append({"url": f"/api/assets/asset/{name}", "time": i, "motion": i/3})
    features = dict(FEATURES, ocr="privatewords", keyframes=frames)
    result = o.retrieve(features, CONTEXT, tmp_path)
    assert any(r.get("appearance") for r in result["records"])
    query, _ = o._content_query(settings, features)
    assert "privatewords" not in str(query)
    assert len(list(o._visual_inputs(settings, features, tmp_path))) == 1
    monkeypatch.setenv("ORIANE_ALLOW_FRAME_UPLOAD", "true")
    monkeypatch.setenv("ORIANE_ALLOW_TEXT_SEARCH", "true")
    assert "privatewords" in str(o._content_query(settings, features))
    assert [name for name, _ in o._visual_inputs(settings, features, tmp_path)] == [
        "Visual theme", "Frame 0.0s", "Frame 2.0s"]


def response(data, credits=0, **metadata):
    return httpx.Response(200, json={"data": data, "metadata": {"creditsConsumed": credits, **metadata}})


def fixture_video():
    return {"id": "cnt_test", "platform": "tiktok", "platformId": "12345", "profileHandle": "test_account",
            "format": "video", "media": [{"type": "video", "duration": 18, "transcript": "test"}],
            "caption": "tea", "interactionsCount": 7, "viewsCount": 100, "profileEmails": ["redact@example.com"],
            "popularComments": [{"content": "never store this"}], "thumbnailMediaUrl": "https://other.test/logo"}


def transport(posts, post, balance=10000):
    def handler(req):
        if req.method == "POST":
            posts.append(req)
            return post(req)
        if req.url.path == "/rest/workspace":
            return response({"id": "workspace"})
        if req.url.path == "/rest/wallet":
            return response({"workspaceId": "workspace", "allowanceBalance": balance})
        if req.url.path == "/rest/wallet/pricing":
            return response([{"reason": reason, "credits": credits, "unit": unit}
                             for reason, credits, unit in [("create_asset", 2, "call"),
                             ("search_profiles_basic", 2, "row"), ("search_contents_basic", 2, "row"),
                             ("search_contents_full", 48, "row")]])
        raise AssertionError(req.url)
    return httpx.Client(base_url=o.HOST, transport=httpx.MockTransport(handler))


def test_cache_pagination_projection_and_data_minimization():
    posts = []

    def post(req):
        offset = int(req.url.params.get("offset"))
        assert (req.url.params.get("aiSearchAnchor") == "anchor") == (offset == 1)
        return response({"results": [fixture_video()]}, 2, pagination={"totalCount": 2, "aiSearchAnchor": "anchor"})

    with transport(posts, post) as client, closing(sqlite3.connect(":memory:")) as db:
        api = o.Oriane(client, db)
        criteria, _ = o._content_query(o.Query(**CONTEXT), FEATURES)
        rows = list(api.search(criteria, pages=3, limit=1))
        assert len(rows) == 2 and api.charged == 4 and not rows[0]["thumbnail"]
        assert rows[0]["engagement_rate"] == 0.07
        assert rows == list(api.search(criteria, pages=3, limit=1))
        assert len(posts) == 2 and api.log[-1]["cached"]
        store = str(db.execute("SELECT * FROM ledger").fetchall())
        assert "redact@example" not in store and "never store this" not in store


def test_wallet_check_precedes_posts():
    posts = []
    with transport(posts, lambda _: None, balance=3) as client, closing(sqlite3.connect(":memory:")) as db:
        api = o.Oriane(client, db)
        with pytest.raises(o.OrianeError, match="credit cap"):
            list(api.search(o._filter("tiktok")))
        assert not posts


def test_rate_limit_opens_circuit():
    posts = []
    post = lambda _: httpx.Response(429, headers={"Retry-After": "90"})
    with transport(posts, post) as client, closing(sqlite3.connect(":memory:")) as db:
        api = o.Oriane(client, db)
        with pytest.raises(o.OrianeError, match="rate limit"):
            list(api.search(o._filter("tiktok")))
        with pytest.raises(o.OrianeError, match="rate limit"):
            o.Oriane(client, db)
        assert len(posts) == 1


def test_complete_search_stack_and_replay(tmp_path):
    posts = []

    def post(request):
        if request.url.path == "/rest/assets":
            return response({"id": "ast_" + "x" * 28}, 2)
        if request.url.path == "/rest/profiles/search":
            return response({"results": [{"handle": "test_account", "followersCount": 123}]}, 2)
        assert request.url.path == "/rest/contents/search"
        body = json.loads(request.content)
        assert body["filters"]["platform"] == {"includes": ["tiktok"]}
        return response({"results": [fixture_video()]}, 48 if request.url.params["projection"] == "full" else 2)

    with transport(posts, post) as client, closing(sqlite3.connect(":memory:")) as db:
        query = o.Query(**CONTEXT, creator="@test_account")
        data = o._live(o.Oriane(client, db), query, FEATURES, tmp_path)
        assert data["status"] == "live" and data["benchmark"]["count"] == 1
        assert data["profiles"] == [{"creator": "test_account", "followers": 123}]
        assert data["records"][0]["popular_comment_count"] == 1
        assert data["credits_consumed"] == 64
        replay = o._live(o.Oriane(client, db), query, FEATURES, tmp_path)
        assert replay["credits_consumed"] == 0 and replay["records"] == data["records"]


def test_invalid_live_access_falls_back(monkeypatch, tmp_path):
    monkeypatch.setenv("ORIANE_API_KEY", "test credential")
    client = httpx.Client(base_url=o.HOST, transport=httpx.MockTransport(lambda req: httpx.Response(401)))
    monkeypatch.setattr(o.httpx, "Client", lambda **kwargs: client)
    result = o.retrieve(FEATURES, CONTEXT, tmp_path)
    assert "401" in result["detail"] and result["status"] == "reports"
    assert "test credential" not in json.dumps(result)


@pytest.mark.parametrize("category", ["", "General"])
def test_default_instagram_without_sharing(category, tmp_path):
    posts = []
    def post(request):
        assert request.url.path == "/rest/contents/search"
        query = json.loads(request.content)
        assert query['filters']['platform']['includes'] == ['instagram']
        assert 'visualSimilarity' not in query['filters']
        assert 'privatewords' not in str(query)
        row = dict(fixture_video(), platform='instagram', platformId='18000000000000000',
                   thumbnailMediaUrl='https://social-catalog-static.oriane.xyz/oriane-contents/instagram/C_abc123/thumbnail.webp')
        full = request.url.params["projection"] == "full"
        return response({"results": [row]}, 48 if full else 2)

    with transport(posts, post) as client, closing(sqlite3.connect(":memory:")) as db:
        query = o.Query(platform='instagram', language='en', category=category)
        features = dict(FEATURES, ocr="privatewords", transcript="privatewords")
        result = o._live(o.Oriane(client, db), query, features, tmp_path)
        assert result["status"] == "live" and result["benchmark"]["count"] == 0
        assert result["records"][0]["url"] == "https://www.instagram.com/reel/C_abc123/"
        assert len(posts) == 5
