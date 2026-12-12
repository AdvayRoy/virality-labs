# Oriane evidence

## Verified on 12 December 2026

Both the [Oriane REST API](https://connect.oriane.xyz/rest/docs) and [MCP service](https://www.oriane.xyz/mcp) accepted the account credentials. MCP discovery returned 14 tools. The [official product](https://www.oriane.xyz/) describes multimodal search. The implementation uses the REST schema, validated responses and the live wallet rather than assuming that every field is available for every video. The schema inventory has 66 content filters and 67 full result fields. The documentation hash matched our [capability record](../research/capabilities.json) on recheck.

| Collection | Scope and purpose |
|---|---|
| [Current saved API search](../data/oriane_rich.json) | 39 public TikToks from 34 handles at 09:51 UTC. Retains the actual acquisition timestamp, query terms, per-search provenance, bounded excerpts and missingness. The sample can switch to these results for a new comparison. |
| [Replayed comparison](../research/search-comparison.json) | Exact reference IDs, prior, inputs and paired trial metrics for the saved API search. Run `python research/check.py` to reproduce both comparisons. |
| [Earlier search](../data/oriane_live.json) | Historical integration check. Its abbreviated labels are not displayed as new post captions. |
| [Secondary study](../data/oriane_study_manifest.json) | 794 unique posts by 738 pseudonymous handles in separate earlier and later windows. No interactive search data is added to this holdout. |
| [Public reports](../research/manifest.json) | 137 selected reference examples. Thirteen published examples and a duration-band prior anchor the original SOL comparison in the film. |

## How the studio uses the API

1. Query recent public videos on the chosen platform, using language and region where provided. Query captions, transcripts and on-screen text. For the sample use the documented citrus soda terms and the more specific beverage caption phrases in the snapshot.
2. Query three cumulative view ranges. Retrieve up to eight posts each below 10,000 views, from 10,000 to 99,999 and at 100,000 or above. These searches relax locale filters. The deliberate sampling makes results unsuitable as an estimate of all posts on a platform.
3. If an account handle is supplied, query the exact profile and up to eight recent videos. Display this creator’s baseline separately. The history query does not add posts to the model.
4. Request full metadata on selected results. Seek coverage for transcript chunks, frame text and reach bands within budget. Some posts have no usable speech, OCR or polarity. The studio omits unavailable fields. Public excerpt lengths are bounded. Zero-confidence sentiment is suppressed. Raw comments, contacts, precise location, signed asset URLs and private media are excluded.
5. For SOL, query image similarity using the bundled 7.83-second product still plus topic terms. Ordinary uploads use a text description as a visual search asset. **Visual → Match frame** lets the user send one chosen JPEG after confirmation. Uploaded frames are gated by server configuration. Oriane may retain submitted assets.
6. Deduplicate content IDs and check platform and creator attribution. A conservative SOL filter checks for drink evidence and excludes clear lookalikes such as perfume, games, cleaning products or an account tag alone. This screen is specific to the bundled demonstration. Other topics use provider matching. Users can inspect all results, exclude mistakes and choose a new reference pool. Selection is a source of bias.
7. Compute raw views, interactions per view, shares per view, views per follower and duration medians on matching posts. The simulation separately requires at least 100 views and a usable rate per post, five qualifying posts and three creators. Its prior uses one median per creator, shrunk toward an assumption. The original and revised cuts share the same references. Additional frame-only results do not change the prior.
8. **Check published results** extracts two TikTok IDs from full HTTPS video links, queries the documented platform ID filter and verifies both returned creators and IDs. It sends no requests to arbitrary input links. Interactions here are likes, comments and shares divided by views. Organic distribution, audience and elapsed time may differ. These snapshots cannot prove which edit worked.

## Coverage and credits

The saved search includes all 39 publication dates, handles, original URLs, captions, view, like, comment, share and follower counts, thumbnails and durations. Of 39 records, 33 had hashtags, nine had mentions, eight had full metadata with audio titles and selected comment counts, seven had timed screen text and five had timed speech. The sample filter admitted 17 from 16 creators. Four were below 100 views. Thirteen from 12 creators informed the alternate trial. Thumbnail and post availability can change.

The live wallet reported 2, 24 and 48 credits per basic, default and full row, respectively. It listed 2 credits per asset creation. Charges were checked against the API response and the included allowance. Local ceilings are 500 per new topic search, 14 per selected frame and 4 per public pair. A search can return fewer records. The adapter also caps spending at 10% of the remaining included allowance and checks the local cumulative ceiling. It excludes purchased extra balance.

| Included credits | Recorded use |
|---|---:|
| Research collection, separate ledger | 1,600 |
| Initial integration | 106 |
| Rich search and creator iterations | 1,770 |
| Browser live refresh | 462 |
| Browser upload with creator history | 480 |
| Two exact public IDs | 4 |
| Visual asset, first request and narrowed query | 26 |
| **Total wallet decrease** | **4,448** |
| **Balance after verification** | **95,552** |

Two timed-out POST requests retained reservations of 10 and 12 credits. Wallet movement across the project matches the ledger total including those amounts. Attribution to individual ambiguous calls is provisional. Read-only requests can retry transient failures. Billable requests have no automatic retry. Rate limiting triggers a pause. A subsequent confirmed search can consume credits.

The prepared local installation has `ORIANE_CREDIT_BUDGET=4000` and 2,848 app credits used or reserved at verification. This leaves 1,152 under that ceiling. The example configuration uses 2,000. The code falls back to 200 if unset. Zero disables new app lookups. Keep one local installation and its private SQLite ledger. Copying a fresh project creates a fresh ledger. Do not commit or share the private file.

Use `ORIANE_API_KEY` only on the server. Platform, language, region, topic and a supplied creator can leave the machine. `ORIANE_ALLOW_TEXT_SEARCH=true` permits additional bounded speech and screen terms. `ORIANE_ALLOW_FRAME_UPLOAD=true` enables explicit individual JPEG confirmation for a user upload. Both are off by default. The generated sample can use its verified bundled frames. No source video goes to Oriane. Devin has its own separate consent step.

Ordinary repeated queries can reuse a 15-minute result cache. Explicit **Search live** bypasses completed query snapshots. Public pairs and selected-frame results use 15-minute cache buckets. A saved result carries its retrieval time. Failed refreshes preserve the existing experiment. When a new upload search is unavailable, the app labels the report fallback. A configured key alone is insufficient proof of provider availability.

### Selection and limitations

The MCP initialization message described coverage limits of 5,000 followers for profiles, 5,000 views for transcripts, and 20,000 views for visual matching with about 90 days of visual history. It also described up to a week's indexing lag. These supplier statements need separate validation. Sparse low-reach results and missing transcripts are plausible consequences. Cross-platform reach bands are sampling choices, never performance guarantees.

## Public data and reproduction

The [dataset manifest](../research/manifest.json) records URLs, retrieval times, source hashes, missingness, report windows, duplicate exclusions and panel hashes. Reports cover [energy drinks](https://www.oriane.xyz/reports/energy-drink-video-intelligence), [beauty](https://www.oriane.xyz/reports/beauty-in-movement), [tech recruitment](https://www.oriane.xyz/reports/tech-hiring-signals), [Dubai](https://www.oriane.xyz/reports/whats-being-said-about-dubai) and [fragrance](https://www.oriane.xyz/reports/the-world-is-talking-about-carolina-herrera). Across 151 published entries there were 139 distinct video IDs. Two IDs had incompatible view counts and were excluded, leaving 137 posts and 104 case-folded handles. Different handles can belong to the same person. Report selections strongly favor high reach or unusually high engagement. Most content has no publication timestamp. Some counts are rounded. No assumptions about missing likes, shares or durations were used to fill the table.

The `caption` field in the public panel is a reference label. The application adds brief summaries where available. Text features count words, hashtag symbols and question marks in published excerpts. The NLP signals compare normalized terms with a small category dictionary and selected content keywords. A topic match can reflect a broader category than the uploaded video. Creator matches and topic, local OCR, speech, region and language hints affect ordering. Platform is required. Up to 16 examples are returned. Platform-only examples remain visible for inspection and stay out of the model prior.

For 33 public thumbnails from the beverage and Dubai reports, [the appearance file](../data/oriane_appearance.json) preserves only checksums and coarse statistics. Access to one recruitment thumbnail returned HTTP 403. The remaining 21 thumbnails in that report were skipped. RGB and luma each contribute eight normalized histogram bins at 64 × 64 resolution. The mean histogram intersection across these four planes selects the closest uploaded frame. This match serves as a tiebreaker within the topic. It measures palette similarity and cannot establish semantic similarity, identify subjects or verify the video opening. The reported timestamp belongs to the uploaded clip. Changes in simulated outcomes use the same original evidence pool throughout the pair.

A separate [duration table](../data/oriane_duration.json) contains the engagement rates for two energy drink brands published across four length bands. The bands are assigned using duration less than 30, from 30 to under 60, from 60 through 90, and over 90 seconds. Unknown stratum sizes preclude a pooled estimate. The larger report's 9,347 videos cover three brand and category searches. They do not constitute 9,347 training examples in this product.

## Secondary study provenance

The secondary script constructs independent TikTok caption queries for six beverage phrases and five skincare phrases. It sorts by descending publication time within August and October 2026 and reads the first two pages per query. These were HTTP 206 partial result sets with all 100 rows on each requested page. The sampling windows concentrate on August 30–31 and October 30–31. They are not a uniform sample of either month. The cumulative views span 5 to 42 million, including 254 posts below 1,000. Every retained row has all four engagement counts and the reported interaction total agrees with the sum of likes, shares and comments. There is no individual viewer history.

The [secondary manifest](../data/oriane_study_manifest.json) records phrases, windows, offsets, query totals, counts and the panel digest. Only bounded statistical features and pseudonymous identifiers are persisted by this study. Hashes are deterministic and should still be treated as potentially linkable. Existing observations are frozen in [the secondary panel](../data/oriane_study.json). No paid API call is needed to rerun the supplied evaluation.

**Optional reacquisition costs up to 1,600 additional credits on a new ledger.** The script is independent of the application's cumulative limit. Only run it with separate authorization to spend those credits. It uses a private study ledger under `.runtime` and reuses completed pages in that ledger. This command writes to a separate directory.

```sh
python data/oriane_study.py --allow-credits 1600 --out .runtime/secondary-replay
```

### Verification and replay

Run from the application root with the configured Python environment.

```sh
python -m pytest -q tests/test_oriane.py
python data/oriane_reports.py --out .runtime/report-replay
python data/oriane_appearance.py --out .runtime/report-replay/data/oriane_appearance.json
```

The tests use the frozen local panel and mock transports for credentialed paths. The report script retrieves the five published documents and parses displayed examples without executing their scripts. The appearance script uses the distributed panel's explicit thumbnail links. Both replay commands require network access. Online content may change. Compare checksums against the manifest before combining any new outputs. The fixed experiment inputs are already present and require neither account access nor another download.
