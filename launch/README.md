# Virality Labs · Test your opening

The final master runs for 58 seconds at 1920 × 1080, 30 fps. It uses an original stereo score. The product footage comes from the black, lime and lilac studio. The two vertical movies retain the previous graphics because they are the actual input and output of the Devin test.

## Render

From the repository root, use Python 3.12 or later, Chrome, FFmpeg with libx264 and AAC, and ffprobe. Rendering works without the studio, network credentials, remote jobs or social media playback. The two MP4 inputs in the adjacent site folder must stay in place.

~~~sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r launch/requirements.txt
python launch/make.py --out render
python launch/check.py render/Virality-Labs-Launch.mp4
~~~

Use `--proof` for 24 representative frames and the poster. Use `--workers 1` on a memory-constrained computer. The composition uses the actual cortical mesh and shader in WebGL, a timestamp-driven canvas, and the original score in score.py. The renderer samples both cuts from the same start time. Chrome rendering and encoder versions may affect file hashes.

## What is on screen

| Seconds | Source |
| --- | --- |
| 0–8 | Studio filmstrip, opening titles, [anatomical surface](cortex-license.txt) and actual homepage. The cortex is an anatomical reference without an activity overlay. |
| 8–14 | The library includes 5,860 populated fields from 1,069 posts. The @geenahunt post is a [public reference](https://www.tiktok.com/@geenahunt/video/7717859603509169422). The metadata trial uses 28 earlier matches and withholds the source metrics. |
| 14–24.5 | All 24 recorded simulation steps with the cumulative counts. The two selected simulated viewer traces compare a uniform random draw with the probability of watching. [Trial summary](capture/trial.json) contains the per-step counts and decision probabilities. |
| 24.5–32.5 | 32 positions on the editor timeline and the audience approval screen for our own 14-second source. This is a different project from the public reference. |
| 32.5–36.5 | Paired playback from [source](../site/studio.mp4) and [Devin edit](../site/Virality-Labs-Edit.mp4), using web encodes. The moving timeline shows the 0.833–2.833 s edit from the returned manifest. The source never changes. No new cloud job is created. |
| 36.5–40.5 | Bars represent [paired simulated watch-rate differences](capture/edit.json) for fast scrollers, seeds 47–71. Both charts use a common scale. Reversing the opening preference reverses the sign of the result. |
| 40.5–45.5 | [Tong et al., PNAS (2020)](https://doi.org/10.1073/pnas.1905178117) found that brain activity at video onset helped predict viewing duration on YouTube. |
| 45.5–51.5 | [Held-out prediction errors](capture/study.json) from our [secondary analysis](../virality-labs/research/neuro/README.md) of aggregate data from 32 videos. These fMRI results concern a separate research panel and cannot establish real-world campaign lift. |
| 51.5–58 | The closing QR code points to the [public demo](https://virality-labs.advayroys.chatgpt.site/). The matrix in capture/qr.json contains a four-module quiet zone. |

The original captures are bundled. The optional capture.py and editor.py scripts require the prepared local studio with the retained comparison. The trial sequence was captured with `python virality-labs/film/capture.py --part trial --out launch/capture`. Keep the bundled snapshots to reproduce this release.
