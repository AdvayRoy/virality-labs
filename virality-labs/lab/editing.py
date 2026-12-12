"""Virality Labs core editing module.

Owns three things, per contract.md:

  recommend(features, context, evidence) -> list[dict]
      Actionable, timed, numerically supported observations about an asset.
      Recommendation dicts: {title, detail, time, evidence_ids}.

  plan(asset, result) -> dict
      Timestamped edit decision list: {summary, segments, duration, changes, ...}.
      segments: [{start, end, speed?}] in source seconds.

  render(source, target, spec) -> None
      Renders a plan dict with local ffmpeg/ffprobe only. H.264 + AAC,
      +faststart when audio is present, video-only for silent sources.

Standard library only. No shell=True, no network.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone
from statistics import median
from pathlib import Path

_OPENING_S = 3.0          # seconds treated as "the opening"
_MAX_TRIM_FRACTION = 0.25 # never cut more than this fraction of the source
_MAX_SPEEDUP = 1.15       # conservative pace compression ceiling
_MAX_SEGMENTS = 64
_FF_TIMEOUT = 30          # ffprobe
_RENDER_TIMEOUT = 600     # ffmpeg hard cap


def _f(x, default=None):
    """Coerce to a finite float or return default."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        return default
    return v if math.isfinite(v) else default


def _timeline(features):
    rows = features.get("timeline") or []
    return [r for r in rows
            if isinstance(r, dict) and _f(r.get("time")) is not None]


def _band_mean(timeline, key, t0, t1):
    vals = [_f(r.get(key)) for r in timeline if t0 <= _f(r["time"]) < t1]
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def _overall_mean(timeline, key):
    vals = [v for v in (_f(r.get(key)) for r in timeline) if v is not None]
    return sum(vals) / len(vals) if vals else None


def _scenes(features, duration):
    return sorted({s for s in
                   (_f(x) for x in (features.get("scenes") or []))
                   if s is not None and 0.05 < s < duration - 0.05})


def _records(evidence):
    """Genuine Oriane records only: dicts with a string id."""
    rows = (evidence or {}).get("records") or []
    return [r for r in rows if isinstance(r, dict) and r.get("matched_topic", True) and isinstance(r.get("id"), str)]


def _motion_profile(features):
    """(opening_motion, later_motion, opening_end) from measured data."""
    duration = _f(features.get("duration"), 0.0) or 0.0
    opening_end = min(_OPENING_S, duration * 0.2) if duration else _OPENING_S
    timeline = _timeline(features)
    open_m = _band_mean(timeline, "motion", 0.0, opening_end)
    later_m = _band_mean(timeline, "motion", opening_end, duration or 1e9)
    if open_m is None:  # fall back to keyframes
        kf = [k for k in (features.get("keyframes") or []) if isinstance(k, dict)]
        kv = [(t, m) for t, m in
              ((_f(k.get("time")), _f(k.get("motion"))) for k in kf)
              if t is not None and m is not None]
        o = [m for t, m in kv if t < opening_end]
        l = [m for t, m in kv if t >= opening_end]
        open_m = sum(o) / len(o) if o else None
        later_m = sum(l) / len(l) if l else None
    return open_m, later_m, opening_end


def _evidence_durations(records, platform=None):
    pool = [r for r in records if _f(r.get("duration"))]
    same = [r for r in pool if platform and r.get("platform") == platform]
    use = same or pool
    durs = sorted(_f(r["duration"]) for r in use)
    if not durs:
        return None, []
    return median(durs), [r["id"] for r in use]


# ---------------------------------------------------------------------------
# recommend
# ---------------------------------------------------------------------------

def recommend(features: dict, context: dict, evidence: dict) -> list[dict]:
    """Timed, numerically supported observations. No causal claims, no
    invented values, no transcript assumptions."""
    features = features or {}
    context = context or {}
    records = _records(evidence)
    recs: list[dict] = []

    duration = _f(features.get("duration"))
    has_audio = bool(features.get("has_audio"))
    hook = _f(features.get("hook"))
    motion = _f(features.get("motion"))
    cut_rate = _f(features.get("cut_rate"))
    brightness = _f(features.get("brightness"))
    platform = context.get("platform") or ""
    objective = context.get("objective") or ""

    open_m, later_m, opening_end = _motion_profile(features)
    timeline = _timeline(features)
    scenes = _scenes(features, duration or 0.0)

    def add(title, detail, time, ids=()):
        recs.append({
            "title": title,
            "detail": detail,
            "time": round(max(0.0, _f(time, 0.0) or 0.0), 3),
            "evidence_ids": list(ids),
        })

    # 1. Opening strength vs the rest of the video.
    if duration and open_m is not None and later_m is not None and later_m > 0:
        ratio = open_m / later_m
        cut_at = next((s for s in scenes if 0.3 <= s <= opening_end), None)
        if ratio < 0.7 or (hook is not None and hook < 0.4):
            if cut_at is None:
                cand = [r for r in timeline
                        if _f(r["time"]) <= opening_end
                        and (_f(r.get("motion")) or 0) >= later_m]
                cut_at = _f(cand[0]["time"]) if cand else opening_end
            # Link examples for inspection only. No peer opening was measured.
            pool=[r for r in records if r.get("platform")==platform and r.get("matched_topic")
                  and r.get("url") and r.get("creator")]
            def distance(row):
                d=_f(row.get("duration"))
                return abs(duration-d) if d else float('inf')
            context_ids=[r["id"] for r in sorted(pool,key=distance)[:2]]
            add("Tighten the opening",
                f"Motion averages {open_m:.2f} in the first {opening_end:.1f}s and "
                f"{later_m:.2f} later. Test starting at {cut_at:.2f}s. "
                "Check that the first line and subject still make sense.", cut_at, context_ids)

    # Context, never an assertion that a reference has a particular hook.
    matches = [r for r in records if r.get("matched_topic") and
               r.get("platform")==platform and _f(r.get("engagement_rate")) is not None]
    if len(matches)>=3:
        ranked = sorted(matches, key=lambda r:r["engagement_rate"])
        a,b = ranked[0], ranked[-1]
        add("Compare the first reveal",
            f"Reported engagement ranges from {a['engagement_rate']:.1%} to "
            f"{b['engagement_rate']:.1%} across {len(matches)} selected posts. "
            "Review how soon these two show the subject. The rates alone cannot explain the gap.",
            0.0, [a["id"], b["id"]])

    # 2. Duration vs observed Oriane references.
    if duration:
        med, ids = _evidence_durations(records, platform)
        if med and duration > med * 1.5:
            add("Consider a shorter cut",
                f"Duration {duration:.1f}s is {duration / med:.1f}x the median "
                f"{med:.0f}s of {len(ids)} observed {platform or 'reference'} "
                "records.", duration, ids)
        elif med and duration < med * 0.4:
            add("Duration well below references",
                f"Duration {duration:.1f}s vs median {med:.0f}s across "
                f"{len(ids)} observed records.", 0.0, ids)
        if platform in ("tiktok", "instagram") and duration > 60 \
                and objective != "retention":
            add("Long for platform",
                f"At {duration:.0f}s on {platform}, material past 60s "
                "can be evaluated for trimming.", 60.0, [])

    # 3. Pacing: measured cut rate and low-motion valleys.
    if duration and duration >= 12 and cut_rate is not None and cut_rate < 0.15:
        add("Slow measured pacing",
            f"Cut rate {cut_rate:.2f} cuts/s over {duration:.0f}s"
            + (f" across {len(scenes)} detected scene boundaries." if scenes
               else "."),
            scenes[0] if scenes else 0.0, [])
    if timeline and duration:
        mean_m = _overall_mean(timeline, "motion")
        if mean_m and mean_m > 0:
            thresh = mean_m * 0.35
            run_start, best = None, (0.0, 0.0)
            for r in sorted(timeline, key=lambda x: _f(x["time"])):
                t = _f(r["time"])
                if (_f(r.get("motion")) or 0) < thresh:
                    if run_start is None:
                        run_start = t
                    if t - run_start > best[1] - best[0]:
                        best = (run_start, t)
                else:
                    run_start = None
            if best[1] - best[0] >= max(4.0, duration * 0.2):
                add("Low-motion stretch",
                    f"{best[1] - best[0]:.1f}s stretch from {best[0]:.1f}s to "
                    f"{best[1]:.1f}s measured below {thresh:.2f} motion "
                    f"(video mean {mean_m:.2f}).", best[0], [])

    # 4. Brightness / audio observations.
    if brightness is not None and brightness < 0.35:
        add("Low measured brightness",
            f"Mean brightness of {brightness:.2f} on a 0–1 scale reads "
            "dark relative to the normalized range.", 0.0, [])
    if not has_audio:
        add("No audio track",
            "The uploaded file has no audio track and renders "
            "video-only.", 0.0, [])
    elif _f(features.get("audio_energy")) is not None and \
            features.get("audio_energy") < 0.15:
        add("Low measured audio energy",
            f"Audio energy {features['audio_energy']:.2f} (0-1 scale).",
            0.0, [])

    # 5. If everything looks strong, say so with the numbers.
    if not recs:
        bits = []
        if hook is not None:
            bits.append(f"hook {hook:.2f}")
        if motion is not None:
            bits.append(f"motion {motion:.2f}")
        if cut_rate is not None:
            bits.append(f"cut rate {cut_rate:.2f}/s")
        add("Review the first frame",
            "Check that the subject is legible on mute"
            + (": " + ", ".join(bits) + "." if bits else "."),
            0.0)

    return recs[:6]


# ---------------------------------------------------------------------------
# plan
# ---------------------------------------------------------------------------

def _rates(result):
    result = result or {}
    exposures = _f(result.get("exposures")) or _f(result.get("reached")) or 0.0
    skips = _f(result.get("skips")) or 0.0
    watches = _f(result.get("watches")) or 0.0
    return (skips / exposures if exposures > 0 else None,
            watches / exposures if exposures > 0 else None)


def plan(asset: dict, result: dict) -> dict:
    """Conservative edit decision list. Tighten weak openings, optionally
    compress pace; never speed up audio-bearing footage (speech safety)."""
    features = (asset or {}).get("features") or {}
    context = (asset or {}).get("context") or {}
    records = _records((asset or {}).get("evidence"))

    duration = _f(features.get("duration"))
    if not duration or duration <= 0:
        raise ValueError("asset.features.duration must be a positive number")

    has_audio = bool(features.get("has_audio"))
    objective = context.get("objective") or ""
    platform = context.get("platform") or ""
    scenes = _scenes(features, duration)
    timeline = _timeline(features)
    open_m, later_m, opening_end = _motion_profile(features)
    hook = _f(features.get("hook"))
    skip_rate, watch_rate = _rates(result)

    segments = [{"start": 0.0, "end": duration, "speed": 1.0}]
    changes: list[str] = []

    # --- opening trim -----------------------------------------------------
    weak_open = (open_m is not None and later_m is not None
                 and later_m > 0 and open_m < 0.7 * later_m)
    weak_hook = hook is not None and hook < 0.4
    high_skips = skip_rate is not None and skip_rate > 0.3
    if not features.get("transcript") and duration > opening_end + 1.0 and (
            (weak_open or weak_hook) and (high_skips or skip_rate is None)):
        cap = min(opening_end, duration * _MAX_TRIM_FRACTION)
        cut = next((s for s in scenes if 0.3 <= s <= cap), None)
        if cut is None and timeline:
            cand = [_f(r["time"]) for r in timeline
                    if 0.3 <= _f(r["time"]) <= cap
                    and (_f(r.get("motion")) or 0) >= (later_m or 1.0)]
            cut = cand[0] if cand else None
        if cut and cut < duration - 2.0:
            segments[0]["start"] = round(cut, 3)
            changes.append(
                f"Removed the first {cut:.2f}s (motion {open_m or 0:.2f} vs "
                f"{later_m or 0:.2f} later"
                + (f", skip rate {skip_rate:.0%}" if skip_rate is not None
                   else "") + ")")

    # --- pace compression -------------------------------------------------
    # Only on silent footage: time compression on audio risks disrupting
    # speech, so for audio assets we keep speed = 1 and rely on trims.
    med, med_ids = _evidence_durations(records, platform)
    long_for_refs = med is not None and duration > med * 1.3
    retention_push = objective == "retention" and duration > 30
    if not has_audio and duration > 20 and (retention_push or long_for_refs):
        start = segments[0]["start"]
        bounds = [start] + [s for s in scenes if start < s < duration] + \
                 [duration]
        mean_m = _overall_mean(timeline, "motion")
        scored = []
        for a, b in zip(bounds, bounds[1:]):
            if b - a < 4.0:
                continue
            m = _band_mean(timeline, "motion", a, b)
            scored.append((m if m is not None else mean_m or 0.5, a, b))
        scored.sort()
        budget = duration * 0.15  # keep total reduction conservative
        saved = 0.0
        speed_by_bound = {}
        for rank, (m, a, b) in enumerate(scored):
            if rank >= 2 or not mean_m or m >= mean_m * 0.7:
                break
            gain = (b - a) * (1 - 1 / _MAX_SPEEDUP)
            if saved + gain <= budget:
                speed_by_bound[(a, b)] = _MAX_SPEEDUP
                saved += gain
        if saved > 0 and len(bounds) <= _MAX_SEGMENTS + 1:
            segments = [{"start": round(a, 3), "end": round(b, 3),
                         "speed": speed_by_bound.get((a, b), 1.0)}
                        for a, b in zip(bounds, bounds[1:])]
            changes.append(
                f"time-compressed {saved:.1f}s of low-motion footage at "
                f"{_MAX_SPEEDUP:.2f}x (silent source)")

    # --- tail trim ---------------------------------------------------------
    last = segments[-1]
    tail_scenes = [s for s in scenes if s < last["end"] - 1.0]
    if not has_audio and len(segments)==1 and tail_scenes and timeline:
        tail_m = _band_mean(timeline, "motion", tail_scenes[-1], last["end"])
        mean_m = _overall_mean(timeline, "motion")
        if (tail_m is not None and mean_m and tail_m < mean_m * 0.4
                and last["end"] - tail_scenes[-1] <= duration * 0.15
                and tail_scenes[-1] > last["start"] + 1.0
                and last["speed"] == 1.0):
            last["end"] = round(tail_scenes[-1], 3)
            changes.append(
                f"trimmed low-motion tail from {tail_scenes[-1]:.2f}s "
                f"(motion {tail_m:.2f} vs mean {mean_m:.2f})")

    out_duration = sum((s["end"] - s["start"]) / s.get("speed", 1.0)
                       for s in segments)
    for s in segments:
        if s["speed"] == 1.0:
            del s["speed"]  # keep the EDL minimal per contract

    if not changes:
        summary = "Timing preserved. No trim met the thresholds."
    else:
        summary = f"Cut from {duration:.1f}s to {out_duration:.1f}s."
    return {
        "version": 1,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "summary": summary,
        "segments": segments,
        "duration": round(out_duration, 3),
        "source_duration": round(duration, 3),
        "changes": changes,
        "metrics": {
            "opening_motion": open_m,
            "later_motion": later_m,
            "hook": hook,
            "skip_rate": skip_rate,
            "watch_rate": watch_rate,
            "objective": objective or None,
            "platform": platform or None,
        },
        "evidence_ids": med_ids[:5],
    }


# ---------------------------------------------------------------------------
# render
# ---------------------------------------------------------------------------

def _ffmpeg() -> str:
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH")
    return exe


def _ffprobe() -> str:
    exe = shutil.which("ffprobe")
    if not exe:
        raise RuntimeError("ffprobe not found on PATH")
    return exe


def _run(cmd, timeout):
    return subprocess.run(cmd, capture_output=True, text=True,
                          timeout=timeout, shell=False)


def _probe(source: Path) -> dict:
    proc = _run([_ffprobe(), "-v", "error", "-print_format", "json",
                 "-show_format", "-show_streams", str(source)], _FF_TIMEOUT)
    if proc.returncode != 0:
        raise RuntimeError(f"ffprobe failed: {proc.stderr.strip()[:400]}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"ffprobe returned invalid JSON: {e}") from e


def _validate_source(source: Path) -> tuple[float, bool]:
    if not isinstance(source, Path):
        source = Path(source)
    if not source.is_file():
        raise ValueError(f"source does not exist: {source}")
    if source.suffix.lower() != ".mp4":
        raise ValueError(f"source must be an .mp4 file: {source.name}")
    info = _probe(source)
    streams = info.get("streams") or []
    vids = [s for s in streams if s.get("codec_type") == "video"]
    if not vids:
        raise ValueError("source has no video stream")
    v = vids[0]
    if v.get("codec_name") != "h264":
        raise ValueError(f"video codec must be h264, got {v.get('codec_name')}")
    w, h = v.get("width") or 0, v.get("height") or 0
    if w % 2 or h % 2 or w <= 0 or h <= 0:
        raise ValueError(f"dimensions must be positive and even, got {w}x{h}")
    sar = str(v.get("sample_aspect_ratio") or "1:1")
    if sar not in ("1:1", "0:1", "N/A"):
        raise ValueError(f"source must be square-pixel, got SAR {sar}")
    dur = _f((info.get("format") or {}).get("duration")) \
        or _f(v.get("duration"))
    if not dur or dur <= 0 or dur > 120.5:
        raise ValueError(f"duration must be in (0, 120]s, got {dur}")
    has_audio = any(s.get("codec_type") == "audio" for s in streams)
    return dur, has_audio


def _validate_segments(spec: dict, src_dur: float) -> list[dict]:
    if not isinstance(spec, dict):
        raise ValueError("spec must be a dict")
    segs = spec.get("segments")
    if not isinstance(segs, list) or not segs or len(segs) > _MAX_SEGMENTS:
        raise ValueError("spec.segments must be a non-empty list (<=64)")
    out = []
    for i, s in enumerate(segs):
        if not isinstance(s, dict):
            raise ValueError(f"segments[{i}] must be a dict")
        a, b = _f(s.get("start")), _f(s.get("end"))
        if a is None or b is None:
            raise ValueError(f"segments[{i}] start/end must be finite numbers")
        if not (0.0 <= a < b <= src_dur + 0.05):
            raise ValueError(
                f"segments[{i}] range {a}-{b} outside [0, {src_dur:.3f}]")
        spd = _f(s.get("speed"), 1.0)
        if spd is None or not (0.5 <= spd <= 2.0):
            raise ValueError(f"segments[{i}] speed must be in [0.5, 2.0]")
        out.append({"start": a, "end": min(b, src_dur), "speed": spd})
    out.sort(key=lambda s: s["start"])
    for prev, cur in zip(out, out[1:]):
        if cur["start"] < prev["end"] - 0.02:
            raise ValueError("segments must not overlap")
    return out


def render(source: Path, target: Path, spec: dict) -> None:
    """Render a plan/spec with local ffmpeg. Raises ValueError on invalid
    input, RuntimeError on tool failure. Never invokes a shell."""
    source, target = Path(source), Path(target)
    if source.resolve() == target.resolve():
        raise ValueError("Preserve the original.")
    src_dur, has_audio = _validate_source(source)
    segments = _validate_segments(spec, src_dur)
    if not target.parent.is_dir():
        raise ValueError(f"target directory missing: {target.parent}")
    if target.suffix.lower() != ".mp4":
        raise ValueError("target must be an .mp4 path")

    fd, tmp_name = tempfile.mkstemp(dir=target.parent, suffix=".mp4")
    os.close(fd)
    tmp = Path(tmp_name)
    try:
        identity = (len(segments) == 1
                    and segments[0]["start"] <= 0.05
                    and segments[0]["end"] >= src_dur - 0.05
                    and abs(segments[0]["speed"] - 1.0) < 0.01)
        if identity:
            cmd = [_ffmpeg(), "-hide_banner", "-nostdin", "-y",
                   "-i", str(source), "-c", "copy",
                   "-movflags", "+faststart", str(tmp)]
        else:
            vparts, aparts, labels = [], [], []
            for i, s in enumerate(segments):
                vparts.append(
                    f"[0:v]trim=start={s['start']:.3f}:end={s['end']:.3f},"
                    f"setpts=(PTS-STARTPTS)/{s['speed']:.5f}[v{i}]")
                labels.append(f"[v{i}]")
                if has_audio:
                    aparts.append(
                        f"[0:a]atrim=start={s['start']:.3f}:end={s['end']:.3f},"
                        f"asetpts=PTS-STARTPTS,atempo={s['speed']:.5f}[a{i}]")
                    labels.append(f"[a{i}]")
            cat = ("".join(labels)
                   + f"concat=n={len(segments)}:v=1:"
                     f"a={1 if has_audio else 0}[vout]"
                   + ("[aout]" if has_audio else ""))
            fc = ";".join(vparts + aparts + [cat])
            cmd = [_ffmpeg(), "-hide_banner", "-nostdin", "-y",
                   "-i", str(source), "-filter_complex", fc,
                   "-map", "[vout]"]
            if has_audio:
                cmd += ["-map", "[aout]"]
            cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                    "-pix_fmt", "yuv420p"]
            if has_audio:
                cmd += ["-c:a", "aac", "-b:a", "128k"]
            cmd += ["-movflags", "+faststart",
                    "-threads", "2", "-filter_threads", "2", str(tmp)]
        proc = _run(cmd, min(_RENDER_TIMEOUT, max(60.0, src_dur * 8)))
        if proc.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
            tail = (proc.stderr or "").strip()[-400:]
            raise RuntimeError(f"ffmpeg render failed (rc={proc.returncode}): "
                               f"{tail}")
        os.replace(tmp, target)
    finally:
        tmp.unlink(missing_ok=True)
