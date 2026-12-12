# Held-out evaluation of NEURASCOPE

The experiment asks how closely aggregate estimates match reported engagement on selected short videos from creators withheld from model fitting. Lower mean absolute error (MAE) is better. Each post receives equal weight. A change of one percentage point means an absolute rate difference of 0.01. No ranking, probability of breakout or individual watch behavior was validated.

## E01 · What the sample measures

The [manifest](manifest.json) records the five source URLs, SHA-256 hashes, collection times, sampling conditions, exclusions and missing counts. The independent check matched the hashes of the five downloaded report pages to the manifest. The stored panel contains 137 distinct post IDs and 137 distinct links from 104 case-folded handles. Twelve redundant rows were collapsed and two IDs with conflicting view totals were excluded. The 118 posts with a published engagement rate represent 90 handles. The fragrance report lacks this label, so its 19 links remain available for browsing only.

The [energy drink report](https://www.oriane.xyz/reports/energy-drink-video-intelligence) contains the primary outcome definition, the sum of likes, comments and shares divided by views. It features standout clips and small accounts with high engagement. It supplies 18 selected examples across two platforms. It also reports aggregate duration bands. Those aggregates never enter this test because they may include held-out posts. The [Dubai report](https://www.oriane.xyz/reports/whats-being-said-about-dubai) gives a similar general formula but lacks a separate definition for its featured rows. [Beauty](https://www.oriane.xyz/reports/beauty-in-movement) and [tech hiring](https://www.oriane.xyz/reports/tech-hiring-signals) have uncertain rate definitions. All four panels are scored separately. The comparisons outside energy drinks are proxy stress tests.

Selection depends partly on performance. Counts can be rounded and accrue over different periods. Neither exposure histories nor a prior catalog with stable historical baselines for each creator is available. These data cannot identify a creator-relative breakout label, population rates, a publishing-time forecast or a causal effect.

## E02 · Baselines and outcome isolation

Each fold fits two medians, one across the training report and one restricted to the target platform. If that platform is absent the second baseline uses the first. The [production contextual estimator](../lab/model.py) receives at most 16 reference rows with matching platform and topic. With no original video for the target, relevance ties are resolved by content ID. The target contributes only an exclusion ID, platform and report membership. No target counts, engagement rates, followers or duration aggregates enter the estimates.

The estimator takes a median across creator medians and applies its existing shrinkage rules. Five of the 18 beverage folds have too few same-platform references for an empirical fit. They retain the default 6% assumption. No fold is dropped for poor performance. Training on an entire platform to estimate one unseen item remains a coarse test. It does not measure retrieval quality for arbitrary new topics.

## E03 · Unseen creators and later dates

Each test fold withholds one complete component combining a case-folded handle across platforms and any matching normalized text or thumbnail SHA-256 hashes. Training excludes that component. The implementation checks for overlapping IDs, handles and components. Edited reposts, alternate handles, revised captions and visually similar media can still cross the split. The TikTok-only sensitivity restricts both training and scoring to one platform to eliminate cross-platform matches. It also changes the population under study.

The temporal split uses the 63 dated beauty posts. March 2026 contributes 34 candidates. Fifteen are removed because the corresponding groups recur in the April–May test set. The remaining 19 train the models for 29 held-out posts from 23 handles, dated April 1 through May 11. Dates order publication only. A training outcome taken at the report snapshot could still include engagement received after a test post was published. This is a retrospective date split. The [grouped validation guidance](https://scikit-learn.org/stable/modules/cross_validation.html#cross-validation-iterators-for-grouped-data) explains the rationale for keeping dependent observations together.

| Separate evaluation | Posts | Handles | Empirical folds by post | Report median | Platform median | Prior | Simulation |
|---|---:|---:|---:|---:|---:|---:|---:|
| Energy drinks | 18 | 18 | 13 | 7.06 | 5.58 | 6.38 | 6.09 |
| Beauty | 63 | 38 | 63 | 3.39 | 3.31 | 3.78 | 3.92 |
| Tech careers | 22 | 22 | 22 | 2.72 | 2.06 | 2.31 | 2.48 |
| Dubai | 15 | 12 | 14 | 4.20 | 4.87 | 3.84 | 3.83 |
| Beauty, later dates | 29 | 23 | 29 | 3.71 | 3.66 | 4.44 | 4.63 |
| Energy drinks, TikTok only | 13 | 13 | 13 | 6.60 | 6.60 | 7.61 | 7.08 |

The final two rows reuse observations from the main panels. The four rightmost columns show MAE in percentage points.

## E04 · Exploratory feature ablation

A separate ridge regression isolates what can be learned from the report excerpts. For each modality, both arms use identical complete cases and creator splits. The control uses a platform indicator. Text adds log-transformed word and hashtag counts using log(1 + count), plus a question-mark indicator. Tech hiring supplies excerpts of speech. The other text comes from captions. The visual arm adds thumbnail brightness, contrast and chroma computed from public report images. The joint arm adds both sets. The code requires at least five complete training posts and three groups. It centers and scales inside each fold, fits an unpenalized intercept and uses a fixed penalty of 10 on standardized features. Output rates are clipped to [0, 1]. The penalty was never selected by test performance.

| Report and added predictors | Test posts | Control MAE | Expanded MAE | Paired change and 95% interval |
|---|---:|---:|---:|---:|
| Energy drinks · text | 11 | 4.10 | 3.41 | −0.69 [−1.53, +0.24] |
| Energy drinks · thumbnail | 18 | 6.06 | 5.46 | −0.60 [−1.86, +0.73] |
| Energy drinks · text and thumbnail | 11 | 4.10 | 4.05 | −0.05 [−1.15, +1.11] |
| Beauty · text | 63 | 3.83 | 3.86 | +0.03 [−0.21, +0.27] |

All columns of error use percentage points. Missing captions select a different subset, so compare arms within a row. Images represent a single thumbnail. No source-video motion, audio waveform or verified transcript from the entire panel was available. These tests do not validate the creative coefficients used in the production simulation.

## E05 · Does simulating viewers help?

The production simulator receives the exact fold-specific evidence and prior used in E02. Creative channels are neutral because the source videos are unavailable. Each estimate averages three separate rates from 10,000-agent runs with seeds 19, 117 and 2026. Numerators count simulated likes, comments and shares. Denominators count synthetic watches. Platform views and accepted simulated impressions may differ materially. The design tests the effect of the simulator's transformation of a contextual prior. It cannot separate network diffusion from changes induced by the other behavioral assumptions.

On the primary panel, simulation minus prior MAE was −0.29 percentage points with a paired interval of [−0.60, +0.04]. The platform median had lower measured error than either method. The TikTok-only subset showed a −0.53 point difference against the prior [−0.85, −0.14], but its platform median still won. On later beauty posts the simulation increased error by 0.18 points. The results provide no reliable evidence of an advantage over simple baselines.

For each comparison, 5,000 paired percentile bootstrap draws resample entire test components with replacement, retaining each component's rows and recomputing the post-weighted difference. Seed 15177 fixes the draws. These intervals condition on the fitted predictions and common simulation seeds. They omit refitting uncertainty, dependence between training folds, editorial selection, label errors and transport to another platform or period. The small samples and multiple exploratory contrasts preclude a confirmatory interpretation.

## Reproduce and audit

From the application directory with the project's Python environment active, run

```sh
python research/evaluate.py
```

No network or credentials are required. The [script](evaluate.py) reads the frozen [references](../data/oriane.json), [thumbnail statistics](../data/oriane_appearance.json) and manifest. It produces [empirical.json](empirical.json) and [predictions.csv](predictions.csv). The JSON records versions, settings, hashes, all measured contrasts and row counts. The CSV stores 118 creator holdouts, 29 later-date tests and 13 sensitivity tests. Its rate columns are fractions. The per-seed action and watch counts reconstruct each simulation score. Empty modality columns mean insufficient data. The `empirical_n` field in the CSV counts references used for a single prediction. In each JSON score table it counts tested posts that received an empirical prior. The `reference_ids` column lists those contributors, enabling checks against the original panel.
