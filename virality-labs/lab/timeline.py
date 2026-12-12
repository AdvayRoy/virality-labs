"""Local single-source timeline. All intervals refer to the normalized original."""
from __future__ import annotations

import hashlib
import math
import os
from pathlib import Path
import tempfile

from . import media

MAX_SEGMENTS = 32
SPEEDS = (0.5, 1, 1.25, 1.5, 2)
FPS = 30
SAMPLE_RATE = 48000
MIN_CLIP = 0.1


def _number(value):
    return type(value) in (int, float) and 0 <= value <= 120.05 and math.isfinite(value)


def _duration(asset):
    if asset.get("reference_only"):
        raise ValueError("Upload a source file to use the timeline.")
    seconds = asset["features"]["duration"]
    if not _number(seconds) or seconds < 1:
        raise ValueError("Use a normalized video between 1 and 120 seconds.")
    return min(120., float(seconds))


def _clip(start, end, speed=1):
    return dict(start=float(start), end=float(end), speed=float(speed))


def validate(asset: dict, segments: list[dict]) -> dict:
    """Validate without sorting, merging or silently changing source intervals."""
    seconds = _duration(asset)
    if not isinstance(segments, list) or not 1 <= len(segments) <= MAX_SEGMENTS:
        raise ValueError("Use 1 to 32 clips.")
    clips = []
    for i, segment in enumerate(segments, 1):
        if not isinstance(segment, dict) or set(segment) != {"start", "end", "speed"}:
            raise ValueError(f"Clip {i} requires start, end and speed.")
        a, b, rate = segment["start"], segment["end"], segment["speed"]
        if not (_number(a) and _number(b) and a < b <= seconds and b - a >= MIN_CLIP - 1e-9):
            raise ValueError(f"Clip {i} must be at least 0.10s long and within the source.")
        if not _number(rate) or rate not in SPEEDS:
            raise ValueError(f"Clip {i} needs 0.5×, 1×, 1.25×, 1.5× or 2× speed.")
        clips.append(_clip(a, b, rate))
    duration = math.fsum((c["end"]-c["start"])/c["speed"] for c in clips)
    if not 1 - 1e-9 <= duration <= 120 + 1e-9:
        raise ValueError("Set the edited duration between 1 and 120 seconds.")
    changes = [f'{i}. {c["start"]:.3f}–{c["end"]:.3f}s at {c["speed"]:g}×'
               for i, c in enumerate(clips, 1)]
    n = len(clips)
    summary = f'Timeline with {n} clip{"s" if n != 1 else ""}. {seconds:.2f}s source to {duration:.2f}s cut.'
    return dict(version=1, summary=summary, changes=changes, segments=clips,
                source_duration=seconds, duration=round(duration, 6))


def propose(asset: dict, mode: str) -> dict:
    """Suggest one reversible edit on the original, using measured activity only."""
    if mode not in ("tighten", "fast", "highlight"):
        raise ValueError("Choose tighten, fast or highlight.")
    seconds = _duration(asset)
    features = asset["features"]
    # Frame zero has no predecessor and cannot measure motion.
    samples = [(r["time"], r["motion"]) for r in features.get("timeline", [])
               if 0 < r["time"] < seconds and 0 <= r["motion"] <= 1]
    if not samples:
        raise ValueError("Measure the source video before suggesting a cut.")
    scenes = {t for t in features.get("scenes", []) if 0 < t < seconds}

    def mean(a, b):
        values = [m for t, m in samples if a <= t < b]
        return sum(values) / len(values) if values else None

    clips = [_clip(0, seconds)]
    overall = mean(0, seconds)
    reason = f"Kept the full cut. Mean motion is {overall:.3f} and no suitable interval was found."
    if mode == "tighten":
        # Prefer a measured scene change over a cut inside a continuous shot.
        options = []
        for t in sorted(scenes | {t for t, _ in samples}):
            if not .3 <= t <= min(5., seconds / 3, seconds - 1):
                continue
            before, after = mean(0, t), mean(t, t+1)
            if before is not None and after is not None and after > before + .015:
                options.append((t in scenes, after-before, -t, before, after))
        if options:
            scene, _, neg, before, after = max(options)
            start = -neg
            clips = [_clip(start, seconds)]
            cue = "a detected cut" if scene else "a motion increase"
            reason = (f"Start at {start:.3f}s on {cue}. Motion averages {before:.3f} in the "
                      f"trimmed lead-in and {after:.3f} in the next second.")
    else:
        # Use whole scenes when available. Fixed windows also work on a single take.
        length = round(min(6., max(1., seconds / 4)), 3)
        bounds = [0., *sorted(scenes), seconds]
        windows = [(a,b) for a,b in zip(bounds, bounds[1:]) if 1 <= b-a <= min(8, seconds*.6)]
        if not windows:
            starts = {0., round(seconds-length,3)}
            starts.update(t for t,_ in samples if t+length <= seconds)
            windows = [(t, round(t+length,3)) for t in sorted(starts)]
        scored = [(m, a, b) for a, b in windows
                  if (a == 0 or a >= MIN_CLIP) and (b == seconds or seconds-b >= MIN_CLIP)
                  and (m := mean(a, b)) is not None]
        if mode == "fast":
            options = [(m, a, b) for m, a, b in scored if seconds-(b-a)*.2 >= 1]
            if options:
                m, a, b = min(options)
                clips = ([_clip(0,a)] if a else []) + [_clip(a,b,1.25)]
                if b < seconds:
                    clips.append(_clip(b,seconds))
                reason = (f"Play {a:.3f}–{b:.3f}s at 1.25×. This interval has the lowest mean "
                          f"motion among {len(options)} candidates ({m:.3f} vs {overall:.3f} overall).")
        elif scored:
            m, a, b = min(scored, key=lambda item: (-item[0],item[1]))
            if a:
                clips = [_clip(a,b), _clip(0,a)]
                if b < seconds:
                    clips.append(_clip(b,seconds))
                action = "Lead with"
            else:
                clips = [_clip(a,b)]
                action = "Isolate"
            reason = (f"{action} {a:.3f}–{b:.3f}s. Its mean motion is {m:.3f}, highest among "
                      f"{len(scored)} candidate intervals ({overall:.3f} overall).")
    if features.get("has_audio"):
        reason += " Check speech and music at the joins."
    return dict(**validate(asset, clips), mode=mode, rationale=reason)


def _digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _part(source: Path, dest: Path, clip: dict, frames: int, audio: bool):
    """Render one bounded clip. Independent seeks keep reverse-order edits memory bounded."""
    a, b, rate = clip["start"], clip["end"], clip["speed"]
    seek = max(0., a-1.)
    left, right = a-seek, b-seek
    # Sample-hold low-fps inputs across a fractional cut. Each clip gets the exact
    # number of frames implied by its cumulative output boundary.
    video = (f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop_duration=1,"
             f"trim=start={left:.9f}:end={right:.9f},settb=AVTB,setpts=(PTS-STARTPTS)/{rate},"
             f"fps={FPS}:start_time=0,tpad=stop_mode=clone:stop=3,trim=end_frame={frames},"
             f"setpts=N/({FPS}*TB)")
    cmd = ["ffmpeg","-nostdin","-v","error","-xerror","-threads","2","-filter_threads","2",
           "-ss",f"{seek:.9f}","-t",f"{right+.15:.9f}",*media.SAFE,"-i",str(source),
           "-map","0:v:0","-vf",video,"-c:v","libx264","-threads","2","-preset","veryfast",
           "-crf","19","-maxrate","5300k","-bufsize","3500k","-bf","0","-pix_fmt","yuv420p"]
    if audio:
        limit = frames * (SAMPLE_RATE // FPS)
        sound = (f"aresample={SAMPLE_RATE}:async=1:first_pts=0,apad=whole_len={math.ceil(right*SAMPLE_RATE)},"
                 f"atrim=start={left:.9f}:end={right:.9f},asetpts=PTS-STARTPTS,atempo={rate},"
                 f"apad=whole_len={limit},atrim=end_sample={limit},asetpts=N/SR/TB")
        cmd += ["-map","0:a:0","-af",sound,"-c:a","pcm_s16le","-ac","2"]
    media.execute([*cmd,"-map_metadata","-1","-map_chapters","-1","-n",str(dest)], 180)


def render(source: Path, target: Path, spec: dict) -> dict:
    """Produce a checked MP4 in a new job directory. Never modify the source."""
    source, target = Path(source), Path(target)
    if (source.suffix.lower() != ".mp4" or target.suffix.lower() != ".mp4"
            or target.exists() or target.is_symlink() or not target.parent.is_dir()):
        raise ValueError("Choose a source MP4 and a fresh MP4 destination.")
    features = media.probe(source)
    if features["codec"] != "h264":
        raise ValueError("Use the normalized H.264 original.")
    manifest = validate({"features":features}, spec["segments"])
    source_sha = _digest(source)
    audio = features["has_audio"]
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        folder = Path(temp)
        parts = []
        elapsed, frames = 0., 0
        for i, clip in enumerate(manifest["segments"]):
            elapsed += (clip["end"]-clip["start"])/clip["speed"]
            boundary = math.floor(elapsed * FPS + .5 + 1e-9)
            path = folder/f"clip{i}.mov"
            _part(source, path, clip, boundary-frames, audio)
            parts.append(f"file '{path.name}'\n")
            frames = boundary
        # Source paths cannot enter the concat list. Lossless PCM is encoded to
        # AAC once so codec priming cannot accumulate at every cut.
        listing, output = folder/"parts.txt", folder/"result.mp4"
        listing.write_text("".join(parts), encoding="ascii")
        cmd = ["ffmpeg","-nostdin","-v","error","-xerror","-protocol_whitelist","file","-f","concat",
               "-safe","1","-i",str(listing),"-map","0:v:0","-c:v","copy"]
        if audio:
            cmd += ["-map","0:a:0","-c:a","aac","-b:a","160k"]
        media.execute([*cmd,"-map_metadata","-1","-movflags","+faststart","-n",str(output)], 90)
        checked = media.validate_render(output)
        if (checked["has_audio"] != audio or abs(checked["duration"] - frames/FPS) > .005
                or _digest(source) != source_sha):
            raise media.MediaError("The rendered tracks or source failed verification.")
        manifest.update(source_sha256=source_sha, output_sha256=_digest(output),
                        rendered_duration=checked["duration"], has_audio=audio, fps=checked["fps"])
        os.replace(output,target)
    return manifest
