# Virality Labs

**Simulate before you publish.** Upload a short video, inspect comparable posts, run a synthetic audience, make a real edit and decide which cut to test. This is a local, single-user studio.

## Launch

On the prepared Mac, double-click **start.command** or run the following from this folder.

```sh
./run.sh
```

Open [the studio](http://127.0.0.1:8766/). Stop a terminal-launched server with Control-C. A second launch detects an existing studio. A fresh install needs Python 3.12+ (tested on 3.14.7), FFmpeg with libx264 and AAC, ffprobe, curl and internet for initial package installation. Extract the ZIP first, preferably to a fully local folder. The launcher creates a private virtual environment if none is active, checks pinned dependencies and serves the bundled frontend. If file permissions were lost, use `bash run.sh`. A different port is available with `PORT=8770 ./run.sh`.

The Mac launch used a local runtime copy to avoid cloud file hydration delays, with the project's private environment file. The source package has no environment file, provider keys, service logs, private uploads or local credit ledger. Use a single installation with live credentials to retain its cumulative Oriane limit.

## Attention model and editing controls

[Explore the fMRI analysis](http://127.0.0.1:8766/science#regions). Switch among 16 combinations of onset signals and two outcomes. The 3D anatomy is a modified FreeSurfer reference from Nilearn. See [terms and attribution](web/public/cortex-license.txt) and the [study methods](research/neuro/README.md). The editing model uses behavior and video features. It makes no inference about individual brain activity.

In Edit, use **Assistant** to try an opening, **Clip** to trim it, and **Model** for the measured features and assumptions. Drag the ruler to scrub or select the clock to enter seconds. Left and right step through the working file. I and O set clip boundaries, S splits, L loops and ? opens shortcuts.

## Choose a starting point

* [Public TikTok](http://127.0.0.1:8766/#trial) opens an Oriane reference. Playback uses the official TikTok embed. Its overlays and availability depend on TikTok. Timed speech and screen text come from the saved post. Public metadata cannot substitute for footage.
* [Edit our launch film](http://127.0.0.1:8766/#film) opens a 14-second owned source. In **Edit** choose **Optimise with Devin**. Pick a simulated viewing style and a metric. Compare the measured two-second windows and apply the plan locally or confirm a bounded Cloud render. The original remains intact.
* [Review the completed Devin Cloud edit](http://127.0.0.1:8766/#devin) opens the verified comparison on the prepared Mac. A fresh source-only installation opens the launch film editor. The standalone HTML review carries both playable versions without a server.
* **Compare → Challenge the result** recomputes the selected objective with the opening neutralized, peer delivery disabled or the response to opening activity reversed. The other rates and paired results are downloadable. Client exports use the default model and include the four-way comparison.
* **Trace simulated viewers** links the two event logs by agent ID after checking the graph, traits, settings and seed. The diagram shows only changed outcomes in one default trial. Filter by viewing style, select a band and inspect matched event histories. Affinity may change for a new creative.
* **Test with viewers** runs an opt-in adult pilot on this device. Each person gets one randomly chosen, unlabeled muted cut. It stores local aggregate outcomes by the two file hashes. **Plan A/B test** is a separate fixed-sample design for an external randomized experiment. The operator enters final counts. The studio never launches an ad or enrolls viewers.
* Save any eligible Oriane post to **Boards**, annotate a hook and download the editable RTF creative brief. The board retains the snapshot, links and notes in this browser. The medians only group comparable records.
* Use **Workspace** to name a project, assign a client and stage, save a test hypothesis, pin it, search, export a filtered CSV and reopen the local runs. **Upload cut B** accepts an agency’s own revision after simulation. A further cut creates a separate comparison against the same A.
* The **Client review** opens with the score concealed. The recipient can choose first and then reveal the model results. The decision records the timing of the reveal relative to the choice. It is not a randomized study. No message is sent.
* [Science](http://127.0.0.1:8766/science) includes the interactive reanalysis and evidence limits. [Pricing](http://127.0.0.1:8766/agency) is **Free**. The local studio has no subscription or export fees. Live Oriane searches and new Devin jobs are subject to third-party quotas and possible charges.

Browser storage is unencrypted and specific to a browser profile and origin. Use the same address each time. Clearing it loses local project indexes, board notes, pilot totals and test history. Export first. The video, session files and simulations reside separately in the studio runtime. A clean ZIP does not carry user data or imported feedback. Anyone with this profile or local filesystem access may see the work. This is a single-machine application.

## Demo in under two minutes

1. Select **Try a real video**. Inspect the source and its comparison group, then start a simulation and follow an individual exposure. For an indexed random selection choose **Random TikTok** and review the credit notice.
2. From home choose **See the cut Devin made** on the prepared Mac. Play A and B. In **Challenge the result**, switch to Neutral and Reverse. Check how the selected audience changes separately from overall engagement.
3. Choose **Test with viewers** for an opt-in, blinded pilot or export the offline client review. No real viewers were recruited for this release.

For a fresh search choose **Search live → Search now**. Search results come from Oriane’s index at retrieval time. A saved snapshot is labeled. **Choose posts** edits the set. Applying a new set starts a separate comparison and leaves prior trials unchanged. Selecting the saved API search costs zero credits. Its 13 usable records come from a different set of creators than the original demo. The resulting estimate is [reproducible](research/search-comparison.json).

**Return feedback.** Open the client review in a browser. Play either cut, add timecoded notes, choose a test decision and save the text file. The file stays local until someone manually transfers it. On the originating installation, start from the home page and choose **Import feedback**. Select a note to jump to the relevant cut and timestamp. The review ID and both SHA-256 values must match retained local records. Possession of a text file does not verify the reviewer’s identity. Retain the file to reopen feedback after a reload.

**Check published results.** After a TikTok comparison, choose **Check published results**. Paste two full TikTok video links or use the offered same-creator reference posts. Only the post IDs go to Oriane. The result is a public snapshot that can be downloaded separately. The app does not post either video or assume that the links identify the draft.

For a real upload choose your own footage or [our launch film](data/studio.mp4), TikTok, video editing software and English. Supply a public creator handle to inspect that creator’s recent baseline separately. New uploads can issue live queries and produce different references and results. MP4 and MOV are accepted up to 100 MiB, 120 seconds, 4,096 pixels on the longest side and approximately 120 fps. Browser support for the initial preview depends on the original codec. The server normalizes the working copy to H.264 with a maximum edge of 1,920 pixels and at most 30 fps. The source stays intact. On a cold machine, optional extraction may take a minute.

[Free studio pricing](docs/Pilot.html) · [Pitch and judge questions](docs/Pitch.md) · [Verification record](docs/verification.md) · [Research PDF](research/report.pdf) · [Model card](research/model-card.md)

## Configuration and data flow

The sample, saved search, simulations, Cloud replay, comparison and local exports work without credentials. External thumbnails, post links and the authenticated Devin session page require network access. With no keys, retrieval uses a frozen public report library. On a clean install only, copy `.env.example` to `.env` and give it mode 600. Keep existing values private. Restart after changes.

| Setting | Effect |
| --- | --- |
| ORIANE_API_KEY | Authorized server key for live REST retrieval. MCP was used for discovery and pricing. The studio needs no active chat session. |
| ORIANE_CREDIT_BUDGET | The prepared Mac is capped at 4,000 cumulative included app credits, with 2,848 charged or reserved at verification. The example file uses 2,000 and the unset fallback is 200. Zero disables new live queries. An upload or fresh search uses up to 500, a specific frame up to 14, and two public links up to 4. A separate, already completed research job used 1,600 credits. |
| ORIANE_ALLOW_FRAME_UPLOAD | False by default. True enables a user-confirmed single-frame search for uploads with existing search results. It sends one chosen JPEG and search terms. That asset can persist at Oriane. Only the generated SOL sample is exempt from this flag. No private footage was tested. |
| ORIANE_ALLOW_TEXT_SEARCH | False by default. True adds bounded words from speech and screen text to queries. Platform, topic, region, language and a supplied account can otherwise be sent. |
| DEVIN_API_KEY | The tested legacy organization key uses the v1 API. An organization-scoped v3 path is included for service credentials. |
| DEVIN_ORG_ID | Required with a v3 service key. Legacy organization keys use their associated organization. |
| DEVIN_MAX_ACU | Requested maximum per Cloud session. Default 2, clamped to 1–5. This does not meter the CLI. |
| DEVIN_TIMEOUT_SECONDS | Polling deadline after Cloud creation or local CLI process timeout. Default 300, clamped to 60–600. A local timeout does not cancel a Cloud job. Inspect the session before retrying. |
| DEVIN_CLI | True allows a signed-in Devin CLI when Cloud is unavailable at startup. Set false to disable this path. The CLI can use the signed-in plan. |
| VIRALITY_ENV_PATH | Optional path to a private environment file instead of the default project file. Exported environment values take precedence. |

The server binds to loopback. Keep it off public networks. A confirmed Cloud job sends the normalized working video and a structured brief with measurements, transcript, OCR, recommendations, aggregate behavior, references and edit plan. The remote service controls retention. The verified renders used studio-created videos. The app checks file types, output duration, segment bounds and a complete decode. Review the actual edit for brand and speech integrity before use. Never share the project folder wholesale. Local `.runtime` holds inputs, transcripts, generated videos, optional weights, traces, cache and a credit ledger. Client briefs contain both videos. These artifacts need private storage. There is no automatic purge, authentication system or production task queue.

## Optional local extraction

Apple Vision is compiled from [ocr.swift](lab/ocr.swift) on macOS when the Swift toolchain is available. [Whisper tiny](https://huggingface.co/ggerganov/whisper.cpp/blob/main/ggml-tiny.bin) is installed on the prepared Mac. The source ZIP excludes the weights. To enable it in a fresh installation, use the following from this folder before launching.

```sh
mkdir -p .runtime
curl -fL https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-tiny.bin -o .runtime/tiny.download
echo 'be07e048e1e599ad46341c8d2a135645097a538221678b7acdd1b1919c6e1b21  .runtime/tiny.download' | shasum -a 256 -c - && mv -n .runtime/tiny.download .runtime/ggml-tiny.bin
```

The launcher installs pywhispercpp when the weights are present. The analysis records actual extractor statuses and uses neutral missing channels where appropriate. Paired recommendations flag inconsistent extraction.

## Code and reproduction

| Location | Responsibility |
| --- | --- |
| [web/src](web/src) | React, TypeScript, Canvas network, video timeline, jobs and comparison. [Mobbin decisions](docs/design.md). |
| [lab/server.py](lab/server.py) | FastAPI, multipart uploads, streamed events, local artifacts, job state and opt-in editing. |
| [lab/media.py](lab/media.py), [lab/oriane.py](lab/oriane.py), [lab/live.py](lab/live.py), [lab/outcomes.py](lab/outcomes.py), [lab/benchmark.py](lab/benchmark.py) | Video descriptors, evidence retrieval and retrospective duration comparisons. [Oriane notes](docs/oriane.md). |
| [lab/model.py](lab/model.py), [lab/simulation.py](lab/simulation.py) | Contextual estimation, seeded agent rules and social propagation. [Model details and OASIS license](docs/simulation.md). |
| [lab/editing.py](lab/editing.py), [lab/devin.py](lab/devin.py), [lab/decision.py](lab/decision.py) | Recommendations, edit plans, Devin Cloud or CLI, explicit FFmpeg fallback, matched trials and private reviews. |
| [data/demo](data/demo), [research](research) | Verified media and metadata, two study panels, scripts, experiment records, paper and compressed trace. |
| [film](film) | Deterministic HTML and Canvas motion, a Three.js sample ad, real browser captures and original synthesized music. |

With the project environment active, install developer dependencies. Tests and film generation use Chrome. Rebuilding the frontend also uses Node and npm. The included build is ready for normal use.

```sh
source .venv/bin/activate
python -m pip install -r requirements-tools.txt
python -m pytest -q
python research/check.py
(cd web && npm ci && npm run build)
(cd web && node tests/studio.mjs)
```

The browser walkthrough expects the studio running. It applies the saved search, replays an existing edit, exports feedback offline and reopens the comparison. To test the 100,000-viewer upload path without paid search, start a separate local instance with `ORIANE_API_KEY='' DEVIN_API_KEY='' DEVIN_CLI=false PORT=8767 ./run.sh`. In a second terminal run `(cd web && STUDIO_URL=http://127.0.0.1:8767 POPULATION=100000 node tests/upload.mjs)`. These checks write local media and traces.

The research scripts read frozen local data and replace their generated outputs. These commands do not reacquire Oriane data. Run in a fresh copy to preserve the original timings.

```sh
python research/evaluate.py
python research/live_evaluate.py
python research/paired.py
python research/report.py
python research/check.py
```

[Primary protocol](research/evaluation-method.md) · [Later-post test](research/live-study.md) · [Study configuration](research/config.json) · [Capability registry](research/capabilities.json) · [Predictions](research/predictions.csv) · [Paired seeds](research/paired.csv)

### Reproduce the behavioral evidence

The [four-page report](research/behavior.pdf) and [derived JSON](research/behavior.json) are included. The [neuroscience study](research/neuro/README.md), [social influence study](research/human/README.md) and [model checks](research/stress/README.md) document the units, input digests and exclusions. The neuro command reads two public OSF tables, or accepts a local folder containing them. No provider keys are required. The other commands run from the bundled records.

```sh
python research/neuro/analyze.py
python research/human/musiclab.py
python research/stress/diagnostic.py
python research/behavior.py
cd web
node tests/platform.mjs
```

The last test uses Chrome against a running local server and a fresh browser profile. It includes a manual revision, the review workspace and a sample field plan. It makes no new paid requests. The separate studio.mjs test covers the simulation timeline, client review and note import.

### Rebuild the films

See the [render and capture guide](film/README.md). Both use 30 fps. The landscape film is 44 seconds and the vertical version is 14 seconds. Captures reflect the earlier 989-post library. The studio now includes four more collections and 1,069 posts.

~~~sh
cd film
python make.py --out ../../
python check.py --out ../../
~~~
