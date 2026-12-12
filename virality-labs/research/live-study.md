# NEURASCOPE · Independent TikTok evaluation

**The topic median had the lowest error.** On 394 later posts from 377 held-out handles, the simulated interaction rate missed the observed rate by an average of 3.33 percentage points. The contextual model missed by 3.27 points and the training-set topic median by 3.24. These data do not support a predictive advantage for the simulator.

## Acquisition and scope

On December 12, 2026 the team queried [Oriane content search](https://connect.oriane.xyz/rest/docs) with an authenticated account. The [query manifest](../data/oriane_study_manifest.json) records two caption vocabularies, two month filters, two pages of 100 per combination, observed credit use of 1,600 and retrieval times. Every response indicated partial content and returned the requested 100 rows. The available results extended beyond those pages. Sorting by publication date descending concentrated the sample on August 30–31 and October 30–31 UTC. This is a narrow sample of indexed TikTok posts matching beverage or skincare phrases. No engagement, view, language or follower thresholds were applied in the queries.

The 800 rows included three repeated video IDs. All six copies were discarded. The [frozen dataset](../data/oriane_study.json) retains 794 unique IDs and 738 pseudonymous handles. Views range from 5 to 42 million with median 2,833.5. Interaction count equals likes plus comments plus shares on all 794 rows. The outcome is that sum divided by cumulative views. No watch time, individual decisions or fixed-age outcomes were observed.

## Test design

1. Exclude all six rows in three repeated normalized-caption groups. Reject training examples from any handle appearing in the later slice. This removes 23 August records from 20 overlapping handles. Distinct handles need not represent distinct people, and edited copies can still evade these checks.
2. Fit on 371 August posts from 359 handles. Score only the 394 October posts, evenly split between topics. The script checks disjoint video IDs, handles and normalized text hashes. No October outcomes, follower counts or raw captions enter fitting or retrieval.
3. Compute three training medians across all posts, within topic, and within the 16 reference candidates selected for each target. Candidate ranking uses the known topic, a preference for durations within three seconds, then hashed ID to break ties. The [production model](../lab/model.py) applies its normal reference eligibility checks, creator balancing and shrinkage. All 394 estimates had empirical support.
4. Use the same references and duration to run the [production simulator](../lab/simulation.py). No original footage, audio or on-screen text was available in this projection, so those creative channels have zero contribution. Each estimate averages three 10,000-agent runs with seeds 19, 117 and 2026. The simulated numerator includes likes, comments and shares. The denominator counts synthetic watches. A simulated watch may differ from a platform view.
5. Compare post-weighted mean absolute error (MAE) in percentage points. Use a paired percentile bootstrap with 5,000 resamples of whole test handles and seed 15177. The intervals condition on these fitted models, these seeds and these particular search windows. They omit training and selection uncertainty.

## Results

| Test set | Posts | All-post median | Topic median | Candidate median | Model prior | Simulation |
|---|---:|---:|---:|---:|---:|---:|
| All October | 394 | 3.27 | 3.24 | 3.25 | 3.27 | 3.33 |
| Beverages | 197 | 2.90 | 2.89 | 2.93 | 2.90 | 2.95 |
| Skincare | 197 | 3.64 | 3.59 | 3.58 | 3.63 | 3.72 |
| At least 100 views | 386 | 3.17 | 3.14 | 3.15 | 3.16 | 3.24 |
| Up to 120 seconds | 362 | 3.17 | 3.14 | 3.14 | 3.17 | 3.26 |

Lower values indicate better estimates. The final two rows restrict scoring to subsets of the same October holdout and leave the training data fixed. The full panel includes 79 videos longer than the studio upload limit. The duration subset covers the 362 eligible October videos.

Simulation increased MAE by **0.069 percentage points** relative to the contextual prior, with a paired 95% interval of **+0.038 to +0.099**. Relative to the topic median, simulation increased MAE by 0.092 points [+0.011, +0.173]. The prior's own difference from the topic median was +0.023 points [−0.042, +0.087]. Small differences on this sample should carry little weight outside the two time slices.

A separate ridge regression explored what could be learned from public metadata. It used an unpenalized intercept, predictors standardized using August data, a fixed penalty of 10 and nonnegative rate estimates. On identical test rows, adding log-transformed duration to a topic indicator reduced MAE from 3.49 to 3.34 points, a change of −0.152 [−0.257, −0.045]. Adding log-transformed word and hashtag counts and a question-mark indicator increased error to 3.38 points, a further change of +0.038 [−0.006, +0.081]. These exploratory contrasts do not establish an effect of changing duration or copy.

## Interpretation and reproducibility

August outcomes were measured in December and may include interactions after October. The relative age of posts differs by month. The results test retrospective estimation under a date split. No October handle had five distinct eligible August posts from which to build even a modest historical reference. A creator-relative breakout forecast and the effect of an edit on future engagement remain untested. Prospective validation requires fixed follow-up windows and independent random assignment of cuts to comparable audiences.

Run the [evaluation script](live_evaluate.py) from the application directory with its Python environment active.

```sh
python research/live_evaluate.py
```

The command uses only the frozen local data, with no additional Oriane credits. The [results file](live-study.json) contains source and model checksums, settings, training IDs, per-post predictions, reference IDs, per-seed counts and all tested contrasts. Raw rates are fractions. The per-seed pairs hold the interaction count and watch count in seed order. This study remains separate from the [public report evaluation](evaluation-method.md).
