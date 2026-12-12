"""Offline trial tests. The mock transport rejects every non-Oriane host."""
from contextlib import closing
import json
import sqlite3

import httpx
import pytest

from lab import benchmark, oriane, surprise


@pytest.fixture(autouse=True)
def sandbox(tmp_path, monkeypatch):
    monkeypatch.setattr(oriane, "STORE", tmp_path)
    monkeypatch.delenv("ORIANE_API_KEY", raising=False)
    monkeypatch.setenv("ORIANE_CREDIT_BUDGET", "96")
    monkeypatch.setattr(surprise.secrets, "choice", lambda _: "Beverages")
    monkeypatch.setattr(surprise.secrets, "randbelow", lambda n: n-1)


def mock_service(monkeypatch, *, empty=False, price=48, balance=10_000, timeout=False, **changes):
    posts = []
    client = httpx.Client
    monkeypatch.setenv("ORIANE_API_KEY", "unit-test-only")

    def handler(req):
        assert req.url.host == "connect.oriane.xyz"
        cost = 0
        if req.url.path == "/rest/workspace":
            data = {"id":"workspace"}
        elif req.url.path == "/rest/wallet":
            data = {"workspaceId":"workspace", "allowanceBalance":balance}
        elif req.url.path == "/rest/wallet/pricing":
            data = [{"reason":"search_contents_full", "unit":"row", "credits":price}]
        elif req.url.path == "/rest/contents/search":
            assert req.method == "POST"
            posts.append(req)
            if timeout:
                raise httpx.ReadTimeout("fixture", request=req)
            video = dict(id="cnt_example", platform="tiktok", platformId="7717729072540929286",
                         profileHandle="fixture", format="video", publishedAt="2026-11-05T09:00:00Z",
                         caption="Iced coffee", profileEmails=["unneeded@example.com"],
                         likesCount=5, commentsCount=3, sharesCount=2, viewsCount=500,
                         thumbnailMediaUrl="https://social-catalog-static.oriane.xyz/key?Signature=private",
                         media=[dict(type="video", duration=30, transcript="Iced coffee",
                                     transcriptChunks=[dict(startSeconds=.1, endSeconds=1, text="Iced coffee")],
                                     frames=[{"timestampSeconds":1,"url":"https://example.com/private",
                                              "onScreenTextRegions":[{"text":"Coffee"}]}])])
            data = {"results":[] if empty else [video | changes]}
            cost = 0 if empty else price
        else:
            raise AssertionError(req.url.path)
        return httpx.Response(200, json={"data":data, "metadata":{"creditsConsumed":cost}})

    def local(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(surprise.httpx, "Client", local)
    return posts


def test_real_contract_and_frozen_comparison(monkeypatch, tmp_path):
    posts = mock_service(monkeypatch)
    result = surprise.surprise()
    assert result["credits_consumed"] == 48 and result["status"] == "live" and not result["cached"]
    assert result["embed_url"] == "https://www.tiktok.com/player/v1/7717729072540929286"
    assert result["record"]["url"].endswith("/@fixture/video/7717729072540929286")
    assert result["record"]["transcript_chunks"][0]["start"] == .1
    assert result["record"]["ocr_frames"] == [{"time":1,"text":"Coffee"}]
    b = result["baseline"]
    direct = benchmark.reference("Beverages", 30, "both")
    assert b["scope"] == "duration" and b["n"] == direct["n"] and b["quartiles"] == direct["quartiles"]
    assert b["observed_rate"] == .02 and b["delta_pp"] == pytest.approx(100*(.02-direct["quartiles"][1]))
    assert len(posts) == 1
    params = posts[0].url.params
    assert params["limit"] == "1" and params["projection"] == "full" and params["offset"] == "49"
    f = json.loads(posts[0].content)["filters"]
    assert f["publishedAt"]["after"] == "2026-11-01" and f["hasTranscript"] and f["hasMediaFrames"]
    assert f["viewsCount"]["min"] == 100 and f["platform"]["includes"] == ["tiktok"]
    assert "iced coffee" in f["caption"]["includesExactly"]["values"]
    surprise.surprise()  # same random draw, still a new request and reservation
    with pytest.raises(oriane.OrianeError, match="cap"):
        surprise.surprise()
    assert len(posts) == 2
    with closing(sqlite3.connect(tmp_path/"oriane.sqlite")) as db:
        assert db.execute("SELECT SUM(credits) FROM ledger").fetchone()[0] == 96
        payload = json.dumps(result, allow_nan=False) + str(db.execute("SELECT * FROM ledger").fetchall())
        for excluded in ("unit-test-only", "unneeded@", "private"):
            assert excluded not in payload


def test_missing_counts_stay_unknown_and_sparse_duration_is_labeled(monkeypatch):
    mock_service(monkeypatch, sharesCount=None, media=[dict(type="video", duration=1200)])
    b = surprise.surprise()["baseline"]
    assert b["scope"] == "topic" and b["lower"] is None and b["upper"] is None
    assert b["observed_rate"] is None and b["delta_pp"] is None


@pytest.mark.parametrize("kwargs", [
    {"publishedAt":"2026-10-31T22:00:00Z"}, {"platformId":"not-a-number"},
    {"platform":"youtube"}, {"viewsCount":0}, {"empty":True},
])
def test_no_substitution_for_an_ineligible_result(monkeypatch, kwargs):
    posts = mock_service(monkeypatch, **kwargs)
    with pytest.raises(oriane.OrianeError, match="credits"):
        surprise.surprise()
    assert len(posts) == 1


@pytest.mark.parametrize("kwargs", [{"price":49}, {"balance":200}])
def test_check_allowance_and_current_price_first(monkeypatch, kwargs):
    posts = mock_service(monkeypatch, **kwargs)
    with pytest.raises(oriane.OrianeError, match="cap"):
        surprise.surprise()
    assert not posts


def test_timeout_never_retries(monkeypatch, tmp_path):
    posts = mock_service(monkeypatch, timeout=True)
    with pytest.raises(oriane.OrianeError, match="connection"):
        surprise.surprise()
    assert len(posts) == 1
    with closing(sqlite3.connect(tmp_path/"oriane.sqlite")) as db:
        assert db.execute("SELECT credits,result FROM ledger").fetchone() == (48,None)


def test_requires_real_credentials():
    with pytest.raises(oriane.OrianeError, match="not configured"):
        surprise.surprise()
