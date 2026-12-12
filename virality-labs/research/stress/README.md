# How much does the SOL result depend on the assumptions?

**The default model gives the shorter cut a 0.59 percentage point lead in simulated engagement per exposure. Removing both responses to opening activity reduces that lead to 0.17 points.** That is a 72% reduction in this contrast. Removing the pace preference as well leaves 0.08 points. The [decision rule](../../lab/decision.py) requires at least 0.10 points, so this last setting would call for testing both cuts despite 27 wins for B.

A preference for quieter openings can reverse the ranking. In a deliberately severe stress test, reversing both opening effects gives A a 0.27 point lead. The available data cannot establish which audience response is realistic. This is an exploratory sensitivity analysis of **one previously selected edit**. It supplies no evidence that actual viewers will prefer B.

## What changed

A is the SOL original. B is the [Devin CLI edit](../../data/demo/devin.json) that removes the first 1.667 seconds. The [frozen study descriptors](../inputs.json) give the first two seconds of each clip an opening activity score of 0.3768 and 0.4908 respectively. The [measurement](../../lab/media.py#L150) combines motion, contrast and audio power. It cannot measure curiosity or comprehension.

The [audience model](../../lab/model.py#L137) centers this score on 0.5 and uses it twice. The first path adds 0.58 times the centered score directly to the log odds of watching. The second includes the centered score in a viewer's creative preferences. Its segment coefficients range from 0.46 to 1.45, with individual variation. The resulting affinity affects feed delivery, watch probability and later actions. Removing either path changes subsequent exposures too.

- **Opening** scales both paths by 0.5, 0 or −1. The two single-path tests each remove one path and retain the other. Reversal is a sign check without a fitted probability of occurrence.
- **Creative preference** scales the entire six-channel preference contribution, including individual deviations. Latent topic interest, attention, activity and the separate direct opening effect remain. The null removes the direct opening effect too.
- **Duration and pace** are distinct [feature channels](../../lab/model.py#L105). The brevity test removes the log-duration term alone. Both text-density values saturate at 0.5. The pace test removes the blend of motion and detected cuts per second. Cut rate itself depends on duration. The receipt test substitutes 10.333334 seconds for B's frozen video-stream duration of 10.292 seconds while holding the measured cut rate and other descriptors fixed. None of these creates a new video.
- **Peer delivery** changes the [tie threshold](../../lab/simulation.py#L99) from 0.65 × recipient activity to zero or 1.5 times its default. Probabilities saturate at one. Sharing remains available. Removing delivery reduces mean B exposures from 9,856 to 9,337 with a smaller change in the A/B engagement rate difference.
- **Controls** repeat A against itself, remove all creative response from both clips, and exchange A and B. The first two match exactly on every aggregate and segment count for every seed. Exchanging the clips negates each paired difference.

These perturbations overlap. The 72% reduction describes the difference between two model settings. It cannot partition the effect into independent causal shares.

## Paired results

The primary metric is likes, saves, comments and shares divided by simulated exposures, including repeats. Each watch can lead to at most one of those actions. Each row averages 30 within-seed differences, B minus A, weighting each seed equally. All differences are percentage points (pp). Watch and share also use exposures as their denominator. W/T/L counts B wins, ties and losses using unrounded rates. The 5th and 95th percentiles summarize simulation variation across seeds, with no coverage claim for real audiences.

| Setting | A | B | Δ pp | 5th to 95th pp | W/T/L | Watch Δ pp | Share Δ pp |
|---|---:|---:|---:|---:|---:|---:|---:|
| Published model | 6.079% | 6.666% | +0.587 | +0.434 to +0.759 | 30 / 0 / 0 | +3.197 | +0.100 |
| Half opening response | 6.294% | 6.685% | +0.391 | +0.251 to +0.510 | 30 / 0 / 0 | +1.965 | +0.063 |
| No direct opening effect | 6.226% | 6.679% | +0.453 | +0.327 to +0.631 | 30 / 0 / 0 | +1.751 | +0.080 |
| No opening preference | 6.373% | 6.690% | +0.317 | +0.199 to +0.405 | 30 / 0 / 0 | +2.099 | +0.052 |
| No opening response | 6.535% | 6.702% | +0.166 | +0.078 to +0.243 | 29 / 0 / 1 | +0.651 | +0.025 |
| Reversed opening response | 7.016% | 6.745% | -0.271 | -0.406 to -0.191 | 0 / 0 / 30 | -1.904 | -0.054 |
| Half creative preference | 5.791% | 6.168% | +0.377 | +0.268 to +0.498 | 30 / 0 / 0 | +2.349 | +0.070 |
| No creative preference | 5.489% | 5.627% | +0.137 | +0.076 to +0.209 | 30 / 0 / 0 | +1.486 | +0.018 |
| No brevity preference | 5.993% | 6.532% | +0.539 | +0.360 to +0.723 | 30 / 0 / 0 | +3.055 | +0.092 |
| Use edit receipt duration | 6.079% | 6.662% | +0.583 | +0.424 to +0.761 | 30 / 0 / 0 | +3.195 | +0.099 |
| No pace preference | 6.126% | 6.613% | +0.487 | +0.357 to +0.626 | 30 / 0 / 0 | +2.818 | +0.091 |
| No opening or pace effect | 6.578% | 6.657% | +0.078 | -0.017 to +0.138 | 27 / 0 / 3 | +0.291 | +0.016 |
| No peer delivery | 5.945% | 6.506% | +0.561 | +0.423 to +0.669 | 30 / 0 / 0 | +3.201 | +0.097 |
| 1.5× peer delivery scale | 6.133% | 6.715% | +0.582 | +0.391 to +0.764 | 30 / 0 / 0 | +3.183 | +0.096 |
| No creative response | 5.633% | 5.633% | +0.000 | +0.000 to +0.000 | 0 / 30 / 0 | +0.000 | +0.000 |
| Original against itself | 6.079% | 6.079% | +0.000 | +0.000 to +0.000 | 0 / 30 / 0 | +0.000 | +0.000 |
| Swap the two cuts | 6.666% | 6.079% | -0.587 | -0.759 to -0.434 | 0 / 0 / 30 | -3.197 | -0.100 |

## Reproduce and inspect

From the repository root, run `python -B research/stress/diagnostic.py` in the project environment. The run used Python 3.14.7 and NumPy 2.5.5. It requires no network calls or credentials. The [driver](diagnostic.py) regenerates [per-seed counters and rates](pairs.csv) and [the compact summary](summary.json) only. The latter stores A and B as fractions and differences in percentage points.

The driver pins the study inputs, CSV and model sources by SHA-256 and checks both video hashes against the edit receipt. The baseline reproduces all ten recorded counts and population fingerprints for every one of the 60 rows in the [original study](../paired.csv). Each of 17 conditions uses the same 30 seeds (42–71), 10,000 agents and 24 ticks. All 1,020 runs retain the same context and 8.075% response prior from the frozen published panel of 13 creators and under-30-second band. The prior enters a conditional response rule. It is distinct from the model's realized engagement per exposure.

The driver gives the existing [simulation](../../lab/simulation.py#L73) a private sampler namespace for coefficient tests. It preserves full-population random draws, uses the same graph and latent traits within each seed, and checks population fingerprints. Feed, memory and peer cascades can still diverge as actions change. No live module, study input or production setting changes. The 30 seeds describe a single creative pair under shared model rules. Establishing actual lift would require a randomized viewer test with a fixed outcome and exposure definition.
