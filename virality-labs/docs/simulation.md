# NEURASCOPE and the audience experiment

## What a run means

A run asks how one clip propagates through a synthetic audience under stated assumptions. It estimates no probability of going viral. A watch means an agent accepted an impression. It does not measure watch time, completion or retention. A higher share count in a paired run gives a reason to test an edit in the real world.

The system separates three quantities.

| Quantity | Origin | Scope |
| --- | --- | --- |
| Reference rates | Oriane rows or published aggregate rates | Observed snapshots from a selected sample |
| Contextual prior | Robust fit to those rates plus explicit shrinkage | A starting point for the conditional action rules |
| Actions and reach | Synthetic agents, the video representation, recommendations and a directed network | Consequences of the model and its seed |

[Model code](../lab/model.py) fits the contextual prior and computes probabilities. [Simulation code](../lab/simulation.py) maintains the graph, draws exposures and actions, updates memory and emits the simulation record. Each agent has an integer ID from zero to population minus one. The number of exposed agents can be smaller than the population.

## What runs from OASIS

[MiroFish](https://github.com/666ghj/MiroFish) builds a knowledge graph, constructs profiles, manages parallel social simulations and synthesizes reports. Its [backend specification](https://github.com/666ghj/MiroFish/blob/main/backend/pyproject.toml) lists AGPL-3.0, Python 3.11–3.12, Flask, OpenAI, Zep, CAMEL and camel-oasis 0.2.5. This project contains no MiroFish source, model or assets.

[CAMEL OASIS](https://github.com/camel-ai/oasis) provides an agent graph, platform and channel, a step loop, database-backed actions and recommendation algorithms. Its [paper](https://arxiv.org/abs/2411.11581) describes interest and popularity ranking. The full 0.2.5 wheel targets Python 3.10–3.11 and depends on CAMEL, igraph, pandas and sentence-transformers among other packages. The laboratory uses a small subset that needs neither the full environment nor a paid model call.

[lab/oasis_recsys.py](../lab/oasis_recsys.py) contains two standalone upstream functions from the [Apache-2.0 release](https://pypi.org/project/camel-oasis/0.2.5/#files) used by MiroFish. The original function bodies and copyright header are preserved. The module omits other functions, global state and unrelated imports. The [license accompanies the code](OASIS-LICENSE.txt). Source file in the wheel is `oasis/social_platform/recsys.py`. SHA-256 of `camel_oasis-0.2.5-py3-none-any.whl` verified against PyPI was `9ebd6ba8e331495ee56b25cc63982188b94125dde499e5e9c00398a1d47e606d`.

Every tick calls both functions to compute feed eligibility. The local simulator supplies its own score inputs, agent state, graph, action policy, exposure process and event stream. It does not instantiate OasisEnv, run the OASIS LLM policy, operate a second platform, or reproduce the distribution algorithm of any actual platform.

## Context estimator

1. Keep same-platform, topic-matched records. Require a handle and a stable content ID. Remove duplicate IDs and the target ID. Require at least 100 views and a finite ratio in [0, 1]. The retrieval stage supplies the topic-match flag. An evaluation caller that omits it must prefilter the training pool.
2. Require five posts from at least three distinct creators. Compute the median of each creator's reported engagement rates, then the median across creators. This gives prolific creators the same weight as infrequent creators. Source-specific engagement definitions can differ. The model carries the definitions in its result.
3. If that pool is too small, try likes divided by views with the same eligibility checks. To convert this proxy to the response scale, divide by the assumed like fraction of 0.70. An insufficient pool yields an explicitly assumed starting rate of 0.06.
4. Cap the target at 0.25, then blend it with 0.06 using weight `creators / (creators + 8)`. For selected report examples cap the weight at 0.5. The cap, minimum counts and shrinkage are design assumptions. Selection bias remains.
5. Where the retrieval layer supplies a beverage duration band, mix the above rate equally with the midpoint of the two [published brand rates](https://www.oriane.xyz/reports/energy-drink-video-intelligence) in that band. This cross-platform statistic has no published stratum counts. The midpoint is an assumption about brand weights. Keep this reference fixed for paired runs and omit it entirely in holdout evaluation.

The estimator uses no outcome fields from the target clip. An evaluation caller must explicitly exclude held-out creators, duplicates, cross-posts and future rows before providing training records. There are no fitted individual watch, share, comment or save labels. No historical NEURASCOPE weights or metrics are used.

## Audience and state

The simulator assigns a seeded permutation of the population to five viewing styles with approximate proportions of 28%, 23%, 16%, 18% and 15%. These are synthetic segments. They do not describe real demographic groups. Each node has six distinct directed links within its group and one link to each other group. This gives exactly ten neighbors, with no self-link. Real networks may have much stronger hubs.

NEURASCOPE computes six centered channels from the video. They represent opening activity, motion and cut density, midrange brightness, audio energy, approximate spoken and visible word density, and log duration relative to 20 seconds. A missing measurement has zero contribution. An explicitly silent clip receives a low audio value. Word density depends on transcription and OCR quality.

An agent's latent interest in the requested topic is drawn from a Beta(2.2, 2.2) distribution. Segment-specific coefficients with independent normal deviations produce a style preference. The sigmoid of the preference dot product plus centered interest gives affinity. Each agent also receives an attention offset, engagement and sharing multipliers and an activity level. Numerical coefficients are explicit in `Audience.sample`. Different clips can change affinity without altering the initial population.

## Dynamics

One run comprises 24 ticks of 30 synthetic minutes each. This time scale controls ranking age only. It has no empirically measured mapping to elapsed platform time.

| Step | Rule |
| --- | --- |
| Recall | Memory starts at 0.5. Each tick moves it 10% toward neutral. |
| Personalized score | OASIS `normalize_similarity_adjustments` applies positive and negative memory to affinity over the normalized range [0, 1]. The result is clipped to that range. |
| Popularity | OASIS `calculate_hot_score` compares accumulated simulated likes per 10,000 agents with a fresh alternative carrying 25 likes. Both have zero dislikes. The difference is the heat term. |
| Distribution | Feed probability is `0.055 × feed_scale × (0.60 + 0.80 × sigmoid(1.5 × heat)) × (0.60 + 0.80 × personalized score) × activity × exp(−1.45 × prior exposures)`, capped at one. |
| Transfer | Each share can deliver a next-tick impression over each outgoing edge with probability `min(1, 0.65 × social_scale × recipient activity)`. The smallest passing edge draw wins among simultaneous senders. Peer attribution takes precedence over simultaneous feed delivery. |
| Exposure | At most one impression per tick and three per person per clip. The last tick's shares have no further delivery window. |
| Watch | The logit combines attention, affinity and opening signal, plus 0.55 for a peer exposure and 1.30 times centered memory, minus 0.72 per prior exposure. |
| Engagement | Given a watch, multiply the contextual prior by engagement propensity and `exp(1.4 × centered affinity + 0.30 × peer indicator − 0.25 × prior exposures)`. Scale by 0.70 for a like, 0.18 for a save, 0.10 for a comment and 0.20 times the sharing multiplier and share_scale for a share. Suppress previously taken interactions and rescale jointly if their sum exceeds 0.95. |
| Update | A single draw chooses a mutually exclusive interaction or a passive watch. Blend 62% previous memory with 38% response value. The response values for skip, passive watch and engagement are 0, 0.75 and 1. |

The model creates a feedback loop. The empirical prior influences likes, which affect future feed exposure. Shares create further impressions, which can lead to more shares. Repeated impressions retain interaction history and memory. Network effects therefore vary across seeds and creative inputs.

## Trace contract and audit

The initial packet lists each agent's segment index, affinity, one of its ten real peers and its relative sharing multiplier. A tick contains one compact update for every impression plus up to eight detailed examples selected for action diversity and peer transfers. The examples are illustrative. Use the complete trace for estimation.

| Field | Interpretation |
| --- | --- |
| simulation_id, seed, content_id | Run identity and content reference |
| tick, agent_id, segment | Time, target and viewing style |
| source, hop | −1 for a feed impression, otherwise the previous tick's sharing agent ID. Feed depth is zero. |
| previous_action, action, exposures | Prior state, current choice and cumulative impression count for that agent |
| affinity, memory_before, memory | Creative fit and memory before and after the event |
| p_feed, p_watch | Feed offer probability before any social override, then conditional watch probability on exposure |
| p_like, p_save, p_comment, p_share | Action probabilities **conditional on watching**, rounded to six decimals |

Reached counts distinct agents. Exposures equal watches plus skips. Watches include passive and engaged watches. Social counts all peer-sourced impressions, including revisits. The emitted action counts are mutually exclusive per impression. To approximate interaction rate per watch when comparing with a source defined by likes, comments and shares, omit saves. Platform views and modeled watches are different units.

## Reproducible comparisons

Use the same population, seed, reference pool, context and sensitivity scales. The simulator generates all agents' random draws for each tick even if only a subset receives an impression. Changing a creative cannot shift draws from one agent to another. A population fingerprint covers group membership, network, activity, interest, sharing propensity and transmission draws. Compare it across paired runs and check the contextual prior separately. Use the same NumPy build for exact replay. Elapsed milliseconds include trace callback work and exclude consumer waits. Timings vary across runs.

An offline check from the project directory uses the public report panel.

```python
from lab.oriane import published
from lab.simulation import simulate

features = {"duration": 18.0}
context = {"category": "Energy drinks", "platform": "tiktok"}
asset = dict(id="diagnostic", features=features, context=context,
             evidence=published(features, context))
trace = []
packets = list(simulate(asset, seed=723, population=10_000,
                        simulation_id="diagnostic", trace=trace.append))
result = packets[-1]["result"]
assert len(trace) == result["exposures"]
print(result["model"], result["reached"], result["social"])
```

Run `python -m pytest -q tests/test_simulation.py` to verify graph structure, exposure conservation, action history, peer ancestry, exact replay, input perturbations, OASIS ablations and scale limits. Use `emit_agents=False` when studying aggregate outcomes without sending a visualization. Set `feed_scale`, `share_scale` or `social_scale` between 0 and 3 to test claims against alternative assumptions.

A fixed seed removes one source of noise. It cannot validate the behavioral coefficients, rule out selection bias or establish a causal lift. Repetition across independent seeds quantifies Monte Carlo variability under the chosen model. A randomized publishing experiment would be needed to estimate real creative effects.
