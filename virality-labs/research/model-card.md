# NEURASCOPE · Model card

**Release 01 · 12 December 2026**  
Intended for editors choosing what to test. A run describes synthetic behavior under one distribution policy. No calibrated breakout probability, watch-time forecast or expected return on ad spend is available.

## What was fitted

The contextual estimator uses Oriane examples from the requested platform and topic. It computes per-creator medians, then shrinks their median toward a 6% assumption. It requires five distinct posts, three creators and at least 100 views per eligible reference. It can use a scaled like rate as a proxy. Sparse cases use an explicit fallback. The original SOL trial also includes the midpoint of two published beverage-brand rates. Neither arm can change its evidence or duration stratum. Missing data, capping, eligibility, interest distributions and weights are specified in [the model specification](../docs/simulation.md).

Two offline evaluation scripts fit ridge regressions to measure the incremental contribution of available features. Their coefficients do not drive the app. No model was trained on individual watch or skip events. The prior project supplied no weights, code, assets or scores.

## What was assumed

The simulator assigns five fictional response styles, latent interests, attention, social ties, history and reaction parameters. Six creative channels include early motion, overall pace, brightness, sound, word density and duration. These influence affinity and action probabilities. Opening activity uses 55% motion, 25% contrast and 20% audio. The coefficients, discrete actions, repeat limit and distribution policy are hypotheses. Local Apple Vision and Whisper tiny are optional. Both can miss text or produce artifacts. The appearance signature encodes spatial color, without semantic recognition.

At each tick two ranking functions from CAMEL OASIS 0.2.5 adjust the feed. The local engine draws responses and propagates shares. One accepted impression counts as one watch. One engagement is possible per encounter. A repeat counts toward exposures and a person counts only once toward reach.

## What was measured

- The [public panel](manifest.json) covers 137 selected examples by 104 handles. On 18 held-out beverage posts the platform median, prior and simulation had absolute errors averaging 5.58, 6.38 and 6.09 percentage points respectively.
- A [separate authenticated panel](live-study.md) covers 794 unique TikToks from two narrow windows. Training used 371 August posts. Testing used 394 October posts by 377 unseen handles. The topic median, prior and simulation had errors of 3.24, 3.27 and 3.33 points. Simulation increased error versus the prior by 0.069 points with a paired creator bootstrap interval of +0.038 to +0.099. These snapshots were collected in December, with unequal time for outcomes to accrue.
- In these retrospective tests, the proxy label uses observed likes, comments and shares divided by views where defined. The simulator uses those three actions per simulated watch. These denominators may differ. Original footage for the panels was unavailable, so full creative response was untested.
- For [SOL and the verified Devin Cloud cut](cloud-comparison.json), the studio measures all four actions including saves per exposure. The means were 6.08% and 6.66% over 30 paired seeds. The edit rule and the response model both use motion. A positive modeled difference on one chosen pair cannot establish a causal benefit.
- The optional TikTok duration explorer pools posts within three seconds of rounded clip length and with at least 100 views. It reports the unweighted distribution of interactions per view from either or both date windows. It suppresses rates for fewer than ten posts. Its results never feed the model or edit decision.

## Limits and recommended use

Use the tool to produce alternative cuts, inspect assumptions and plan human tests. Avoid automated publishing, targeting real individuals, allocating budgets from scores, or comparing synthetic styles to demographic groups. Query and platform selection, language, indexing coverage, unknown cross-posts, missing audio, noisy OCR, update lag and network assumptions can all change results. Compare matched cuts only. Review message integrity, claims, speech and required disclosures after any edit.

The decision rule suggests one version when it leads on at least 80% of seeds with a mean gap of at least 0.10 percentage points in that direction and comparable extraction states. This is a screening heuristic. Seed ranges describe conditional simulation noise alone. No creator in the later study had five eligible prior examples. Creator-relative prediction remains open.

Next, randomize original and proposed cuts across distinct, comparable consenting audiences with matched delivery. Pre-register a seven-day primary rate, guardrails and stopping rule, then evaluate on unseen creators. See [the research paper](report.pdf) for protocol, sensitivity and references.
