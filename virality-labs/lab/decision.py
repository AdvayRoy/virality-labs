"""Repeated-seed decision and self-contained, unsent, offline review document."""
import base64
import html
from statistics import mean
from urllib.parse import urlsplit
import numpy as np

from .simulation import simulate
from .media import STORE

LABELS={"engagement":"engagement rate","retention":"watch rate","shares":"share rate"}


def measure(result,objective):
    if not result["exposures"]:return 0.
    count={"retention":result["watches"],"shares":result["shares"],
           "engagement":sum(result[k] for k in ("likes","shares","saves","comments"))}
    return count[objective]/result["exposures"]


def decide(a,b,run):
    if b["parent_id"]!=a["id"] or a["evidence"]!=b["evidence"] or a["context"]!=b["context"]:
        raise ValueError("Cuts need the same context and references.")
    objective=a["context"]["objective"]
    pop=run["population"]
    n=30 if pop<=10000 else 10
    pairs=[]
    for index in range(n):
        seed=(run["seed"]+index)%(2**53)
        def trial(cut):
            result=None
            for msg in simulate(cut,seed,pop,emit_agents=False):
                if msg["type"]=="complete":result=msg["result"]
            return result
        x,y=trial(a),trial(b)
        if x["population_hash"]!=y["population_hash"]:raise ValueError("Population mismatch")
        pairs.append([seed,measure(x,objective),measure(y,objective)])
    diff=[y-x for _,x,y in pairs]
    wins=sum(d>0 for d in diff)
    losses=sum(d<0 for d in diff)
    metric=LABELS[objective]
    left=mean(x for _,x,y in pairs)
    right=mean(y for _,x,y in pairs)
    delta=(right-left)*100
    # Operational preference only. No significance or reliability claim.
    mixed=any(a["features"]["extractors"][k]!=b["features"]["extractors"][k]
              or "failed" in (a["features"]["extractors"][k],b["features"]["extractors"][k]) for k in ("speech","ocr"))
    strong=(max(wins,losses)>=.8*n and abs(delta)>=.1 and (wins-losses)*delta>0 and not mixed)
    title="Test cut B first" if strong and wins>losses else "Keep cut A as the control" if strong else "Test both cuts"
    detail=f"B led on {metric} in {wins} of {n} paired simulations ({delta:+.2f} pp on average). "
    detail+=("Check the text extraction before choosing." if mixed else
             "Validate with real viewers." if strong else "No clear decision under the test rule.")
    return dict(title=title,detail=detail,metric=metric,objective=objective,wins=wins,seeds=n,original=left,
                revised=right,delta_pp=delta,population=pop,pairs=pairs,extraction_warning=mixed,
                interval_pp=(np.quantile(diff,[.05,.95])*100).tolist())


def document(a,b,d,trial=""):
    """Standalone review. Only static, hash-pinned script code can run."""
    import hashlib
    import re
    from pathlib import Path

    def clean(value):
        return re.sub(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+"," ",str(value)).strip()

    def esc(value):
        return html.escape(clean(value),quote=True)

    def video(asset):
        with (STORE/asset["id"]/"video.mp4").open("rb") as stream:
            # A multiple of three ensures padding occurs only on the last chunk.
            while data:=stream.read(3*32768):
                yield base64.b64encode(data)

    def poster(asset):
        frame=STORE/asset["id"]/"frame-0.jpg"
        if frame.is_symlink() or not frame.is_file() or frame.stat().st_size>1_000_000:
            return ""
        data=frame.read_bytes()
        if not data.startswith(b"\xff\xd8"):
            return ""
        return 'poster="data:image/jpeg;base64,'+base64.b64encode(data).decode()+'"'

    def original_link(raw):
        try:
            url=urlsplit(str(raw))
        except ValueError:
            return None
        if url.scheme!="https":
            return None
        host=url.netloc.lower().removeprefix("www.")
        patterns={"tiktok.com":r"/@[\w.-]+/video/[0-9]+/?",
                  "instagram.com":r"/(?:p|reel)/[A-Za-z0-9_-]+/?",
                  "youtube.com":r"/shorts/[\w-]+/?","youtu.be":r"/[\w-]+/?"}
        if host=="youtube.com" and url.path=="/watch" and re.fullmatch(r"v=[\w-]+",url.query):
            return url.geturl().split("#")[0]
        if host in patterns and re.fullmatch(patterns[host],url.path):
            return f"https://{url.netloc}{url.path}"
        return None

    def observed():
        evidence=a["evidence"]
        def block(items,source,description):
            valid=[]
            for row in items:
                link=original_link(row.get("url"))
                if link and type(row.get("views")) is int:
                    valid.append((row,link))
            if not valid:
                return ""
            valid.sort(key=lambda pair:not bool(pair[0].get("published_at")))
            lines=[]
            for r,link in valid[:3]:
                date=(r.get("published_at") or "Date unavailable")
                views=r["views"]
                stats=[f'{"≈" if r.get("rounded_counts") else ""}{views:,} views']
                for key in ("likes","comments","shares"):
                    if type(r.get(key)) is int:
                        stats.append(f"{r[key]:,} {key}")
                creator=esc(r.get("creator","")).lstrip("@")
                platform={"tiktok":"TikTok","instagram":"Instagram","youtube":"YouTube"}.get(r.get("platform"),"Video")
                lines.append(f'<a class="example" href="{esc(link)}" target="_blank" rel="noopener noreferrer">'
                             f'<span><strong>@{creator}</strong><small>{platform} · {esc(date[:10] if r.get("published_at") else date)}</small></span>'
                             f'<span>{" · ".join(stats)}</span><span aria-hidden="true">↗</span></a>')
            return (f'<section class="refs"><h3>{source}</h3><p>{description}</p>{"".join(lines)}</section>')
        rows=[r for r in evidence.get("records",[]) if r.get("matched_topic", True)]
        live=evidence.get("status") in {"live","saved"}
        primary=block(rows,"Oriane search" if live else "Oriane reports",
                      "Selected posts from the original evidence set. Counts are snapshots and may be rounded.")
        extra=block([r for r in evidence.get("discovery",{}).get("records",evidence.get("live_records") or []) if r.get("matched_topic",True)],"Additional Oriane search",
                    "These saved search results provide context only. The trials used the original evidence set.")
        if not primary and not extra:
            return ""
        return ('<section class="context"><div class="eyebrow">Observed · Public posts</div>'
                '<h2>Reference clips</h2><p>Links open the public posts online. No review notes are shared.</p>'
                +primary+extra+'</section>')

    def bars():
        peak=max([abs(y-x) for _,x,y in d["pairs"]]+[.00001])
        for seed,x,y in d["pairs"]:
            size=31*abs(y-x)/peak
            yield (f'<i title="Seed {int(seed)} · {(y-x)*100:+.2f} pp" '
                   f'style="height:{size}px;transform:translateY({-size/2 if y>x else size/2}px);'
                   f'background:{"#ff744d" if y>x else "#cacacd"}"></i>')

    def conditions():
        cases=d.get("sensitivity",[])
        if not cases:return ""
        rows="".join(f'<div><small>{esc(c["label"])}</small><strong>{c["delta_pp"]:+.2f} pp</strong></div>' for c in cases)
        focus=cases[0].get("target")
        note=""
        if focus:
            note=(f'<h2>{esc(focus["audience"])} · {esc(focus["metric"])}</h2>'
                  f'<p>On the rendered files, A averaged {focus["original"]:.2%} and B averaged {focus["revised"]:.2%} '
                  f'per exposure. B led in {int(focus["wins"])} of {int(focus["seeds"])} paired simulations using seeds excluded from opening selection. '
                  'These are simulations under the same rules. Test with real people before relying on this difference.</p>')
        return ('<section class="checks">'+note+'<div class="eyebrow">Model assumptions</div>' 
                '<h2>What would change this result?</h2>'
                f'<p>Simulated {esc(d["metric"])} for B minus A in percentage points. Each case reuses the same {int(d["seeds"])} seeds.</p>'
                '<div class="scenarios">'+rows+'</div>'
                '<p>Reversal tests an extreme preference for quieter openings. No peer delivery disables exposure through shares. These scenarios cannot tell us which audience will actually show up.</p></section>')

    def fingerprint(asset):
        # The server hashes each playable file as it is created.
        if re.fullmatch(r"[a-f0-9]{64}",asset.get("sha256") or ""):
            return asset["sha256"]
        with (STORE/asset["id"]/"video.mp4").open("rb") as stream:
            return hashlib.file_digest(stream,"sha256").hexdigest()

    template=Path(__file__).with_name("brief.html").read_text(encoding="utf-8")
    script=template.split("<script>",1)[1].split("</script>",1)[0]
    signature=base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()
    lo,hi=d["interval_pp"]
    target={"engagement":"likes, saves, comments and shares","retention":"qualified views",
            "shares":"shares"}[d["objective"]]
    cells={
        "trial":esc(trial),"signature":signature,"project":esc(a["name"]),"title":esc(d["title"]),"detail":esc(d["detail"]),
        "metric":esc(d["metric"]),"original":f'{d["original"]:.2%}',"revised":f'{d["revised"]:.2%}',
        "delta":f'{d["delta_pp"]:+.2f} pp',"seeds":str(int(d["seeds"])),"population":f'{d["population"]:,}',
        "seedlist":", ".join(str(int(seed)) for seed,_,_ in d["pairs"]),"bars":"".join(bars()),
        "interval":f"{lo:+.2f} to {hi:+.2f} pp","changes":esc(b["edit"]["summary"]),
        "scenarios":conditions(),"observed":observed(),"target":target,
    }
    for key,asset in (("a",a),("b",b)):
        cells["duration_"+key]=f'{asset["features"]["duration"]:.3f}'
        cells["hash_"+key]=fingerprint(asset)
        cells["poster_"+key]=poster(asset)
    for part in re.split(r"(\{\{[a-z_]+\}\})",template):
        if part in ("{{video_a}}","{{video_b}}"):
            yield from video(a if part=="{{video_a}}" else b)
        elif part.startswith("{{"):
            yield cells[part[2:-2]]
        else:
            yield part
