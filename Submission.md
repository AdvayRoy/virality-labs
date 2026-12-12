# Virality Labs

**Public demo** — https://virality-labs.advayroys.chatgpt.site

**Pitch** — Give an agency two playable edits and evidence for which one to test, before it spends on distribution. Oriane provides the reference posts. NEURASCOPE simulates viewer decisions. Devin renders an approved cut. The client can then review both versions blind.

## Show it in 45 seconds

1. Open the [public demo](https://virality-labs.advayroys.chatgpt.site/#feed). Pick a real indexed post, toggle peer delivery and scrub through 24 simulated steps. The hosted site replays recorded results.
2. [Play both cuts](https://virality-labs.advayroys.chatgpt.site/#devin). Devin moved seconds 0.83–2.83 to the front. For fast scrollers, simulated watch rate improved 0.43 percentage points across 25 held-out seeds. Reverse the opening preference and the difference becomes −0.33. That is why we test with people.
3. [Remove a brain region](https://virality-labs.advayroys.chatgpt.site/science.html#regions). Our reanalysis of public data on 32 videos found that lab viewing behaviour predicted watch fraction better than onset fMRI. The behavioural simulator uses assumptions about attention and memory. It does not measure neural activity.

## Full studio

Run `bash virality-labs/run.sh` from the workspace. Open [the editor](http://127.0.0.1:8766/#film) and test an opening before approving a cloud job. [Completed comparison](http://127.0.0.1:8766/#devin) · [Cloud session](https://app.devin.ai/sessions/ec26c54517b844f3bda8f69575637cb6).

[Engineering evidence](virality-labs/docs/verification.md) · [Mobbin decisions](virality-labs/docs/design.md) · [Simulation architecture](virality-labs/docs/simulation.md) · [Oriane](virality-labs/docs/oriane.md) · [Science](virality-labs/research/behavior.pdf) · [Launch film](Virality-Labs-Launch.mp4) · [Vertical](Virality-Labs-Vertical.mp4) · [Devin MP4](Virality-Labs-Edit.mp4) · [Client review](Creative-review.html)

The new 50-second launch film shows the current studio. The vertical input and Devin edit preserve the earlier interface. The public demo includes web encodes, three Oriane examples, paired feed simulations and the study. New uploads, FFmpeg, live provider requests and client projects run locally. The private studio is a single-machine prototype. Never share its .env or .runtime directories.
