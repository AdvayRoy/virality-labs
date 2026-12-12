"""Video-level secondary analysis. Run from the project root with python research/neuro/regions.py [CSV directory]."""
import json,sys
from pathlib import Path
import numpy as np
from analyze import FILES,BRAIN,source

P=9999
SEED=713
def residual_matrix(x):
    """PRESS residuals for OLS with an intercept, algebraically equal to 32 refits."""
    x=np.column_stack((np.ones(len(x)),x))
    q,r=np.linalg.qr(x,mode="reduced")
    assert np.linalg.matrix_rank(r)==len(r)
    m=np.eye(len(x))-q@q.T
    assert m.diagonal().min()>1e-9
    return m/m.diagonal()[:,None]

def study(rows):
    cols=lambda fields: np.array([[float(r[f]) for f in fields] for r in rows])
    x=cols(BRAIN)
    y=cols(['AggViewPerc','AggViewFreq'])
    y[:,1]=np.log(y[:,1])
    assert len(x)==32 and np.isfinite(x).all() and np.isfinite(y).all()
    reference=json.loads(Path(__file__).with_name('summary.json').read_text())['primary']
    null=np.random.default_rng(SEED)
    perm=np.array([null.permutation(len(x)) for _ in range(P)])
    out={}
    for i,k in enumerate(['duration','frequency']):
        vals=y[:,i]
        groups=[]
        for mask in range(16):
            idx=[j for j in range(4) if mask & (1<<j)]
            z=x[:,idx]
            m=residual_matrix(z)
            err=m@vals
            # Cross-check PRESS against direct deletion fits for every subset.
            a=np.column_stack([np.ones(len(x)),z])
            for j in range(len(x)):
                take=np.arange(len(x))!=j
                direct=a[j]@np.linalg.lstsq(a[take],vals[take],rcond=None)[0]
                assert abs(direct-(vals[j]-err[j]))<1e-8
            groups.append(dict(mask=mask,rmse=float(np.mean(err**2)**.5),mae=float(np.mean(abs(err))),errors=err.round(7).tolist()))
        assert abs(reference[k]['models']['brain']['rmse']-groups[15]['rmse'])<1e-6
        # Permute outcomes across videos, refitting each fold with the fixed full specification.
        null_rmse=np.sqrt(np.mean((vals[perm]@m.T)**2,axis=1))
        p=(1+int(np.sum(null_rmse<=groups[15]['rmse'])))/(1+P)
        out[k]=dict(models=groups,permutation_p=p,adjusted_p=min(1,2*p),null_quantiles=np.quantile(null_rmse,[.025,.5,.975]).tolist())
        print(k,'baseline',groups[0]['rmse'],'4 regions',groups[15]['rmse'],'adjusted p',out[k]['adjusted_p'])
    return dict(regions=BRAIN,outcomes=out,permutations=P,seed=SEED,videos=len(x))
if __name__=='__main__':
    data=study(source(*FILES['primary'],sys.argv[1] if len(sys.argv)>1 else None))
    Path(__file__).with_name('regions.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
