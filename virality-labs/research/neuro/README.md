# How well does a laboratory predict viewing on YouTube?

This is a secondary analysis of public, video-level summary data. It uses no participant records. It contains no medical advice, physiological measurements collected by Virality Labs or evidence of a clinical effect.

## Source and scope

[Tong et al., PNAS (2020), Table 1](https://pmc.ncbi.nlm.nih.gov/articles/PMC7104008/) and the [authors’ data and code](https://osf.io/6c4xd/). We checked the authors’ [R analysis](https://osf.io/download/n4vg2/) against our implementation. The source analysis script has SHA-256 dbfbee84d29d7401053fff0448b1638744dade5cd031c61c4c4a77f284191e08. The code checks both CSVs against the SHA-256 digests provided by OSF. The files are fetched into memory. The archive includes only derived values and our code.

Run from the project root with the study dependencies installed.

```sh
python research/neuro/analyze.py
python research/behavior.py
```

An optional first argument to analyze.py is a local folder containing the two original CSVs, named as on OSF. The public aggregate table has 32 distinct videos. This is the analysis unit, regardless of the number of participants or online views. The authors sampled for variation in thumbnail ratings and duration (supplement §1). No more videos were added or excluded. The unfamiliar-viewer file reuses the same videos.

## Reproduction

Both outcomes use ordinary least squares with an intercept. View duration is the mean fraction viewed on YouTube (AggViewPerc). Frequency is the natural logarithm of views divided by age in days, log(AggViewFreq). The behavioral predictor is VidViewPerc for duration and saidYesLin for frequency. Other models use positive and negative arousal ratings, four onset fMRI signals (nucleus accumbens, anterior insula, medial prefrontal cortex, posterior cingulate cortex), or the union of all seven variables. We use the authors’ region choices. The original task measured behavior after an initial enforced viewing period of 4–8 seconds. It differs from free scrolling.

Fit is 1 − residual mean square / sample variance, on the full panel. For prediction, withhold one complete video, scale predictors using the remaining 31, fit and predict the omitted outcome, repeating 32 times. RMSE is the square root of the mean squared error. MAE is the mean absolute error. Predictions are not clipped. We verified the eight adjusted R² values and eight cross-validated RMSE values against the authors’ table at its published precision.

## Additional diagnostics

We added a training-mean comparator, mean absolute error, the number of held-out predictions closer than the training mean, and a deletion analysis. For that analysis, first remove one video, then re-run the entire leave-one-video-out procedure on the 31 remaining rows. Repeat for every deletion. The panels share observations, so wins across panels are descriptive sensitivity checks. They supply neither independent trials nor a p-value. The apparent duration improvement of combining ratings and brain signals with viewing behavior was tiny on the full panel and persisted in 9 of 32 reduced panels. The brain-only model beat the mean on log view frequency in every reduced panel. See summary.json for both outcomes.

No region, response or coefficient is inferred from a customer video. The lab information required to apply these regressions is unavailable for a new upload. The practical decision is to collect direct behavior and keep attention, distribution, and sharing as separate outcomes. The study did not randomize the opening edit, validate a three-second threshold or evaluate Virality Labs.

## Regional sensitivity analysis

Run `python research/neuro/regions.py` after analyze.py and before behavior.py. The optional first argument selects the same local CSV directory. The script compares every subset of the four group-mean onset fMRI signals, from intercept only through all four predictors. Each leave-one-video-out residual is checked against a direct fit without that video. The model uses raw inputs because affine standardization does not change ordinary least-squares predictions with an intercept.

For the fixed four-region model we permute outcome labels across 32 videos 9,999 times with seed 713. The one-sided probability counts errors as small as the observed error with a plus-one correction. Bonferroni-adjusted across the two outcomes, the exploratory p values are 0.3218 for watch fraction and 0.0426 for log daily views. Interpretation assumes exchangeability across this selected video panel. These are comparisons to a shuffled-label null. They do not test the difference from the behavioral model or demonstrate an editing effect. No inferential claims are made for selected subsets.

The cortical geometry is a modified FreeSurfer fsaverage5 surface from the Nilearn 0.14.1 wheel. See [attribution and terms](../../web/public/cortex-license.txt) and [conversion script](surface.py). It depicts anatomy only. The four input switches change the predictions, without painting unobserved activity onto the mesh.
