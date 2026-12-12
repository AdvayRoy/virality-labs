"""E06–E08. Compute the numerical experiments from two locked video descriptors."""
import csv
import gzip
import hashlib
import json
import sys
from pathlib import Path
from statistics import mean,stdev
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from lab.simulation import simulate

SEEDS=list(range(42,72))
POP=10_000
COUNTS="reached exposures watches skips shares likes saves comments social max_hops".split()
D=ROOT/"data/demo"


def run(asset,seed=42,size=POP,log=False,save=False,**kw):
    h=hashlib.sha256()
    count=0
    records=[]
    def write(e):
        nonlocal count
        data=json.dumps(e,separators=(",",":"),sort_keys=True,allow_nan=False).encode()+b"\n"
        h.update(data)
        if save:records.append(data)
        count+=1
    packets=list(simulate(asset,seed,size,simulation_id=f"study-{seed}-{size}",
                          trace=write if log else None,emit_agents=log,**kw))
    result=packets[-1]["result"]
    if log:
        assert count==result["exposures"]==sum(len(p["updates"]) for p in packets[1:-1])
        assert size==len(packets[0]["agents"])
        result["trace_hash"]=h.hexdigest()
        if save:
            (HERE/"trace.ndjson.gz").write_bytes(gzip.compress(b"".join(records),mtime=0))
    return {k:result[k] for k in COUNTS+["seed","runtime_ms","population","population_hash"]+(['trace_hash'] if log else [])} | {
        "watch_rate":result["watches"]/result["exposures"],
        "share_rate":result["shares"]/result["exposures"]}


def freeze(left,right):
    # Store the measurements needed to reproduce the simulation, with no raw user uploads.
    manifest=json.loads((D/"devin.json").read_text())
    out=[]
    for a,tag in [(left,"source"),(right,"output")]:
        assert a["sha256"]==manifest[tag+"_sha256"]
        assert not a['context']['creator'] and a['evidence']['status']=='reports'
        out.append(dict(id=tag,sha256=a["sha256"],context=a["context"],
                        features={k:v for k,v in a['features'].items() if k not in ('keyframes','timeline')},
                        evidence={k:v for k,v in a["evidence"].items() if k in ("status","duration_reference")} |
                        {"records":[{k:r.get(k) for k in ('id','creator','platform','views','likes','engagement_rate','engagement_basis','matched_topic')} for r in a["evidence"]["records"]]}))
    assert out[0]['evidence']==out[1]['evidence']
    (HERE/'inputs.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n')


def main():
    a,b=json.loads((HERE/"inputs.json").read_text())
    for item,video in [(a,'source.mp4'),(b,'edited.mp4')]:
        assert item["sha256"]==hashlib.sha256((D/video).read_bytes()).hexdigest()
    pairs=[]
    for size in (10000,100000):
        trial=run(a,size=size,log=True,save=size==10000)
        replay=run(a,size=size,log=True)
        assert all(trial[k]==replay[k] for k in trial if k!="runtime_ms")
        pairs.append([trial,replay])
    raw=[]
    for seed in SEEDS:
        original,edited=run(a,seed),run(b,seed)
        assert original["population_hash"]==edited["population_hash"]
        raw+=[dict(cut="original",**original),dict(cut="devin",**edited)]
    with (HERE/"paired.csv").open("w",newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(raw[0]))
        writer.writeheader()
        writer.writerows(raw)
    summary={}
    for k in COUNTS+["watch_rate","share_rate"]:
        x=[r[k] for r in raw[::2]]
        y=[r[k] for r in raw[1::2]]
        diff=[v-u for u,v in zip(x,y)]
        summary[k]=dict(original=mean(x),edited=mean(y),delta=mean(diff),sd=stdev(diff),
                        q05_q95=np.quantile(diff,[.05,.95]).tolist(),positive=sum(d>0 for d in diff))
    sensitivity=[]
    for key,values in [("feed_scale",[.65,1,1.35]),("share_scale",[.5,1,1.5]),("social_scale",[0,1,1.5])]:
        for value in values:
            rows=[run(a,seed,**{key:value}) for seed in SEEDS[:10]]
            sensitivity.append(dict(knob=key,scale=value,means={k:mean(r[k] for r in rows) for k in COUNTS},trials=rows))
    result=dict(replay=pairs,paired=summary,sensitivity=sensitivity,example=raw[:2],seeds=SEEDS,
                population=POP,session=json.loads((D/"devin.json").read_text())["session_id"])
    (HERE/'paired.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(replay=[p[0]["exposures"] for p in pairs],watch=summary['watch_rate'],shares=summary['shares'])))


if __name__=="__main__":main()
