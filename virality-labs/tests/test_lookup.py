"""No live HTTP. Exercise the shared ledger and a mock of the public post index."""
from contextlib import closing
import json
import sqlite3

import httpx
import pytest

from lab import lookup, oriane, reference_trial

ID = "7717729072540929286"
URL = f"https://www.tiktok.com/@Sample/video/{ID}"


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(oriane, "STORE", tmp_path)
    monkeypatch.setenv("ORIANE_CREDIT_BUDGET", "96")
    monkeypatch.delenv("ORIANE_API_KEY", raising=False)


def service(monkeypatch, *, price=48, balance=10000, mode="ok", **updates):
    requests = []
    client = httpx.Client
    monkeypatch.setenv("ORIANE_API_KEY", "placeholder-credential")

    def handler(request):
        assert request.url.host == "connect.oriane.xyz"
        cost = 0
        if request.url.path == "/rest/workspace":
            data = {"id":"fixture"}
        elif request.url.path == "/rest/wallet":
            data = {"workspaceId":"fixture", "allowanceBalance":balance}
        elif request.url.path == "/rest/wallet/pricing":
            data = [dict(reason="search_contents_full", credits=price, unit="row")]
        else:
            assert request.method == "POST" and request.url.path == "/rest/contents/search"
            requests.append(request)
            if mode == "timeout":
                raise httpx.ReadTimeout("untrusted error text", request=request)
            if mode == "redirect":
                return httpx.Response(302, headers={"Location":"https://unrelated.example/"})
            raw = dict(id="cnt_1", format="video", platform="tiktok", profileHandle="sample",
                       platformId=ID, publishedAt="2026-11-01T00:00:00Z",
                       viewsCount=400, likesCount=8, commentsCount=2, sharesCount=1,
                       caption="A cup of ICED COFFEE. https://private.example/",
                       thumbnailMediaUrl="https://social-catalog-static.oriane.xyz/clip?sig=private",
                       profileEmails=["private@sample.invalid"], popularComments=[{"text":"private"}],
                       media=[dict(type="video", duration=25, transcript="full spoken words",
                                   onScreenText=["today"], frames=[{"url":"https://private.example/still"}])])
            data = {"results":[] if mode == "missing" else [raw | updates]}
            cost = 0 if not data["results"] else price
        return httpx.Response(200, json={"data":data, "metadata":{"creditsConsumed":cost}})

    def build(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return client(transport=httpx.MockTransport(handler), **kwargs)

    monkeypatch.setattr(lookup.httpx, "Client", build)
    return requests


def test_one_exact_request_private_rolling_cache_and_ledger(monkeypatch, tmp_path):
    posts = service(monkeypatch)
    start = 899.
    monkeypatch.setattr(lookup.time, "time", lambda: start)
    result = lookup.lookup(URL + "?share=private#local")
    assert result["credits_consumed"] == 48 and result["cached"] is False
    assert result["source"] == "lookup" and result["status"] == "live"
    assert result["embed_url"] == "https://www.tiktok.com/player/v1/" + ID
    assert result["trial_eligible"] and not result["trial_reason"]
    assert result["record"]["topic"] == "Beverages"
    assert result["record"]["word_count"] == 4
    assert result["baseline"]["observed_rate"] == pytest.approx(11/400)
    assert reference_trial.build_asset(result, "test")["prior"]["reference_count"] >= 10
    assert len(posts) == 1
    request = posts[0]
    assert dict(request.url.params) == dict(limit="1", offset="0", projection="full", sort="publishedAt:desc")
    assert json.loads(request.content) == {
        "operator":"and", "filters":{
            "platform":{"includes":["tiktok"]}, "format":{"includes":["video"]},
            "platformId":{"includes":[{"platform":"tiktok", "platformId":ID}]},
            "profileHandle":{"exactMatch":{"values":["sample"]}},
        }}
    start += 899
    previous = lookup.lookup(URL.replace("www.", "m.").replace("Sample","sample") + "/?tracking=ignored")
    assert previous["cached"] and previous["credits_consumed"] == 0 and len(posts) == 1
    assert previous["retrieved_at"] == result["retrieved_at"]
    start += 1
    assert not lookup.lookup(URL)["cached"] and len(posts) == 2
    with closing(sqlite3.connect(tmp_path/"oriane.sqlite")) as db:
        assert db.execute("SELECT SUM(credits) FROM ledger").fetchone()[0] == 96
        cache = db.execute("SELECT * FROM lookup_cache").fetchall()
        assert len(cache) == 1 and ID not in str(cache)
        public = json.dumps(result, allow_nan=False) + str(db.execute("SELECT * FROM ledger").fetchall())
        assert "private" not in public and "placeholder-credential" not in public
    start += 901
    with pytest.raises(oriane.OrianeError, match="cap"):
        lookup.lookup(URL)
    assert len(posts) == 2


@pytest.mark.parametrize("patch", [
    dict(caption="An unrelated sports clip"), dict(caption="A new #skincareroutine"),
    dict(caption="Today with @skincare"), dict(caption=None, title="Sunscreen"),
    dict(caption="Lemonade with my skincare routine"), dict(caption="Baking soda for cleaning"),
    dict(caption="https://sample.invalid/sunscreen"), dict(caption=None),
    dict(viewsCount=99), dict(viewsCount=None), dict(publishedAt=None),
    dict(publishedAt="2026-11-01T00:00:00+01:00"), dict(media=[dict(type="video")]),
])
def test_unmatched_public_videos_are_still_useful(monkeypatch, patch):
    posts = service(monkeypatch, **patch)
    result = lookup.lookup(URL)
    assert len(posts) == 1 and result["record"]["topic"] == "Other"
    assert not result["trial_eligible"] and result["baseline"] is None and result["trial_reason"]
    assert result["record"]["url"].endswith("/@sample/video/" + ID)
    with pytest.raises(ValueError):
        reference_trial.build_asset(result, "test")


def test_caption_match_before_shortening_and_missing_counts(monkeypatch):
    service(monkeypatch, caption="Look at this! "*25 + " #sunscreen", sharesCount=None)
    result = lookup.lookup(URL)
    assert result["trial_eligible"] and result["record"]["topic"] == "Skincare"
    assert "sunscreen" not in result["record"]["caption"]
    assert result["baseline"]["observed_rate"] is None and result["baseline"]["empirical_rank"] is None


@pytest.mark.parametrize("patch", [
    dict(platform="youtube"), dict(platformId="123456789123456789"),
    dict(profileHandle="someone_else"), dict(mode="missing"), dict(mode="redirect"),
])
def test_no_substitute_and_no_redirects(monkeypatch, patch):
    posts = service(monkeypatch, **patch)
    with pytest.raises(oriane.OrianeError):
        lookup.lookup(URL)
    assert len(posts) == 1


def test_unresolved_reservation_blocks_a_second_charge(monkeypatch, tmp_path):
    posts = service(monkeypatch, mode="timeout")
    with pytest.raises(oriane.OrianeError, match="connection"):
        lookup.lookup(URL)
    with pytest.raises(oriane.OrianeError, match="unresolved"):
        lookup.lookup(URL)
    assert len(posts) == 1
    with closing(sqlite3.connect(tmp_path/"oriane.sqlite")) as db:
        assert db.execute("SELECT credits,result FROM ledger").fetchone() == (48, None)


@pytest.mark.parametrize("patch", [dict(price=49), dict(balance=100)])
def test_wallet_and_pricing_checked_before_search(monkeypatch, patch):
    posts = service(monkeypatch, **patch)
    with pytest.raises(oriane.OrianeError, match="cap"):
        lookup.lookup(URL)
    assert not posts


def test_reject_short_links_and_insecure_or_malformed_origins_without_auth():
    for value in ("https://vm.tiktok.com/short", URL.replace("www.","evil."),
                  URL.replace("tiktok.com","tiktok.com@other.invalid"),
                  URL.replace("https","http"), URL + "/more", URL.replace("Sample","Sam\tple"), None):
        with pytest.raises(ValueError):
            lookup.lookup(value)
    with pytest.raises(oriane.OrianeError, match="Configure"):
        lookup.lookup(URL)
