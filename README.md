# Virality Labs

[Open the interactive demo](https://virality-labs.advayroys.chatgpt.site) · [Watch the launch film](https://raw.githubusercontent.com/AdvayRoy/virality-labs/main/Virality-Labs-Launch.mp4) · [Explore the science](https://virality-labs.advayroys.chatgpt.site/science.html#regions)

Which opening should an editor test first? Virality Labs finds comparable posts through Oriane, simulates audience decisions, and gives Devin an approved edit plan. It measures the returned MP4 and tests both versions with the same simulated viewers. An agency can then send its client a blind review and collect timecoded feedback.

[![Watch the 58-second product film](Launch-Poster.jpg)](https://raw.githubusercontent.com/AdvayRoy/virality-labs/main/Virality-Labs-Launch.mp4)

[Small 720p download](https://raw.githubusercontent.com/AdvayRoy/virality-labs/main/Virality-Labs-Share.mp4) · [Film source and rendering instructions](launch/) · [Earlier showcase](Showcase.mp4)

## Try it

The public site replays completed simulations for real posts. Choose a post, change peer delivery, and play the two cuts. In the full studio you can also upload footage, change the timeline, run new trials, request a cloud edit or render locally.

~~~sh
git clone https://github.com/AdvayRoy/virality-labs.git
cd virality-labs/virality-labs
bash run.sh
~~~

Open [the local studio](http://127.0.0.1:8766/). Use Python 3.12+, FFmpeg with libx264 and AAC, ffprobe and curl. The frontend is bundled. The first launch downloads Python dependencies. Saved examples work without keys. Live searches and new cloud renders use your own provider credits. See the [setup guide](virality-labs/README.md) for configuration and privacy details.

## What the evidence shows

- The library contains 5,860 populated metrics from 1,069 distinct Oriane posts. Only eligible matches enter each prior.
- Devin moved a two-second segment to the front of a 14-second film. On 25 additional seeds, simulated watch rate for fast scrollers rose by 0.43 percentage points. Reversing the opening preference changed that to −0.33. [Inspect the paired trials](site/research/launch-edit.json).
- The model is a hypothesis about behaviour. It has no demonstrated advantage over a topic median on the reported TikTok holdout. The separate [32-video neuroscience analysis](virality-labs/research/neuro/README.md) uses published group measurements. We do not infer neural activity from uploads.

## Repository map

| Location | Contents |
|---|---|
| [Studio](virality-labs/) | React and TypeScript editor, FastAPI service, FFmpeg, NumPy simulation, tests and reference snapshots |
| [Public demo](site/) | Static demo, recorded trials, interactive cortical model and both cuts. Serve with `python3 -m http.server 8780 --directory site` |
| [Engineering checks](virality-labs/docs/verification.md) | Provider receipts, model evaluation and limitations |
| [Film production](virality-labs/film/) | Product captures, original score, rendering and verification |
| [Walkthrough](Submission.md) | Demo sequence and pitch |

[Original launch film](Virality-Labs.mp4) · [Vertical cut](Virality-Labs-Vertical.mp4) · [Devin render](Virality-Labs-Edit.mp4) · [Offline review](Creative-review.html) · [Showcase sources](extras/)

The original films document an earlier interface. Third-party assets and research retain their own terms. See [software notices](virality-labs/web/public/third-party-notices.txt), [surface attribution](site/cortex-license.txt) and [simulation implementation](virality-labs/docs/simulation.md).
