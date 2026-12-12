# Do popularity signals attract more attention or redistribute it?

**MusicLab participants concentrated their downloads on fewer songs when they saw previous choices. The amount of listening moved in opposite directions across the two experiments.** A more concentrated market can coexist with less activity per person.

This is a secondary analysis of published aggregate results. It provides a check on the intuition behind social feedback. It supplies no simulator coefficients or validation scores.

## What people did

[Salganik, Dodds and Watts (2006)](https://www.princeton.edu/~mjs3/salganik_dodds_watts06_full.pdf) randomly assigned 14,341 volunteers across two experiments to choose among the same 48 unfamiliar songs. Each experiment had one independent group and eight parallel social groups, called worlds. Participants in a social world saw only that world's prior download counts.

In experiment 1 everyone saw a randomly ordered grid. Only the social groups saw counts. In experiment 2 everyone saw a single column. The independent group saw a random list and the social groups saw counts plus a list sorted by popularity. The second experiment therefore mixes two changes. Comparing the experiments cannot isolate ranking or eliminate differences between their samples.

| Display in social groups | Participants | Download Gini, independent → social | Listens per person, independent → social | Relative change in listens |
| --- | ---: | ---: | ---: | ---: |
| Counts on a random grid | 7,149 | 0.25 → 0.35 | 3.74 → 3.85 | +2.8% |
| Counts and popularity ranking | 7,192 | 0.20 → 0.51 | 3.90 → 3.52 | −9.8% |

Gini measures how unevenly the songs divide the downloads. Zero means equal shares. The two Gini comparisons use the observed SDW column in [Krumme et al. (2012), Table 1](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0033785#pone-0033785-t001). The original experiment's methods describe repeated splits of the larger independent group to compare groups of similar size.

We divided each arm's total listens by its participants using [the original Table S2](https://www.princeton.edu/~mjs3/salganik_dodds_watts06_som.pdf#page=6). For the grid these fractions were 5,394/1,441 and 21,971/5,708. For the list they were 5,643/1,446 and 20,217/5,746. The relative change is 100 × (social mean / independent mean − 1), computed before rounding. These arm means weight participants equally. Each social world has equal weight in the Gini summary.

Both experiments had a median of one listen per person in each arm. The aggregates do not reveal the distribution of individual responses. The first experiment's reported download counts by arm sum to one more than its published total. We did not use that total or infer a conversion rate.

## Could one market explain the result?

We independently digitized the **observed blue SDW traces** in [Krumme et al., Figure S4](https://doi.org/10.1371/journal.pone.0033785.s004) near the right edge, approximately 2,500 listens per market. The red curves are simulations and were excluded. The 16 panels are arranged in reading order. The first eight belong to experiment 1.

| Display | Approximate Gini range | Approximate mean | Markets above independent reference | Mean after dropping each market in turn |
| --- | ---: | ---: | ---: | ---: |
| Counts on a grid | 0.28–0.43 | 0.35 | 8 of 8 | 0.33–0.36 |
| Counts and ranking | 0.45–0.58 | 0.50 | 8 of 8 | 0.49–0.51 |

Even after omitting the market with the largest reading, the means exceeded their independent references by about 0.08 and 0.29 Gini units. All 16 still exceeded those references when we shifted every reading down by two pixels, about 0.02 Gini units. These are sensitivity checks for influential worlds and chart resolution. They provide no confidence intervals. The worlds within an experiment share one independent benchmark, and the same songs recur across experiments.

The extractor finds the gray frame and blue curve in each plot. It takes the median blue height per column and the median of the last three visible columns within five pixels of the right edge. Gini equals (bottom − curve height) / (bottom − top) in image coordinates. [readings.json](readings.json) stores these aggregate pixel measurements. An image reading near the end of a plotted window can differ from the paper's summary. We retain the published 0.51 and the independently read 0.50 separately.

## What this means for the simulator

[Audience.respond](../../lab/model.py) gives an exposure from a peer a positive watch and action adjustment. The [simulator](../../lab/simulation.py) sets the social flag on delivery of a share. We exercised that flag on one synthetic state using [probe.py](probe.py). With centered affinity and memory, zero watch logit, no history, unit multipliers and the 0.06 base rate, the implementation returned these probabilities.

| Synthetic exposure | Watch | Any action given a watch |
| --- | ---: | ---: |
| Feed only | 50.00% | 7.08% |
| Peer share | 63.41% | 9.56% |

The base rate scales action weights. The four weights sum to 1.18 in this example. A fixed watch bonus is an assumption worth varying separately from reach through sharing. MusicLab participants saw anonymous counts, chose among many alternatives and could listen repeatedly. They were online volunteers recruited through a youth-oriented site. Neither the intervention nor the audience measures what a friend's share does to a video's watch probability. Individual outcomes, modern feed behavior and forecast accuracy remain unknown.

## Reproduce

Run from the project root. The first command uses Python's standard library offline. The second uses the project's NumPy environment and reads no study data.

```sh
python -B research/human/musiclab.py --check
python -B -m research.human.probe
```

Omit `--check` to print the complete [summary.json](summary.json) calculation. To re-extract the figure and verify the published Gini values against PLOS XML, use the project's Pillow dependency and a temporary directory.

```sh
scratch=$(mktemp -d)
curl --fail --location --silent --show-error 'https://journals.plos.org/plosone/article/file?type=supplementary&id=10.1371/journal.pone.0033785.s004' --output "$scratch/figure.tif"
curl --fail --location --silent --show-error 'https://journals.plos.org/plosone/article/file?type=manuscript&id=10.1371/journal.pone.0033785' --output "$scratch/article.xml"
python -B research/human/musiclab.py --check --figure "$scratch/figure.tif" --article "$scratch/article.xml"
```

[Krumme et al.](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0033785) publish their work under CC0. The script checks the article license and original figure SHA-256 during source verification. The few group counts transcribed from the 2006 supplement can be checked against Table S2 above. No open license for that separate source is assumed. Only aggregate numbers and our measurements are bundled. No individual files, participant identifiers, songs or source images are distributed. No new participants were recruited.
