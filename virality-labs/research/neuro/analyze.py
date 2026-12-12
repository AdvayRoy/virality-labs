"""Reproduce continuous models in Tong et al. (2020), Table 1.
python research/neuro/analyze.py [directory-containing-the-two-original-CSVs]
Without a directory, fetch the two public video-level tables directly from OSF.
No participant-level data or coefficients are transferred to the product.
"""
import csv, io, json, hashlib, sys
from pathlib import Path
import numpy as np

FILES = {
    'primary': ('motionexclusions','j9csk','27e445aab669a319438b86d596b1701335ea4c9c71ffce04cf79256df6d62fe6'),
    'sensitivity': ('unfamiliar','mvzfy','70dd846c14f5114f60de0a5b61942ca2424bb61420f88ddda8a9fdaa26b0d90b')
}
BRAIN = ['nacc_onset_mean','aIns_onset_mean','mpfc_onset_mean','pcc_onset_mean']
RATINGS = ['PosArousal','NegArousal']

def source(name, ref, sha, folder):
    if folder:
        data = (Path(folder)/f'aggregate_forecasting_{name}_data.csv').read_bytes()
    else:
        import httpx
        response = httpx.get(f'https://osf.io/download/{ref}/',follow_redirects=True,timeout=40)
        response.raise_for_status()
        data = response.content
    if hashlib.sha256(data).hexdigest() != sha:
        raise ValueError('Source changed. Review before using.')
    rows = list(csv.DictReader(io.StringIO(data.decode('utf-8-sig'))))
    assert len(rows)==len(set(row['Video'] for row in rows))==32
    return rows

def fit(x,y,train):
    # Training-only standardization, intercept. No outcome-guided variable selection.
    if x.shape[1]:
        x=(x-x[train].mean(axis=0))/x[train].std(axis=0,ddof=1)
    x=np.column_stack((np.ones(len(y)),x))
    coef,_,rank,_ = np.linalg.lstsq(x[train],y[train],rcond=None)
    assert rank==x.shape[1]
    return x @ coef

def evaluate(rows,target,behavior):
    y=np.array([float(r[target]) for r in rows])
    if target=='AggViewFreq':
        y=np.log(y)
    cols={'mean':[], 'behavior':[behavior], 'ratings':RATINGS, 'brain':BRAIN, 'combined':[behavior]+RATINGS+BRAIN}
    idx=np.arange(len(y))
    results={}
    for name, fields in cols.items():
        x=np.array([[float(r[k]) for k in fields] for r in rows])
        assert np.isfinite(x).all() and np.isfinite(y).all()
        fitted=fit(x,y,idx)
        adj=1-(np.sum((y-fitted)**2)/(len(y)-len(fields)-1))/y.var(ddof=1)
        pred=np.array([fit(x,y,idx!=i)[i] for i in idx])
        errors=abs(y-pred)
        results[name]=dict(adj_r2=round(float(adj),7),rmse=round(float(np.mean(errors**2)**.5),7),
            mae=round(float(errors.mean()),7),predictions=pred.round(6).tolist())
        if name=='mean':
            baseline=errors
        else:
            results[name]['closer_than_mean']=int(np.sum(errors<baseline))
    return dict(observed=y.round(6).tolist(),models=results)

def influence(rows,target,behavior):
    # Refit all models after removing one video at a time, then cross-validate
    # on each of the 32 reduced panels. Ranges are descriptive, not intervals.
    panels=[evaluate(rows[:i]+rows[i+1:],target,behavior)['models'] for i in range(len(rows))]
    return {k:{'min':min(m[k]['rmse'] for m in panels),'max':max(m[k]['rmse'] for m in panels),
               'beats_behavior':sum(m[k]['rmse']<m['behavior']['rmse'] for m in panels),
               'beats_mean':sum(m[k]['rmse']<m['mean']['rmse'] for m in panels)} for k in panels[0]}

def run(folder=None):
    out={'source':'https://osf.io/6c4xd/', 'videos':32}
    for sample,info in FILES.items():
        rows=source(*info,folder)
        if sample=='primary':primary_rows=rows
        out[sample]={'duration':evaluate(rows,'AggViewPerc','VidViewPerc'),
                     'frequency':evaluate(rows,'AggViewFreq','saidYesLin')}
        for outcome, result in out[sample].items():
            print(sample,outcome,[(k,round(m['adj_r2'],3),round(m['rmse'],4),m.get('closer_than_mean')) for k,m in result['models'].items()])
    rows=primary_rows
    out['influence']={key:influence(rows,t,b) for key,t,b in [
        ('duration','AggViewPerc','VidViewPerc'),('frequency','AggViewFreq','saidYesLin')]}
    table={'duration':([.354,-.024,.158,.509],[.097,.122,.120,.097]),
           'frequency':([-.004,.005,.279,.231],[.870,.854,.790,.875])}
    for target,(adj,rmse) in table.items():
        for i,key in enumerate(['behavior','ratings','brain','combined']):
            m=out['primary'][target]['models'][key]
            assert round(m['adj_r2'],3)==adj[i] and round(m['rmse'],3)==rmse[i]
    return out

if __name__=='__main__':
    data=run(sys.argv[1] if len(sys.argv)>1 else None)
    Path(__file__).with_name('summary.json').write_text(json.dumps(data,indent=2)+'\n')
