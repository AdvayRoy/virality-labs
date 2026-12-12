"""Check study hashes and recalculate reported counts without API credentials."""
from pathlib import Path
from hashlib import sha256
from statistics import mean
import json
import gzip
import math
import sys

R=Path(__file__).resolve().parent
ROOT=R.parent
sys.path.insert(0,str(ROOT))
from lab import benchmark,decision,model


def require(condition,label):
    if not condition: raise ValueError(label)


def load(name):return json.loads((R/name).read_text())


def check():
    public=load('empirical.json')
    live=load('live-study.json')
    pair=load('paired.json')
    for f,h in (load('manifest.json')['files'] | live['settings']['sha256']).items():
        require(sha256((ROOT/f).read_bytes()).hexdigest()==h,f)
    require(sha256((R/'predictions.csv').read_bytes()).hexdigest()==public['predictions_sha256'],'prediction checksum')
    require(len(benchmark.rows())==794 and len(live['predictions'])==394,'study sizes')
    require(set(live['train_ids']).isdisjoint(row['id'] for row in live['predictions']),'test leakage')
    train=set(live['train_ids'])
    for row in live['predictions']:
        require(set(row['reference_ids'])<=train,'reference leakage')
        require(math.isclose(mean(a/b for a,b in row['counts']),row['simulation']),'per-post rate')
    for k,value in live['overall']['mae_pp'].items():
        error=mean(abs(row['observed']-row[k]) for row in live['predictions'])*100
        require(math.isclose(error,value),k+' MAE')
    for first,second in pair['replay']:
        require(first['trace_hash']==second['trace_hash'] and first['population_hash']==second['population_hash'],'seed replay')
    first=pair['replay'][0][0]
    trace=gzip.decompress((R/'trace.ndjson.gz').read_bytes())
    require(sha256(trace).hexdigest()==first['trace_hash'],'trace integrity')
    rows=list(map(json.loads,trace.splitlines()))
    require(len(rows)==first['exposures'] and len({r['agent_id'] for r in rows})==first['reached'],'exposure count')
    require(sum(r['action']=='share' for r in rows)==first['shares'],'share count')
    require(sum(r['source']>=0 for r in rows)==first['social'],'peer exposures')
    demo=ROOT/'data/demo'
    for receipt,clip in [('cloud','cloud.mp4'),('devin','edited.mp4')]:
        proof=json.loads((demo/(receipt+'.json')).read_text())
        for file,field in [('source.mp4','source_sha256'),(clip,'output_sha256')]:
            require(sha256((demo/file).read_bytes()).hexdigest()==proof[field],file)
    a,b=load('inputs.json')
    b['parent_id']=a['id']
    b['features']=json.loads((demo/'cloud/features.json').read_text())['features']
    repeat=decision.decide(a,b,dict(population=10000,seed=42))
    expected=load('cloud-comparison.json')
    require(repeat['wins']==expected['wins'] and all(math.isclose(x,y) for pair1,pair2 in zip(repeat['pairs'],expected['pairs'],strict=True) for x,y in zip(pair1,pair2,strict=True)),'cloud comparison')
    # Paired sensitivity test only. The frozen research split above is unchanged.
    observed=load("search-comparison.json")
    snap=ROOT/"data"/"oriane_rich.json"
    require(sha256(snap.read_bytes()).hexdigest()==observed["sha256"],"search snapshot")
    a["evidence"]=b["evidence"]=json.loads(snap.read_text())
    require(model.benchmark(a)==observed["prior"],"saved reference selection")
    alt=decision.decide(a,b,dict(population=observed["population"],seed=observed["first_seed"]))
    require(all(math.isclose(x,y) for l,r in zip(alt["pairs"],observed["summary"]["pairs"],strict=True)
                for x,y in zip(l,r,strict=True)),"alternate comparison")
    print("Oriane snapshot",observed["screens"],"retrieved,",observed["matches"],"matched,",
          observed["prior"]["reference_count"],"in prior. Paired change",round(alt["delta_pp"],3),"simulated pp.")
    print('Study inputs, split, prediction checksum and MP4 receipts verified.')
    print('Seed 42',len(rows),'events,',first['social'],'social exposures.')
    print('Cloud edit',repeat['wins'],'/',repeat['seeds'],'pairs favor B,',round(repeat['delta_pp'],3),'simulated percentage points.')


if __name__=='__main__':check()
