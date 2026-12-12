# Virality Labs · Release verification

**12 December 2026 · Local Open Track build**

## Current release · Audience editing

[Demo script](Pitch.md) · [Launch film edit and paired results](../research/launch-edit.json) · [Devin Cloud session](https://app.devin.ai/sessions/ec26c54517b844f3bda8f69575637cb6)

The black homepage opens real Oriane posts. The library now has 1,069 distinct posts and 5,860 populated view, like, comment, share, duration and date values. Four collections add 80 records. The last wallet reading was 94,960 of 100,000 included credits. Platform counters can advance ahead of the provider index.

The latest Cloud job used our own 14-second launch film and a two-ACU cap. The server decoded the returned MP4 and checked its cut manifest. Fast scrollers averaged 39.37% and 39.80% simulated watch rate on seeds 47–71, with selection on 42–46. Neutralizing the opening reduces the change to +0.04 percentage points. Reversal yields −0.33. The weights are hypotheses. No behavioral benefit to real viewers has been demonstrated.

215 Python tests passed, with one Starlette deprecation warning. TypeScript and the Vite build passed with a bundle size advisory. Chrome exercised goal and audience changes and three timeline clips. The research verifier and media verifier passed, including 92 captures, all 24 steps and full decoding of both films. The 44-second and 14-second masters reflect the earlier 989-post capture.

## Earlier engineering fixture and stress tests

The remaining entries preserve prior experiments, versions, timings and wallet readings for reproducibility. The synthetic test ad is separate from the current public trial and the launch-film comparison.

### Product and evidence

A draft enters a local React timeline. FastAPI normalizes a working copy, samples keyframes, measures motion, sound and light, and invokes optional OCR and transcription. Oriane supplies comparable posts. NEURASCOPE uses a robust statistical prior plus explicit behavioral rules to drive agents with persistent state. At each step two Apache-licensed OASIS recommendation functions influence exposure. MiroFish uses OASIS as underlying infrastructure. This project runs the two ranking functions within its own vectorized engine. It includes no MiroFish code, full OASIS environment, prior NEURASCOPE code or prior hackathon assets. See [implementation and attribution](simulation.md).

Mobbin research informed the playable upload preview, the editor and inspector arrangement, the time axis, network inspection and equal-size comparison. The [design record](design.md) names the Patreon, Figma, VEED, Tines and Air references and documents their influence. The product graphics, SOL sample and music were created for this build.

Oriane REST and MCP authentication both succeeded. MCP exposed 14 tools. The [integration notes](oriane.md) cover live verification, pricing, partial results, excluded fields and safeguards. The bundled sample uses a saved capture until a fresh search is confirmed. The [pricing page](Pilot.html) lists **Free** studio access and explains third-party quotas.

The wallet fell from 100,000 to 95,552 included credits by release verification. The 4,448-credit difference comprises 1,600 for research and 2,848 for studio requests and checks, including two unresolved local reservations. No services were purchased. The [capability registry](../research/capabilities.json) is the original discovery record and reflects the earlier wallet state.

## Tests and measured results

| Check | Evidence |
| --- | --- |
| Browser upload | In Chrome, rejected an unsupported file, uploaded the original SOL MP4 with a TikTok topic and market, decoded it, simulated 100,000 agents, rendered locally, played both cuts, re-simulated and exported. This path intentionally used frozen Oriane reports. |
| Live search | Chrome retrieved 39 unique public TikToks in 13.768 seconds for 462 credits. All had dates, handles, captions, views, likes, comments, shares, duration and follower counts. Eight full results yielded five timed transcripts, seven timed OCR records and eight audio titles. Seventeen passed the beverage screen. Four had fewer than 100 views. The model used 13 posts from 12 creators. |
| Fresh upload with Oriane | Uploaded the generated SOL MP4 through the form using “sparkling water” and an exact public account. Apple Vision and Whisper tiny both ran. Search took 14.85 seconds, used 480 credits and returned 30 posts plus eight creator-history posts with median views of 32,100. The model used 27 topic records. |
| Visual search | The first unrestricted visual query for the 4.50-second frame timed out. A topic-constrained search reused the stored asset and returned six posts. The entered visual queries use generated sample images. No private user frame was sent. |
| Public comparison | Two live TikTok IDs from @yourfoodfellow resolved to the requested posts, including 29,300 views with 42 shares and 34,900 with 30. A repeat through the studio used a cached response and charged zero credits. Both are third-party reference posts, unrelated to the SOL edit. |
| Alternative baseline | [Fresh reference replay](../research/search-comparison.json) reproduced the 30 paired trials against the saved API search. Mean simulated engagement per exposure was 3.45% for A and 3.79% for B, a +0.34 pp difference. This is sensitivity to the choice of posts. The original trial below remains fixed. |
| Feedback | Chrome played the cuts on a shared timeline and aligned them at 1.667 seconds. The offline HTML played both videos in turn, attached timed notes and downloaded a text decision without network requests. A corrupted checksum was rejected. Valid import reopened cut B at 2.26 seconds. |
| Simulation | At seed 42, 10,000 computational agents produced 9,584 exposures, 7,797 distinct viewers reached, 5,384 watches, 100 shares and 645 peer exposures. At 100,000 agents the engine recorded 95,823 exposures and 77,870 unique viewers. Separate first runs took 133 and 1,008 ms including trace hashing. These are single-machine timings. The UI intentionally meters playback over 24 ticks. |
| Repeatability | Two runs at each population produced identical trace hashes. The [compressed example](../research/trace.ndjson.gz) contains all 9,584 exposures. The browser capture checked every initial agent and 24 updates. Its matched revision shared the original population hash. |
| Devin engineering | Signed-in CLI session `rotated-nylon` implemented the editing module and tests. Codex orchestrated development, reviewed the implementation and integrated the product. CLI sessions `coal-clove` and `discovered-waxflower` produced genuine independent media. |
| Live API | The provided key worked through the documented [v1 organization-key path](https://docs.devin.ai/api-reference/authentication). The v3 probes returned HTTP 403. The first v1 creation attempt hit a quota denial. After quota was added, two sessions were requested with a two-ACU maximum each. Actual billed ACUs were unavailable from the returned metadata. |
| Attachment handling | The [first Cloud session](https://app.devin.ai/sessions/d86af02f535843268ac1f59898b9bff6) returned both files. An initial local media check failed. Retrieval from that same session and independent validation passed. Its final polled status was blocked with an explicit delivery message. |
| Full in-product Cloud test | A fresh click and consent in Chrome created [the demonstration session](https://app.devin.ai/sessions/0a9295daddd54fdb8027b4a98553d217). Both outputs were retrieved, the app completed processing and both text extractors ran. The 720×1280 H.264/AAC video has 248 frames and runs 10.333 seconds. The original runs 12 seconds. MP4 export matched the downloaded file. See the [receipt](../data/demo/cloud.json), [manifest](../data/demo/cloud-manifest.json) and [cut](../data/demo/cloud.mp4). Devin access may be needed to inspect sessions online. |
| Client review | The same 10,000-viewer population, seeds 42–71, graph, evidence and feed rules produced [30 paired estimates](../research/cloud-comparison.json). Simulated engagement per exposure moved from 6.08% to 6.66%, a 0.58 percentage point change. The middle 90% of seed differences was +0.43 to +0.76 points. B led in 30 pairs. Both embedded videos played locally. |
| Research | [Seven-page paper](../research/report.pdf), nine experiment entries, verified input hashes, two held-out evaluations, an independently recomputed cloud comparison and a prospective protocol. E09 is proposed. The PDF's trial uses the preserved CLI cut, which follows the same trim instruction but has different bytes. |
| Engineering | Production TypeScript and Vite build passed. 104 Python tests passed. One Starlette warning concerned future TestClient HTTP transport compatibility. Chrome walkthroughs covered desktop and 390-pixel layouts, replay, trace selection, download, state restoration and the research library. A clean extracted copy installed core dependencies and passed the replay walkthrough with both providers disabled. |
| Creative | Both masters decoded in FFmpeg and played and sought successfully in Chrome. Landscape is 1,920×1,080, 1,200 frames, 50 seconds. Vertical is 1,080×1,920, 360 frames, 15 seconds. Both are H.264/AAC at 24 fps. The poster and soundtrack are original. |

## Behavioral evidence and project workflow

The [new evidence brief](../research/behavior.pdf) sits beside the original technical paper. It is a targeted review, a secondary analysis and a reproducible model audit. No clinical study or new human-subject validation took place.

| Check | Result |
| --- | --- |
| Published neuroscience | Two SHA-256 verified, aggregate-only OSF tables, 32 distinct videos each. All 16 continuous fit and prediction values reproduced at the precision of Table 1 in [Tong et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC7104008/). We added a training-mean baseline and 32 deletion checks per outcome. |
| Behavioral psychology | Reconstructed the 16 observed curves from a public MusicLab figure. The observed aggregate listen rates rose in the grid experiment and fell in the ranking experiment. See [sources and calculations](../research/human/README.md). |
| Runtime sensitivity | The saved Devin Cloud edit moved from +0.58 simulated percentage points to +0.16 with no opening response, +0.56 with no peer delivery and −0.27 with the opening response reversed. The separate 17-condition stress study uses the CLI render. Different files account for the small differences between reports. |
| Individual paths | The 10,000-profile Cloud comparison at seed 42 had 9,372 unchanged profiles, 376 moving up, 68 moving down and 184 reached by just one version. Up and down require exposure to both. Changed categories use each agent’s strongest observed response. Segment filters and sampled histories open from the comparison. |
| Viewer pilot | Isolated automated checks covered declining, interruption, late skip, early skip, withdrawal, download and deletion. There was no recruitment or collection of real viewer outcomes. |
| External test plan | Calculations and Newcombe intervals checked independently with SciPy. With baseline 10% and a 2-point minimum, 3,841 per arm targets 80% power against zero. The hashed local plan is editable only by creating another plan in the UI. The hash cannot certify enrollment, timing or truthfulness. |
| Agency workflow | Real Chrome at 1440, 390 and 320 px covered the science controls, scenario reversal, flow chart, consent, plan export, workspace, board and RTF export. Browser navigation survived reload and a second manual edit project. A separate walkthrough checked the offline review, reveal timing, timecoded feedback and MP4 download. |
| Product changes | [Workspace](../web/src/Projects.tsx), [boards](../web/src/Boards.tsx), [paths](../web/src/Paths.tsx), [sensitivity](../lab/sensitivity.py), [manual revisions](../lab/alternative.py), [viewer pilot](../web/src/ViewerTest.tsx), [field tests](../web/src/PlanTest.tsx) and [server routes](../lab/server.py). |

## How to interpret the numbers

The research tests retrospective aggregate estimation. It does not test future virality. The public panel has 137 examples, 118 with rates. On the 18-post primary beverage holdout, the platform median won. The independent panel has 794 unique videos by 738 handles after repeated IDs were removed. Fit on 371 earlier posts and test on 394 later posts after excluding repeated text and training rows from overlapping handles. Error in percentage points was 3.24 for the topic median, 3.27 for the contextual prior and 3.33 for simulation. Simulation was worse than the prior by 0.069 points, with a paired 95% bootstrap interval from +0.038 to +0.099.

The retrospective test compares simulated likes, comments and shares per watch with the same observed interactions per view. The studio's engagement measure also includes saves and divides by all exposures. These two metrics answer different questions. Repeated seeds characterize model sensitivity. There is no prospective outcome, individual-level ground truth or evidence of a causal increase in performance. The decision rule and edit proposal both favor a more active opening.

## Competition and remaining limits

The [official listing](https://luma.com/8p0642a0) names Devin as builder and requires real Oriane content with creator attribution, platform, views and dates. It does not settle Codex co-use or prior code eligibility. Disclose the division of work. Formal eligibility remains unconfirmed. No submission, public deployment or outreach was performed.

The studio is a local prototype. OCR and transcription can fail or be slow on a cold machine. The initial CLI browser edit had an extraction warning. The final Cloud comparison used matching successful extractors. Some references lack dates, full footage, consistent outcome definitions or useful platform coverage. Semantic scene reasoning, validated personal behavior prediction, fixed-horizon creator-relative forecasts and causal lift are outside this release. The [model card](../research/model-card.md) and [prospective study design](../research/report.pdf) specify the next tests.
