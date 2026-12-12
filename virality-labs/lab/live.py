"""Fresh Oriane evidence for a single pre-publication creative.

Refresh bypasses completed result snapshots, never the credit ledger. No input
video, original audio or pasted social instructions reach the provider.
"""
from __future__ import annotations

import base64
from contextlib import closing
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import re
import secrets
import sqlite3
import threading
import time
from urllib.parse import quote

import httpx

from . import oriane as o

TTL_SECONDS = 900
MAX_PER_QUERY = 500
_LOCK = threading.Lock()
SOL_TERMS = ["orange soda", "blood orange soda", "citrus soda", "lemon soda",
             "sparkling orange", "sparkling lemonade", "orange fizz", "sparkling citrus"]
BANDS = [("Under 10k views", {"max":9999}), ("10–100k views", {"min":10000,"max":99999}),
         ("100k+ views", {"min":100000})]


def _excerpt(value, limit=200):
    """Bounded display excerpt. Never keep contact details, URLs or raw comments."""
    if not isinstance(value, str):
        return ""
    value = re.sub(r"(?i)https?://\S+|www\.\S+|\S+@\S+\.\S+|\+?\d[\d ().-]{7,}\d", " ", value)
    return " ".join(value.split())[:limit].strip()


def _names(values):
    handles = [n.get("profileHandle") for n in values or [] if isinstance(n, dict)]
    return list(dict.fromkeys(h.lstrip("@") for h in handles if h and re.fullmatch(r"@?[\w.-]{1,70}", h)))[:8]


def _ratio(n, d):
    return n / d if d and n is not None else None


def _time(n):
    return isinstance(n, (int, float)) and math.isfinite(n) and n >= 0


def _median(rows, key):
    return o._median(r.get(key) for r in rows)


def _benchmark(rows):
    return dict(count=len(rows), creators=len({r['creator'].casefold() for r in rows}),
                **{"median_" + k:_median(rows, field) for k,field in [
                    ("views","views"), ("engagement","engagement_rate"), ("duration","duration"),
                    ("views_per_follower","views_per_follower"), ("share_rate","share_rate")]})


class Search(o.Oriane):
    """Use the shared wallet, persistent reservations and circuit breaker."""
    @staticmethod
    def decode_content(raw, projection):
        content = o.Content.model_validate(raw)
        row = content.public()
        if row is None:
            return None
        media = next(m for m in raw["media"] if m["type"] == "video")
        name = quote(row["creator"], safe="._-")
        profile = {"tiktok":f"https://www.tiktok.com/@{name}",
                   "instagram":f"https://www.instagram.com/{name}/",
                   "youtube":f"https://www.youtube.com/@{name}"}[row["platform"]]
        chunks, frames = [], []
        for segment in media.get("transcriptChunks") or []:
            start, end = segment.get("startSeconds"), segment.get("endSeconds")
            text = _excerpt(segment.get("text"), 125)
            if text and _time(start) and _time(end) and end >= start:
                chunks.append(dict(start=start, end=end, text=text))
            if len(chunks) == 8:
                break
        for frame in media.get("frames") or []:
            when = frame.get("timestampSeconds")
            lines = [_excerpt(box.get("text"), 80) for box in frame.get("onScreenTextRegions") or []]
            text = _excerpt(" ".join(lines), 140)
            if text and _time(when) and (not frames or text != frames[-1]["text"]):
                frames.append(dict(time=when,text=text))
            if len(frames) == 8:
                break
        if projection == "full":
            # Count before UI clipping. Repeated OCR lines are a single observation.
            # Neither the full transcript nor the full OCR array is persisted.
            lines = {" ".join(s.split()) for s in media.get("onScreenText") or []}
            words = len((media.get("transcript") or "").split()) + sum(len(s.split()) for s in lines)
            row["word_count"] = words or None
        ocr = [_excerpt(s,100) for s in media.get("onScreenText") or []]
        views, followers = row["views"], row["followers"]
        interactions = content.interactionsCount
        er = _ratio(interactions, views)
        row.update(
            platform_id=content.platformId, profile_id=raw.get("profileId"), profile_url=profile,
            verified=raw.get("profileVerified"), following=raw.get("profileFollowingCount"),
            posts=raw.get("profilePostsCount"), caption=_excerpt(row["caption"], 220),
            interactions=interactions, views_per_follower=_ratio(views, followers),
            share_rate=_ratio(row["shares"], views), engagement_rate=er if er is not None else row["engagement_rate"],
            interactions_per_follower=_ratio(interactions, followers),
            hashtags=list(dict.fromkeys(_excerpt(s,60) for s in raw.get("hashtags") or []))[:12],
            mentions=_names(raw.get("mentions")), coauthors=_names(raw.get("coAuthors")),
            transcript=_excerpt(media.get("transcript"), 340),
            transcript_chunks=chunks, ocr=list(dict.fromkeys(s for s in ocr if s))[:12], ocr_frames=frames,
            audio_title=_excerpt(content.audioTitle, 90), audio_id=raw.get("audioPlatformId"),
            audio_author=_excerpt(raw.get("audioAuthor"),80), audio_type=raw.get("audioType"),
            transcript_sentiment=media.get("transcriptSentimentPolarity"),
            transcript_sentiment_confidence=media.get("transcriptSentimentPolarityConfidence"),
            comment_sentiment_confidence=raw.get("commentsGlobalSentimentPolarityConfidence"),
            language=media.get("transcriptLanguage") or content.captionLanguage,
            country=raw.get("locationCountryCode"), projection=projection)
        row.pop("keywords", None)
        return row


def _terms(q, features, sample):
    if sample:
        return SOL_TERMS
    category = " ".join(q.category.casefold().split())
    exact = [category] if category and category not in {"general","other","all"} else []
    if category in {"food & drink","food and drink","food & beverage"}:
        exact = ["drink", "beverage", "recipe", "food"]
    if o._opted_in("ORIANE_ALLOW_TEXT_SEARCH"):
        exact.extend(o._terms(features.get("ocr"))[:3])
        exact.extend(o._terms(features.get("transcript"))[:3])
    return list(dict.fromkeys(exact))[:8]


SOL_CAPTION = ["lemon soda", "orange soda", "citrus soda", "sparkling lemonade",
               "orange fanta", "lemonade recipe", "sparkling water", "blood orange soda",
               "citrus mocktail", "homemade lemonade", "citrus drink", "orange mocktail"]
_OTHER = re.compile(r"fragranc|perfume|perfumery|parfum|cologne|deodorant|body ?mist|haircare|"
                    r"makeup|armaf|eau de toilette|gta ?[0-9]?\b|videogame|pokemon|gaming|gamer|aidesign|"
                    r"baking soda|soda bread|washing soda|soda ash|cleaning hack|soda crystals|"
                    r"#chicken|#cookbook|#pottery|#beer|prosecco|vodka|whiskey|tequila")
_BEVERAGE = re.compile(r"\b(?:lemonade|(?:orange|lemon|lime|citrus|grape|cream|fruit|italian|cherry) ?soda|"
                       r"soda ?(?:water|pop|can|drink|recipe)|sparkling ?(?:water|lemonade|juice|drink)|"
                       r"(?:orange|lemon|citrus|lime|fruit|energy|soft|fizzy|cold|summer) ?drinks?|"
                       r"mocktails?|canned ?drinks?|iced ?tea|ginger ?ale|fanta|sprite|cola)\b")
_DRINK_TAG = re.compile(r"#(?:energydrinks?|softdrinks?|drinks|drinkcombo|drinkcart|sodapop|"
                        r"sodadrink|drinkrecipe|beverages?|mocktails?|orangejuice|italiansoda|"
                        r"lemonades?|icedtea|orangesoda|lemonsoda|sparklingwater|citrusdrinks?)\b")


def _beverage(row):
    """Require evidence beyond a search hit. No result labels or view counts enter."""
    # Some captions include the tagged brand's display name after its handle.
    # A tag alone is insufficient evidence that the post discusses a drink.
    caption=re.sub(r"@[^\s]+(?:\s+(?:sparkling water|lemon soda|juice|energy drink))?",
                   " ",row["caption"].casefold())
    tags=" ".join(row["hashtags"]).casefold()
    speech=row["transcript"].casefold()
    screen=" ".join(row["ocr"]).casefold()
    creator=row["creator"].casefold()
    if _OTHER.search(" ".join([caption,tags,creator])):
        return False, "Different subject"
    if _BEVERAGE.search(caption):
        return True, "Beverage in caption"
    if _DRINK_TAG.search(tags):
        return True, "Beverage hashtag"
    if re.search(r"drinks?|beverages?|lemonade|sodaco|sparklingwater",creator) and re.search(
            r"flavo[u]?r|caffeine|fruit|lemon|lime|cranberry|orange|juice|bottle|hydration",caption):
        return True, "Drink account and product"
    if _BEVERAGE.search(speech+" "+screen) and re.search(
            r"\b(?:soda|juice|lemon|cola|drink|drinks|citrus|mocktail)\b",caption+" "+tags):
        return True, "Drink text and caption"
    return False, "Beverage unconfirmed"


def _body(q, terms, *, local=False, **fields):
    body = o._filter(q.platform, **fields)
    tests = []
    if terms:
        tests.append({"operator":"or","queries":[
            {"name":name, "operator":"and","filters":{field:{"includesExactly":{"values":terms,"operator":"or"}}}}
            for field,name in (("caption","Caption"),("transcript","Speech"),("onScreenText","Screen"))]})
    if local:
        if re.fullmatch("[A-Za-z]{2}",q.region):
            body["filters"]["locationCountryCode"]={"includes":[q.region.upper()]}
        if re.fullmatch("[a-z]{2}",q.language):
            tests.append({"operator":"or","filters":{k:{"includes":[q.language]}
                         for k in ("transcriptLanguage","captionLanguage")}})
    if tests:
        body["queries"]=tests
    return body


def _reference(sample, terms):
    if sample:
        # Only the bundled SOL product frame can be used here. Never read an upload path.
        image = o.ROOT / "data/demo/original/frame-4.jpg"
        if image.is_file() and not image.is_symlink():
            raw=image.read_bytes()
            if hashlib.sha256(raw).hexdigest().startswith("52104aee2e43b9ef02dd"):
                return "SOL frame at 7.8s", {"type":"image","image":{"type":"base64","mediaType":"image/jpeg",
                                              "base64":base64.b64encode(raw).decode()}}
    if terms:
        return "Visual theme", {"type":"text","text":" ".join(terms[:2])[:250]}
    return None


def _display(rows,seconds):
    def order(row):
        # Prefer enriched examples with comparable running time over longer clips.
        distance=abs((row["duration"] or 300)-seconds)
        rich=bool(row["transcript_chunks"])+bool(row["ocr_frames"])
        return (not row["matched_topic"],row["projection"]!="full",
                distance>60,-rich,distance,row["id"])
    return sorted(rows,key=order)


def _new_search(api, q, features, terms, sample):
    pool, errors = {}, []
    creator = None
    def attempt(label, operation):
        before = len(api.log)
        try:
            return operation()
        except o.OrianeError as exc:
            errors.append(label + " · " + str(exc))
        except (ValueError, TypeError, KeyError, AttributeError, IndexError, httpx.HTTPError):
            errors.append(label + " · Unexpected response")
        finally:
            for entry in api.log[before:]:
                entry["label"]=label

    def room():
        used=api.db.execute("SELECT COALESCE(SUM(credits),0) FROM ledger WHERE workspace=?",
                            (api.workspace,)).fetchone()[0]
        return max(0, min(api.limit-used, api.headroom-api.charged-api.pending))

    def posts(label, body, limit=8, projection="basic", visual=False, include=True):
        rate=api.prices.get("search_contents_"+projection)
        if not rate:
            errors.append(label+" · Missing price")
            return []
        limit=min(limit,room()//rate)
        if limit<1:
            errors.append(label+" · Credit cap")
            return []
        def search():
            return list(api.search(body,limit=limit,projection=projection,
                                   sort="visualSimilarity:desc" if visual else "publishedAt:desc"))
        found = attempt(label, search) or []
        identifiers = body.get("filters",{}).get("id",{}).get("includes")
        found = [r for r in found if r["platform"]==q.platform and
                 (identifiers is None or r["id"] in identifiers)]
        if include:
            for row in found:
                prev=pool.get(row["id"])
                row["topic"]="Sparkling citrus soda" if sample else q.category
                row["matched_topic"]=bool(terms) and (not visual or bool(row["reasons"]) or bool(prev))
                reasons=(prev or {}).get("reasons",[])+row["reasons"]+[label]
                if prev and prev["projection"]=="full" and projection!="full":
                    row=prev
                row["reasons"]=list(dict.fromkeys(reasons))
                pool[row["id"]]=row
        return found

    def focused(**fields):
        if not sample:
            return _body(q,terms,**fields)
        return o._filter(q.platform, caption={"includesExactly":{"values":SOL_CAPTION,"operator":"or"}}, **fields)

    posts("Recent · selected locale",_body(q,terms,local=True))
    for label, bounds in BANDS:
        posts(label,focused(viewsCount=bounds))
    handle = q.creator.strip().lstrip('@')
    if re.fullmatch(r"[\w.-]{1,64}",handle):
        exact={"exactMatch":{"values":[handle]}}
        filters={"operator":"and","filters":{"platform":{"includes":[q.platform]},"handle":exact}}
        profile=attempt("Creator profile", lambda:api.run(o.Request(operation="profiles/search",
                    filters=filters,sort="createdAt:desc"))["rows"]) or []
        history=posts("Creator history",o._filter(q.platform,profileHandle=exact),limit=8,include=False)
        history=[r for r in history if r["creator"].casefold()==handle.casefold()]
        for row in history:
            row.update(matched_topic=False,reasons=["Creator history"])
        followers=next((r["followers"] for r in profile if r["creator"].casefold()==handle.casefold()),None)
        if history or followers is not None:
            creator={**_benchmark(history),"creator":handle,"followers":followers,"records":history}
    if terms:
        # A separate group with timed media is intentionally biased towards larger posts.
        posts("Speech and frame coverage",focused(hasTranscript=True, hasMediaFrames=True),
              limit=4,projection="full")
    ref = _reference(sample,terms)
    if ref and room()>=api.prices.get("create_asset",2)+api.prices.get("search_contents_basic",2):
        name,asset=ref
        asset_id=attempt(name,lambda:api.run(o.Request(operation="assets",filters=asset))["asset_id"])
        if asset_id:
            similarity={"includes":{"values":[{"assetId":asset_id,"minScore":0.4}]}}
            posts(name,_body(q,terms,visualSimilarity=similarity),limit=6,visual=True)

    def relevance(row):
        caption=(row["caption"]+" "+" ".join(row["hashtags"])).casefold()
        matches=sum(phrase in caption for phrase in terms)
        diff=abs(row["duration"]-features["duration"]) if row["duration"] else 300
        return (-matches, -int("Caption" in row["reasons"]),diff,row["id"])
    basic=sorted((r for r in pool.values() if r["projection"]=="basic"
                  and (not sample or _beverage(r)[0])),key=relevance)
    selected=[]
    for label in ([ref[0]] if ref else [])+[k for k,_ in BANDS]:
        candidate=next((r for r in basic if label in r["reasons"] and r["id"] not in selected),None)
        if candidate:
            selected.append(candidate["id"])
    selected.extend(r["id"] for r in basic if r["id"] not in selected)
    allowance=8-sum(r["projection"]=="full" for r in pool.values())
    if selected and allowance>0:
        ids=selected[:allowance]
        posts("Rich metadata",o._filter(q.platform,id={"includes":ids}),limit=len(ids),projection="full")
    if sample:
        for row in pool.values():
            row["matched_topic"],row["match_reason"]=_beverage(row)
            row["reasons"].append(row["match_reason"])
            if not row["matched_topic"]:
                row["topic"]="Related search result"
    ranked=_display(pool.values(),features["duration"])
    for row in ranked:
        if row["duration"] and abs(row["duration"]-features["duration"])<=3:
            row["reasons"].append("Within 3 seconds")
    cohort=[r for r in ranked if r["matched_topic"]]
    result=_benchmark(cohort)
    # Deliberate coverage of each reach band. Never rank examples by views alone.
    if not ranked:
        detail="No usable results for this search."
    else:
        detail=f"{len(ranked)} {q.platform} posts across {len({r['creator'] for r in ranked})} creators."
        if sample:
            detail+=f" {len(cohort)} beverage matches inform the benchmark. Counts are cumulative."
        elif not terms:
            detail+=" Platform examples only. Add a topic for a more relevant comparison."
        else:
            detail+=" Reach bands sampled separately. Counts are cumulative."
    if errors:
        detail+=" Some lookups were unavailable."
    provenance=[{k:v for k,v in x.items() if k in {
        "operation","projection","retrieved_at","credits","cached","returned","usable","partial","label","aggregates","filter_hash"}}
        for x in api.log]
    coverage={k:sum(bool(r.get(k)) if isinstance(r.get(k),(list,str)) else r.get(k) is not None
                    for r in ranked) for k in ["creator","caption","published_at","duration","followers","views",
                    "likes","shares","comments","hashtags","mentions","transcript_chunks","ocr_frames",
                    "audio_title","popular_comment_count","comment_sentiment","country"]}
    coverage["full"]=sum(r["projection"]=="full" for r in ranked)
    return dict(status="live" if ranked else ("unavailable" if errors else "empty"),coverage=coverage,
                detail=detail,records=ranked,benchmark=result,creator_benchmark=creator,
                retrieved_at=datetime.now(timezone.utc).isoformat(),cached=False,
                credits_consumed=api.charged,credits_reserved=api.pending,provenance=provenance,errors=errors,query_terms=list(dict.fromkeys(terms + (SOL_CAPTION if sample else []))))


def _resolve(api,q,features,refresh,sample):
    terms=_terms(q,features,sample)
    db=api.db
    key=o._sha([api.workspace, "rich-v3",q.model_dump(),terms,features["duration"],sample])
    db.execute("CREATE TABLE IF NOT EXISTS live_queries (key TEXT PRIMARY KEY, saved REAL, payload TEXT)")
    if not refresh:
        hit=db.execute("SELECT payload FROM live_queries WHERE key=? AND saved>?",(key,time.time()-TTL_SECONDS)).fetchone()
        if hit:
            result=json.loads(hit[0])
            result.update(cached=True,credits_consumed=0,credits_reserved=0,detail="Cached query. "+result["detail"])
            for request in result["provenance"]:
                request["cached"]=True
            return result
    api.cache_scope=secrets.token_hex(16)
    result=_new_search(api,q,features,terms,sample)
    if result["status"]!="unavailable":
        with db:
            db.execute("INSERT OR REPLACE INTO live_queries VALUES(?,?,?)",
                       (key,time.time(),json.dumps(result,allow_nan=False)))
    return result


def fetch(features:dict, context:dict, folder:Path, refresh=False, sample=False) -> dict:
    """Return only authenticated search results, with explicit empty or unavailable states."""
    start=time.monotonic()
    error="Oriane access is not configured."
    api=None
    if o.configured():
        try:
            q=o.Query.model_validate(context)
            o.STORE.mkdir(parents=True,mode=0o700,exist_ok=True)
            headers={"Authorization":"Bearer "+os.environ["ORIANE_API_KEY"].strip()}
            with _LOCK, httpx.Client(base_url=o.HOST,headers=headers,timeout=18,trust_env=False,
                    follow_redirects=False) as client, closing(sqlite3.connect(o.STORE/"oriane.sqlite",timeout=8)) as db:
                api=Search(client,db,per_run=MAX_PER_QUERY)
                result=_resolve(api,q,features,refresh,sample)
            return {**result,"elapsed_ms":round((time.monotonic()-start)*1000)}
        except o.OrianeError as exc:
            error=str(exc)
        except (ValueError,TypeError,AttributeError,KeyError,IndexError,sqlite3.Error,OSError,httpx.HTTPError):
            error="Unable to validate the search response. Check the connection and wallet."
    return dict(status="unavailable",detail=error,records=[],benchmark=_benchmark([]),creator_benchmark=None,coverage={},
                errors=[error],query_terms=[],credits_consumed=api.charged if api else 0,
                credits_reserved=api.pending if api else 0,retrieved_at=None,cached=False,provenance=[],
                elapsed_ms=round((time.monotonic()-start)*1000))


def visual(asset,folder,index):
    """Find aesthetic references for one explicit frame. Never changes calibration."""
    if not o.configured():
        raise o.OrianeError("Configure Oriane to match frames.")
    if not asset.get("sample") and not o._opted_in("ORIANE_ALLOW_FRAME_UPLOAD"):
        raise o.OrianeError("Matching uploaded frames is disabled.")
    frames=asset["features"]["keyframes"]
    if not 0<=index<len(frames):raise ValueError("Choose a frame from this video.")
    frame=frames[index]
    data=next(o._frames({"keyframes":[frame]},folder),None)
    if not data:raise ValueError("The chosen frame is unavailable.")
    raw=data[1]
    if asset.get("sample"):
        # Only accept a byte-identical bundled still for the sample exemption.
        known=o.ROOT/"data"/"demo"/"original"/f"frame-{index}.jpg"
        if not known.is_file() or known.is_symlink() or known.read_bytes()!=raw:
            raise ValueError("The frame differs from the bundled sample.")
    payload={"type":"image","image":{"type":"base64","mediaType":"image/jpeg",
                                     "base64":base64.b64encode(raw).decode()}}
    platform=asset["context"]["platform"]
    try:
        headers={"Authorization":"Bearer "+os.environ["ORIANE_API_KEY"].strip()}
        with _LOCK, httpx.Client(base_url=o.HOST,headers=headers,timeout=24,trust_env=False,
                follow_redirects=False) as client, closing(sqlite3.connect(o.STORE/"oriane.sqlite",timeout=8)) as db:
            api=Search(client,db,per_run=14)
            if api.prices.get('create_asset',99)+6*api.prices.get('search_contents_basic',99)>14:
                raise o.OrianeError("Check Oriane prices before sending a frame.")
            aid=api.run(o.Request(operation="assets",filters=payload))["asset_id"]
            api.cache_scope="visual-v1-"+str(int(time.time()//900))
            similarity={"includes":{"values":[{"assetId":aid,"minScore":0.4}]}}
            q=o.Query.model_validate(asset["context"])
            terms=_terms(q,asset['features'],asset.get('sample',False))
            body=_body(q,terms,local=not bool(terms),visualSimilarity=similarity)
            rows=[r for r in api.search(body,limit=6,sort="visualSimilarity:desc") if r["platform"]==platform]
            for row in rows:
                row.update(matched_topic=False,reasons=[f'Visual match at {frame["time"]:.2f}s'])
            return dict(records=rows,retrieved_at=api.log[-1]["retrieved_at"],cached=api.log[-1]["cached"],
                        credits_consumed=api.charged,frame_time=frame["time"],frame_sha256=hashlib.sha256(raw).hexdigest())
    except o.OrianeError:raise
    except (OSError,ValueError,TypeError,AttributeError,KeyError,IndexError,sqlite3.Error,httpx.HTTPError):
        raise o.OrianeError("Could not validate visual results. Check the connection and wallet.") from None
