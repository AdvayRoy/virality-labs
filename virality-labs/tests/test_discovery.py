"""Mocked discovery search. No real credentials or outgoing HTTPS requests."""
from contextlib import closing
import json
import sqlite3

import httpx
import pytest

from lab import discovery, oriane


@pytest.fixture(autouse=True)
def isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(oriane, "STORE", tmp_path)
    monkeypatch.setenv("ORIANE_CREDIT_BUDGET", "120")
    monkeypatch.delenv("ORIANE_API_KEY", raising=False)


def video(i, **extra):
    return dict(id=f"post_{i}", platform="tiktok", format="video", profileHandle=f"sample{i}",
                platformId=str(7717729072540929286 + i), publishedAt="2026-12-01T01:02:03Z",
                viewsCount=100, likesCount=i, commentsCount=0, sharesCount=0, savesCount=100,
                interactionsCount=200, engagementRatePerViews=99,
                caption="hello https://private.example/ test@private.com +1234567890",
                profileEmails=["private@example.com"], popularComments=[{"text":"private"}],
                thumbnailMediaUrl=f"https://social-catalog-static.oriane.xyz/{i}.jpg",
                media=[dict(type="video", duration=10, transcript="private")]) | extra


def service(monkeypatch, rows, *, price=2, balance=10000, status=200):
    monkeypatch.setenv("ORIANE_API_KEY", "placeholder-secret")
    posts = []
    original = httpx.Client

    def handler(req):
        assert req.url.host == "connect.oriane.xyz"
        cost, code = 0, 200
        if req.url.path == "/rest/workspace":
            data = {"id":"workspace"}
        elif req.url.path == "/rest/wallet":
            data = {"workspaceId":"workspace", "allowanceBalance":balance}
        elif req.url.path == "/rest/wallet/pricing":
            data = [dict(reason="search_contents_basic", credits=price, unit="row")]
        else:
            assert req.method == "POST" and req.url.path == "/rest/contents/search"
            posts.append(req)
            if status == 0:
                raise httpx.ReadTimeout("private details", request=req)
            data, cost, code = {"results":rows}, price * len(rows), status
        return httpx.Response(code, json={"data":data,"metadata":{"creditsConsumed":cost}})

    def build(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return original(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(discovery.httpx, "Client", build)
    return posts


def test_filters_rolling_cache_and_private_ledger(monkeypatch, tmp_path):
    posts = service(monkeypatch, [video(i) for i in range(20)])
    now = 899.
    monkeypatch.setattr(discovery.time, "time", lambda:now)
    for index, field in enumerate(("caption", "transcript", "onScreenText")):
        result = discovery.search("  iced  coffee ", field)
        assert len(posts) == index + 1
        assert json.loads(posts[-1].content) == {"operator":"and", "filters":{
            "platform":{"includes":["tiktok"]}, "format":{"includes":["video"]},
            field:{"includesExactly":{"values":["iced coffee"], "operator":"or"}}}}
        assert dict(posts[-1].url.params) == dict(limit="20", offset="0", sort="publishedAt:desc", projection="basic")
        assert result["status"] == "live" and not result["cached"] and result["credits_consumed"] == 40
        assert result["analysis"]["images"] == 20
        assert result["benchmark"]["median_engagement"] == pytest.approx(.095)
        assert result["records"][0]["rank"] == 20 and result["records"][-1]["rank"] == 1
        assert result["records"][0]["caption"] == "hello"
        assert result["records"][0]["url"].endswith("/@sample0/video/7717729072540929286")
        assert "private" not in json.dumps(result, allow_nan=False)
        now += 899
        hit = discovery.search("iced coffee", field)
        assert len(posts) == index + 1 and hit["cached"] and hit["credits_consumed"] == 0
        assert hit["records"] == result["records"] and hit["retrieved_at"] == result["retrieved_at"]
        assert hit["provenance"][0]["cached"] and hit["provenance"][0]["projection"] == "basic"
    with closing(sqlite3.connect(tmp_path/"oriane.sqlite")) as db:
        assert db.execute("SELECT SUM(credits) FROM ledger").fetchone()[0] == 120
        ledger = str(db.execute("SELECT * FROM ledger").fetchall())
        assert all(k not in ledger for k in ("iced coffee","private","placeholder-secret"))
    now += 1
    with pytest.raises(oriane.OrianeError, match="cap"):
        discovery.search("iced coffee", "onScreenText")
    assert len(posts) == 3


def test_partial_page_deduplication_missingness_and_exact_competition_ranks(monkeypatch):
    rows = [video(5, thumbnailMediaUrl="https://social-catalog-static.oriane.xyz/clip?sig=private"),
            video(10, viewsCount=200), video(2), video(2), video(3), video(4),
            video(6, viewsCount=99), video(7, viewsCount=0), video(8, sharesCount=None),
            video(9, viewsCount=None, caption=None, publishedAt="bad", media=[dict(type="video")]),
            video(11, platform="youtube"), video(12, platformId="oops")]
    service(monkeypatch, rows, status=206)
    result = discovery.search("latte", "caption")
    assert result["partial"] and result["credits_consumed"] == 24
    assert result["analysis"] == dict(returned=12, usable=9, creators=9, eligible=5, images=8,
        missing=dict(thumbnail=1, caption=1, published_at=1, duration=1,
                     views=1, likes=0, comments=0, shares=1, engagement_rate=3))
    assert result["benchmark"] == dict(count=5, creators=5, median_views=100, median_engagement=.04)
    assert [row["rank"] for row in result["records"]] == [1,5,4,3,None,None,None,None,1]
    assert result["records"][-1]["thumbnail"] is None
    assert "private" not in json.dumps(result)


@pytest.mark.parametrize("rows", [[], [video(i) for i in range(4)],
                                  [video(i, profileHandle="one") for i in range(6)]])
def test_no_rank_on_sparse_or_empty_samples(monkeypatch, rows):
    service(monkeypatch, rows)
    result = discovery.search("قهوة", "transcript")
    assert result["status"] == ("live" if rows else "empty")
    assert all(r["rank"] is None for r in result["records"])
    if not rows:
        assert result["benchmark"]["median_views"] is result["benchmark"]["median_engagement"] is None


@pytest.mark.parametrize("term", ["", None, "x", "a"*81, "@handle", "a@example.com", "https://example.com/path",
                                  "www.example.invalid", "+123 456 7890", "line\nline", "!!!"])
def test_bad_query_stops_before_auth(term):
    with pytest.raises(ValueError):
        discovery.search(term, "transcript")


def test_invalid_field_and_unconfigured():
    with pytest.raises(ValueError):
        discovery.search("tea", "profile")
    with pytest.raises(oriane.OrianeError, match="Configure"):
        discovery.search("tea", "caption")


@pytest.mark.parametrize("options,reason", [({"price":3},"cap"), ({"balance":100},"cap"),
                                            ({"status":429},"rate limit"), ({"status":0},"unresolved")])
def test_wallet_rate_limit_and_timeout(monkeypatch, options, reason):
    posts = service(monkeypatch, [], **options)
    with pytest.raises(oriane.OrianeError):
        discovery.search("tea", "caption")
    with pytest.raises(oriane.OrianeError, match=reason):
        discovery.search("tea", "caption")
    assert len(posts) == (0 if reason == "cap" else 1)
