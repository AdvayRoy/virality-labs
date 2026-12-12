"""Exercise one synthetic state with or without a peer share.

Run from the project root with python -m research.human.probe.
This reads no study data and changes no model parameters.
"""
import json

import numpy as np

from lab.model import Audience, BASE_RATE


def compare():
    one = np.ones(1)
    neutral = Audience(affinity=one/2, watch_logit=np.zeros(1), engagement=one,
                       sharing=one, activity=one, interest=one/2)
    rows = {}
    for social in (False, True):
        watch, actions = neutral.respond(
            ids=np.array([0]), social=np.array([social]), previous=np.zeros(1),
            memory=one/2, history=np.zeros((1, 4), dtype=bool),
            prior=BASE_RATE, share_scale=1.0,
        )
        rows["peer_share" if social else "feed_only"] = {
            "watch_probability": round(float(watch[0]), 4),
            "any_action_given_watch": round(float(actions[0].sum()), 4),
        }
    return {"type": "Synthetic one-state response check", "prior": BASE_RATE, **rows}


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
