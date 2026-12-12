"""A deliberately separate, read-only comparison of public TikTok snapshots.

Only the two parsed platform IDs reach Oriane. No arbitrary URL fetches, media
acquisition, automatic posting, inference updates or pairing with private assets.
"""
from contextlib import closing
import os
import re
import sqlite3
import time
from urllib.parse import urlsplit
import httpx

from . import oriane as o
from .live import Search, _LOCK

CREDIT_LIMIT=4
BUCKET=900


def parse_link(value):
    message="Paste a full TikTok post link with a creator handle and video ID."
    try:
        url=urlsplit(value.strip())
    except ValueError:
        raise ValueError(message) from None
    path=re.fullmatch(r"/@([a-zA-Z0-9._-]{1,64})/video/([0-9]{10,25})/?",url.path)
    if url.scheme!="https" or url.netloc.lower() not in {"www.tiktok.com","tiktok.com","m.tiktok.com"} or not path:
        raise ValueError(message)
    return path.groups()


def pair(api,posts,now):
    if posts[0][1]==posts[1][1]:raise ValueError("Choose two different posts.")
    # A published comparison never reuses a topic search or the other way around.
    api.cache_scope="pair-v1-"+str(int(now//BUCKET))
    ids=sorted(identifier for _,identifier in posts)
    body=o._filter("tiktok",platformId={"includes":[{"platform":"tiktok","platformId":i} for i in ids]})
    rows=api.run(o.Request(operation="contents/search",filters=body,projection="basic",limit=2))["rows"]
    ordered=[]
    for position,(creator,identifier) in zip("AB",posts):
        r=next((r for r in rows if r.get("platform_id")==identifier and r.get("platform")=="tiktok"),None)
        if not r:
            raise o.OrianeError(f"Post {position} was missing from Oriane’s index. Check the link or try later.")
        if r["creator"].casefold()!=creator.casefold():
            raise o.OrianeError(f"The creator for post {position} differs from the indexed handle.")
        observed={k:r.get(k) for k in ["id","platform_id","url","creator","published_at","duration",
                                        "views","likes","comments","shares","followers"]}
        # No imputation when a count is missing. Only common, documented fields.
        counts=[r.get(k) for k in ["likes","comments","shares"]]
        views=r.get("views")
        observed["interactions_per_view"]=(sum(counts)/views if views and None not in counts else None)
        observed["shares_per_view"]=(r["shares"]/views if views and r.get("shares") is not None else None)
        ordered.append(observed)
    src=api.log[-1]
    return dict(records=ordered,same_creator=ordered[0]["creator"].casefold()==ordered[1]["creator"].casefold(),
                source="Oriane REST /contents/search",retrieved_at=src["retrieved_at"],
                cached=src["cached"],credits_consumed=api.charged,
                scope="Cumulative public counts. Different exposure windows and distribution. No causal estimate or confirmed link to a private file.")


def lookup(a,b):
    posts=[parse_link(a),parse_link(b)]
    if posts[0][1]==posts[1][1]:raise ValueError("Choose two different posts.")
    if not o.configured():raise o.OrianeError("Configure Oriane to check public posts.")
    try:
        headers={"Authorization":"Bearer "+os.environ["ORIANE_API_KEY"].strip()}
        with _LOCK, httpx.Client(base_url=o.HOST,headers=headers,timeout=14,trust_env=False,
                follow_redirects=False) as client, closing(sqlite3.connect(o.STORE/"oriane.sqlite",timeout=8)) as db:
            return pair(Search(client,db,per_run=CREDIT_LIMIT),posts,time.time())
    except o.OrianeError:raise
    except (OSError,KeyError,IndexError,AttributeError,TypeError,ValueError,sqlite3.Error,httpx.HTTPError):
        raise o.OrianeError("Could not verify both public posts. Check the URLs or try later.") from None
