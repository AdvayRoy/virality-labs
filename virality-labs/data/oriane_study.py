"""Reproduce the bounded secondary TikTok study. Requires a separate explicit credit opt-in."""
from __future__ import annotations
import argparse
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import httpx
from dotenv import dotenv_values
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from lab import oriane as o

TERMS = {
    "Beverages":["sparkling water","iced coffee","soda","energy drink","lemonade","cold brew"],
    "Skincare":["skincare","skin care","sunscreen","moisturizer","face serum"],
}
WINDOWS = [("2026-08-01","2026-08-31"), ("2026-10-01","2026-10-31")]
MAX_CREDITS=1600

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def summarize(raw, topic, window):
    row=o.Content.model_validate(raw)
    words=re.findall(r"\w+",(row.caption or "").casefold())
    duration=next((x.duration for x in row.media if x.type=="video"),None)
    rate=(row.interactionsCount/row.viewsCount if row.interactionsCount is not None and row.viewsCount else None)
    return dict(id=digest("video/"+row.platformId),creator=digest("account/"+row.profileHandle.casefold()),
                platform=row.platform,topic=topic,window=window,published_at=row.publishedAt,duration=duration,
                views=row.viewsCount,likes=row.likesCount,shares=row.sharesCount,comments=row.commentsCount,
                interactions=row.interactionsCount,followers=row.profileFollowersCount,
                engagement_rate=rate,engagement_basis="interactions_per_view",text_words=len(words) if words else None,
                text_question="?" in row.caption if words else None,text_kind="caption" if words else None,
                hashtags_count=row.caption.count("#") if words else None,
                text_hash=digest(" ".join(words)) if words else None)

def acquire(api, topic, start, end, offset):
    body=o._filter("tiktok", caption={"includesExactly":{"values":TERMS[topic],"operator":"or"}},
                   publishedAt={"after":start,"before":end})
    request=o.Request(operation="contents/search",filters=body,limit=100,offset=offset)
    fingerprint=o._sha([api.workspace,request.model_dump()])
    saved,reserved=api._reserve(request,fingerprint)
    if saved:
        return saved
    response=api._http(request.operation,request.parameters(),body)
    data,meta=response["data"],response["metadata"]
    paid=meta.get("creditsConsumed",reserved)
    if type(paid) is not int or paid<0 or paid>reserved:
        raise o.OrianeError("Unexpected price, stopping.")
    page=dict(topic=topic,start=start,end=end,offset=offset,paid=paid,
              retrieved_at=datetime.now(timezone.utc).isoformat(),partial=bool(response.get('partial')),
              total=meta['pagination']['totalCount'],rows=[summarize(r,topic,start[:7]) for r in data["results"]])
    with api.db:
        api.db.execute("UPDATE ledger SET credits=?, result=? WHERE fingerprint=?",(paid,json.dumps(page),fingerprint))
    return page

def export(pages, folder):
    groups=defaultdict(list)
    for page in pages:
        for row in page['rows']:
            groups[row['id']].append(row)
    copies=[r for r in groups.values() if len(r)>1]
    data=[r[0] for r in groups.values() if len(r)==1]
    if not data:
        raise o.OrianeError("No usable rows")
    folder.mkdir(parents=True,exist_ok=True)
    path=folder/'oriane_study.json'
    path.write_text(json.dumps(data,indent=2)+'\n')
    counts=[r for r in data if None not in (r['likes'],r['comments'],r['shares'],r['interactions'])]
    manifest=dict(source=o.HOST+'/rest/contents/search',snapshot='Cumulative metrics on retrieval day.',
                  selection='Caption exact phrases, TikTok video format, most recent posts within each fixed month. No performance or creator filter.',
                  sort="publishedAt:desc",projection='basic',limit=100,terms=TERMS,windows=WINDOWS,
                  pages=[{**{k:v for k,v in page.items() if k!='rows'},'returned':len(page['rows'])} for page in pages],
                  requested_limit=800,credits=sum(p['paid'] for p in pages),raw=sum(map(len,groups.values())),
                  repeated_ids_excluded=len(copies),rows=len(data),creators=len(set(r['creator'] for r in data)),
                  fields_missing={key:sum(r[key] is None for r in data) for key in data[0]},
                  engagement='interactionsCount / viewsCount when viewsCount > 0. No separate save field in basic projection.',
                  complete_count_rows=len(counts),interaction_sum_agrees=sum(r['likes']+r['shares']+r['comments']==r['interactions'] for r in counts),
                  privacy='Pseudonymous SHA-256 over normalized handle and platform video ID with separate prefixes. No raw caption, link, media or profile information retained.',
                  sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    (folder/'oriane_study_manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    print({k:manifest[k] for k in ['rows','creators','credits','raw','repeated_ids_excluded','complete_count_rows','interaction_sum_agrees']})

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--allow-credits',required=True,type=int,choices=[MAX_CREDITS])
    parser.add_argument('--out',required=True,type=Path)
    args=parser.parse_args()
    key=(os.getenv("ORIANE_API_KEY") or dotenv_values(ROOT/'.env').get('ORIANE_API_KEY','')).strip()
    if not key: raise SystemExit("ORIANE_API_KEY missing")
    os.environ['ORIANE_CREDIT_BUDGET']=str(MAX_CREDITS)
    o.STORE.mkdir(exist_ok=True,mode=0o700)
    pages=[]
    with httpx.Client(base_url=o.HOST,headers={'Authorization':'Bearer '+key},timeout=22,follow_redirects=False,trust_env=False) as client,closing(sqlite3.connect(o.STORE/'oriane-study.sqlite',timeout=8)) as db:
        for start,end in WINDOWS:
            for topic in TERMS:
                for offset in (0,100):
                    api=o.Oriane(client,db)
                    if api.prices.get('search_contents_basic')!=2: raise o.OrianeError("Price changed")
                    page=acquire(api,topic,start,end,offset)
                    pages.append(page)
                    print(topic,start,offset,'returned',len(page['rows']),'paid',page['paid'],'partial',page['partial'],flush=True)
                    if page['total']<=offset+100 or len(page['rows'])<100:
                        break
    export(pages,args.out)

if __name__=='__main__':
    try: main()
    except Exception as exc:
        raise SystemExit("Acquisition stopped safely. "+type(exc).__name__) from None
