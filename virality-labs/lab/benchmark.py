"""Describe a held-out metadata snapshot without passing its labels into a trial."""
from functools import lru_cache
import json
from pathlib import Path

import numpy as np

DATA=Path(__file__).resolve().parents[1]/"data"/"oriane_study.json"


@lru_cache(maxsize=1)
def rows():
    return json.loads(DATA.read_text())


def reference(topic,seconds,window):
    subset=[post for post in rows() if post["topic"]==topic and post["views"]>=100
            and (window=="both" or post["window"]==window)
            and abs(post["duration"]-seconds)<=3]
    summary=dict(n=len(subset),creators=len({p["creator"] for p in subset}),
                 lower=max(0,seconds-3),upper=seconds+3,topic=topic,window=window)
    if len(subset)<10:
        return summary
    rates=[(p["likes"]+p["shares"]+p["comments"])/p["views"] for p in subset]
    # Equal weights for posts. Narrow bins below 10%, then a single overflow bin.
    counts,_=np.histogram(rates,bins=[i/100 for i in range(11)]+[np.inf])
    return summary | dict(quartiles=np.quantile(rates,[.25,.5,.75]).tolist(),
                          histogram=counts.tolist(),median_views=float(np.median([p["views"] for p in subset])))
