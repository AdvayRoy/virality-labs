# Virality Labs product film

Two cuts follow the saved @geenahunt skincare post from Oriane. The 44-second landscape cut visits the actual studio, timed cues, data explorer, metadata trial, viewer audits, creative brief and research charts. The 14-second vertical cut uses a separate composition for phone screens.

## Render with the packaged captures

Run these commands from this folder. Install the Python packages only if the project’s developer environment is unavailable. The renderer needs Google Chrome and an FFmpeg build with libx264 and AAC encoding. Verification also uses ffprobe. The production environment used Python 3.14.7, Chrome 158 and FFmpeg 9.0.1 on macOS.

~~~sh
python -m pip install -r requirements.txt
python check.py
python make.py --out ../deliverables
python check.py --out ../deliverables
~~~

The render reads local assets through a temporary loopback server. It requires no API keys, running studio, external media, online searches or provider sessions. Chrome draws each frame at the requested timestamp. FFmpeg receives the frames through a pipe and uses two encoder threads. The score is synthesized locally by score.py using a fixed seed. It contains no social audio.

| Output | Format |
| --- | --- |
| Virality-Labs.mp4 | 1920 × 1080, 44 seconds, 1,320 frames |
| Virality-Labs-Vertical.mp4 | 1080 × 1920, 14 seconds, 420 frames |
| Poster.jpg | 1920 × 1080 |

Both films use H.264, 30 frames per second, BT.709 and stereo AAC at 48 kHz. To render one deliverable, pass **--only landscape**, **--only vertical** or **--only poster**. For a fast visual check, run **python make.py --only proof --out ../proof**. Frame timing and input data are fixed. Font rasterization and compression can vary by platform.

## What the viewer sees

- The post appears as the official Oriane cover inside actual browser screenshots. The source remains with [@geenahunt on TikTok](https://www.tiktok.com/@geenahunt/video/7717859603509169422). No playback recording, extracted video or endorsement is included.
- The captured library has 5,380 populated fields across 989 posts. These counts describe coverage. The model uses a narrower comparison group of 28 earlier skincare posts from 28 creators within three seconds of the example’s duration.
- Duration, text density and historical interactions per view inform this simulation. The target’s results are withheld. Opening, pace, brightness and audio stay neutral. This reference trial does not analyze the source footage.
- The trial uses 10,000 simulated viewers, seed 42 and 24 steps. The browser was scrubbed through every step of the completed run. At the final step, 7,068 simulated viewers had 8,336 exposures, 4,774 watches, 3,562 skips and 24 shares. Viewer 234 skipped at step 1. Viewer 4358 shared at step 20. The outcomes illustrate this model and do not forecast reach.
- The two research charts show a separate leave-one-video-out reanalysis of 32 YouTube videos. That study does not validate the simulated audience, the TikTok trial or the proposed creative brief. Test a revision with real viewers before making a campaign decision.

## Source and checks

**launch.html** contains both timelines, typography, the projected brand mark, camera moves and poster layout. **renderer.py** runs the composition in a temporary browser context. License files for the bundled fonts are in **fonts/**.

**capture/shots.json** records the local route and SHA-256 hash of each screenshot. **capture/trial.json** records the reference inputs, final totals, cumulative step counts, population hash and sampled audit values. **capture/library.json** holds the explorer field counts. **check.py** checks hashes, arithmetic and media structure, then fully decodes the requested outputs.

## Optional recapture

The supplied frames are sufficient for production. To capture a later local release, start the studio and use a separate directory so the original screenshots stay intact.

~~~sh
python capture.py --origin http://127.0.0.1:8766 --out ../fresh-captures
~~~

This creates one local reference trial. The capture script permits local reads, the saved reference action and the local simulation action. External browser requests are limited to Oriane thumbnail images. The script avoids the social player and refuses to record a visible video or iframe. Inspect the new screenshots and counts before substituting the directory in a copy of the project. The selected creator, metadata, research page and layout must agree with the film copy.
