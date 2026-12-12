"""Offline fresh-evidence tests. No network calls, API tokens or account charges."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
from urllib.parse import urlsplit

import httpx
import pytest

from lab import live, oriane

FEATURES = dict(duration=12, ocr="private words", transcript="private words")
CTX = dict(platform="tiktok", category="Food & Drink", language="en")


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(oriane,"STORE",tmp_path)
    monkeypatch.setenv("ORIANE_CREDIT_BUDGET","4000")
    for name in ("ORIANE_API_KEY","ORIANE_ALLOW_FRAME_UPLOAD","ORIANE_ALLOW_TEXT_SEARCH"):
        monkeypatch.delenv(name,raising=False)


def video():
    return dict(id="cnt_example",platform="tiktok",platformId="123",profileHandle="example",
                format="video",caption="Soda test contact@example.com https://example.com",
                profileEmails=["private@example.com"],profileFollowersCount=50,
                thumbnailMediaUrl="https://social-catalog-static.oriane.xyz/a?Signature=private",
                likesCount=10,sharesCount=5,commentsCount=1,interactionsCount=16,viewsCount=200,
                popularComments=[{"content":"private comment","profileHandle":"unused"}],
                hashtags=["#drink"],mentions=[{"profileHandle":"other"}],
                media=[dict(type="video",duration=10,transcript="Soda test",
                            transcriptChunks=[dict(startSeconds=.5,endSeconds=1.5,text="Soda test")],
                            frames=[dict(timestampSeconds=2,onScreenTextRegions=[dict(text="Citrus")])])])


def transport(posts,timeout=False):
    def handler(req):
        data=None
        charge=0
        path=req.url.path
        if req.method=="POST":
            posts.append(req)
            if timeout:
                raise httpx.ReadTimeout("timeout",request=req)
        if path=="/rest/workspace":
            data={"id":"fixture"}
        elif path=="/rest/wallet":
            data={"workspaceId":"fixture","allowanceBalance":100000}
        elif path=="/rest/wallet/pricing":
            data=[dict(reason=k,unit='call' if k=='create_asset' else 'row',credits=v)
                  for k,v in [("search_contents_basic",2),("search_contents_full",48),
                              ("create_asset",2),("search_profiles_basic",2)]]
        elif path=="/rest/contents/search":
            data={"results":[video()]}
            charge=48 if req.url.params['projection']=='full' else 2
        elif path=="/rest/assets":
            charge=2
            data={"id":"ast_"+"x"*28}
        elif path=="/rest/profiles/search":
            charge=2
            data={"results":[{"handle":"example","followersCount":50}]}
        else:
            raise AssertionError(path)
        return httpx.Response(200,json={"data":data,"metadata":{"creditsConsumed":charge}})
    return httpx.Client(transport=httpx.MockTransport(handler),base_url=oriane.HOST)


def test_safe_enrichment():
    row=live.Search.decode_content(video(),"full")
    assert row["thumbnail"] is None
    assert row["views_per_follower"]==4 and row["share_rate"]==.025
    assert row["engagement_rate"]==.08 and row["popular_comment_count"]==1
    assert row["transcript_chunks"]==[{"start":.5,"end":1.5,"text":"Soda test"}]
    assert row["ocr_frames"]==[{"time":2,"text":"Citrus"}]
    assert row["mentions"]==["other"]
    assert "private" not in json.dumps(row) and "contact@" not in row["caption"]


def test_refresh_reuses_no_old_results_and_preserves_ledger():
    posts=[]
    q=oriane.Query(**CTX,creator="@example")
    with transport(posts) as client, closing(sqlite3.connect(":memory:")) as db:
        def get(refresh):
            return live._resolve(live.Search(client,db,per_run=500),q,FEATURES,refresh,False)
        first=get(False)
        assert first["status"]=="live" and not first['cached']
        assert first["creator_benchmark"]["median_views"]==200
        count=len(posts)
        cached=get(False)
        assert len(posts)==count and cached["cached"] and cached["credits_consumed"]==0
        fresh=get(True)
        assert len(posts)==2*count and not fresh["cached"]
        assert fresh["credits_consumed"]==first["credits_consumed"]
        db.execute("UPDATE live_queries SET saved=0")
        get(False)
        assert len(posts)==3*count
        assert db.execute("SELECT SUM(credits) FROM ledger").fetchone()[0]==first["credits_consumed"]*3
        assert all("private" not in req.content.decode() for req in posts)
        assert all(json.loads(req.content)["type"]=="text" for req in posts if req.url.path=="/rest/assets")


def test_cap_includes_timeout_reservations():
    posts=[]
    with transport(posts,timeout=True) as client,closing(sqlite3.connect(":memory:")) as db:
        api=live.Search(client,db,per_run=20)
        value=live._resolve(api,oriane.Query(**CTX),FEATURES,True,False)
        assert value["status"]=="unavailable" and value["errors"]
        assert value["credits_reserved"]==20 and value["credits_consumed"]==0
        assert db.execute("SELECT SUM(credits) FROM ledger").fetchone()[0]==20


def test_no_key_no_synthetic_records(tmp_path):
    value=live.fetch(FEATURES,CTX,tmp_path)
    assert value["status"]=="unavailable" and value["records"]==[]


def test_frozen_sol_snapshot():
    source=Path(__file__).resolve().parents[1]/'data/oriane_rich.json'
    snap=json.loads(source.read_text())
    rows=snap['records']
    assert snap['status']=='live' and not snap['cached']
    assert len(rows)==len(set(r['id'] for r in rows))
    assert len(rows)<=42 and len(rows)>=5
    assert snap['coverage']['full']>=3
    assert snap['coverage']['ocr_frames']>0 and snap['coverage']['transcript_chunks']>0
    assert sum(p['credits'] for p in snap['provenance'])==snap['credits_consumed']<=500
    assert all(r["published_at"] and not urlsplit(r["thumbnail"]).query for r in rows)
    assert all(r['interactions']==r['likes']+r['shares']+r['comments'] for r in rows)


@pytest.mark.parametrize("caption,tags,match",[
    ("I like citrus soda but this cologne smells different",["#fragrance"],False),
    ("Chasing treasure in GTA 6! Lemon soda",["#gaming"],False),
    ("With @artist Sparkling Water",["#pottery"],False),
    ("Thanks @lemon.soda",[],False),
    ("Apple pie with baking soda",["#recipe"],False),
    ("Sparkling water beverage in hand",["#ad"],True),
    ("Make lemon soda at home",[],True),
    ("The newest can on my drink cart",["#energydrink"],True),
])
def test_beverage_filter_requires_independent_evidence(caption,tags,match):
    row=live.Search.decode_content(video(),"basic")
    row.update(caption=caption,hashtags=tags,transcript="",ocr=[])
    assert live._beverage(row)[0] is match


def test_context_does_not_calibrate_frozen_sample():
    snap=json.loads((live.o.ROOT/"data/oriane_rich.json").read_text())
    rows=snap['records']
    assert sorted((r['matched_topic'] for r in rows),reverse=True)==[r['matched_topic'] for r in rows]
    assert all((r['matched_topic'],r['match_reason'])==live._beverage(r) for r in rows)
    eligible=[r for r in rows if r['matched_topic']]
    assert 5<=len(eligible)<len(rows)
    assert snap['benchmark']==live._benchmark(eligible)
    assert snap['benchmark']['creators']>=3
    assert live._display(rows,12)==rows
