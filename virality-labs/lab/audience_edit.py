"""Compare candidate openings for a selected viewing style before a Devin render."""
from statistics import mean
from . import media, model, openings
from .timeline import validate

GOALS = ("watch", "engagement", "shares")


def _rate(row, goal):
    if not row["exposures"]:
        raise media.MediaError("Increase the simulated population for this audience.")
    counts = {"watch":row["watches"], "shares":row["shares"],
              "engagement":sum(row[k] for k in ("likes","comments","saves","shares"))}
    return counts[goal] / row["exposures"]


def candidates(path, asset):
    f=asset["features"]
    end=min(f["duration"],120.)
    if end<2.6:
        raise media.MediaError("Use at least 2.6 seconds for the audience opening test.")
    _,_,contrast,motion,power,_,_,_=media.descriptors(path,f)
    size=media.RATE*2
    candidates=[]
    for i in range(len(motion)-size+1):
        start=round(i/media.RATE,3)
        if i and (start<.5 or start+2>end-.1):continue
        span=slice(i,i+size)
        movement=motion[span].copy()
        movement[0]=0
        values=[float(movement.mean()),min(1.,3.5*float(contrast[span].mean())),float(power[span].mean())]
        score=round(.55*values[0]+.25*values[1]+.2*values[2],4)
        candidates.append(dict(start=start,hook=score,motion=round(values[0],4),
                               contrast=round(values[1],4),audio=round(values[2],4)))
    if len(candidates)<2 or abs(candidates[0]["hook"]-f["hook"])>.00011:
        raise media.MediaError("The opening measurement could not be reproduced. Reanalyze the source.")
    candidates[0]["hook"]=f["hook"]
    selected=[candidates[0]]
    # Original plus up to four separated tests. Both visual and audio peaks
    # can enter the shortlist. No result from the simulator is used here.
    for metric in ("hook","audio","motion","contrast"):
        pool=[p for p in candidates if min(abs(p["start"]-q["start"]) for q in selected)>=.5]
        if not pool:break
        selected.append(max(pool,key=lambda p:(p[metric],p["hook"],-p["start"])))
    return selected


def screen(path, asset, run):
    rows=candidates(path,asset)
    seeds=5 if run["population"]<=10000 else 3
    base=None
    for row in rows:
        copy={**asset,"features":{**asset["features"],"hook":row["hook"]}}
        trials=[openings._trial(copy,(run["seed"]+i)%2**53,run["population"]) for i in range(seeds)]
        if base is None:base=trials
        if any(x["population_hash"]!=y["population_hash"] for x,y in zip(base,trials)) or base[0]["population_hash"]!=run["result"]["population_hash"]:
            raise media.MediaError("Audience changed. Run the original again.")
        row["rates"]=[{goal:[_rate(r if k==0 else r["segments"][k-1],goal) for r in trials]
                       for goal in GOALS} for k in range(1+len(model.SEGMENTS))]
    return dict(candidates=rows,seed=run["seed"],population=run["population"],seeds=seeds)


def plan(asset, report, audience, goal):
    names=("All viewers",*model.SEGMENTS)
    if type(audience) is not int or not 0<=audience<len(names) or goal not in GOALS:
        raise ValueError("Unknown audience or goal.")
    rows=report["candidates"]
    base=rows[0]["rates"][audience][goal]
    comparisons=[]
    for p in rows:
        rates=p["rates"][audience][goal]
        comparisons.append({k:v for k,v in p.items() if k!="rates"} |
                           dict(rate=mean(rates),delta_pp=100*(mean(rates)-mean(base)),
                                wins=sum(b>a for a,b in zip(base,rates))))
    # Always disclose the strongest *alternative*, even if A leads.
    pick=max(comparisons[1:],key=lambda p:(p["rate"],-p["start"]))
    a,b=pick["start"],round(pick["start"]+2,3)
    spec=validate(asset, [dict(start=s,end=t,speed=1) for s,t in
                   [(a,b),(0,a),(b,min(120.,asset["features"]["duration"]))]])
    spec["changes"]=[f"Move {a:.3f}–{b:.3f}s to the front, then play the remaining footage in source order. Preserve the audio and frame."]
    spec["target"]=dict(audience=names[audience],goal=goal,selected=pick,control=comparisons[0],
            windows=comparisons,population=report["population"],seeds=report["seeds"],seed=report["seed"],
            method="Paired simulated rates per exposure. Only opening activity varies. Other channels and references stay fixed. These screening estimates are not validated lift.")
    return spec
