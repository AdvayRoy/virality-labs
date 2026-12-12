"""Bounded local analysis of short, untrusted MOV-family uploads."""
import json
import math
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / ".runtime"
LIMIT = 100 * 1024**2
RATE = 6
SHAPE = (180, 180)
SAFE = ["-protocol_whitelist", "file", "-format_whitelist", "mov", "-f", "mov"]


class MediaError(ValueError):
    pass


def execute(args, timeout=50):
    try:
        return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=timeout, check=True).stdout
    except subprocess.TimeoutExpired:
        raise MediaError("Video processing timed out. Try a shorter clip.") from None
    except (subprocess.CalledProcessError, OSError):
        raise MediaError("Could not decode this video. Use a playable MP4 or MOV.") from None


def probe(path):
    if not path.is_file() or path.is_symlink() or not 0 < path.stat().st_size <= LIMIT:
        raise MediaError("Choose a video up to 100 MB.")
    raw = execute(["ffprobe", "-v", "error", *SAFE, "-show_entries",
                   "stream=width,height,codec_type,codec_name,avg_frame_rate,duration:format=duration",
                   "-of", "json", str(path)], 40)
    try:
        meta = json.loads(raw)
        streams = meta["streams"]
        video = next(s for s in streams if s["codec_type"] == "video")
        duration = float(video.get("duration") or meta["format"]["duration"])
        width, height = int(video["width"]), int(video["height"])
        n, d = map(float, video["avg_frame_rate"].split("/"))
        fps = round(n / d, 3)
        audio = any(s["codec_type"] == "audio" for s in streams)
    except (KeyError, StopIteration, ZeroDivisionError, TypeError, ValueError, OverflowError):
        raise MediaError("A readable video track is required.") from None
    if not 1 <= duration <= 120.05 or not 1 <= float(meta["format"]["duration"]) <= 121:
        raise MediaError("Choose a clip between 1 and 120 seconds.")
    if min(width,height) < 32 or max(width,height)>4096 or not 0 < fps <= 121 or len(streams)>16:
        raise MediaError("Use a video up to 4K and 120 fps.")
    return dict(duration=round(duration,3), width=width, height=height, fps=fps,
                has_audio=audio, codec=video["codec_name"])


def decode(path):
    return ["ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "3",
            *SAFE, "-i", str(path), "-t", "120"]


def normalize(source, target):
    probe(source)
    # Never overwrite or publicly serve the private source byte stream.
    execute([*decode(source), "-map", "0:v:0", "-map", "0:a:0?", "-map_metadata", "-1",
             "-vf", "scale=w='min(1920,iw)':h='min(1920,ih)':force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
             "-fpsmax", "30", "-c:v", "libx264", "-preset", "veryfast", "-threads", "4",
             "-crf", "19", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ac", "2", "-b:a",
             "160k", "-movflags", "+faststart", "-n", str(target)], 150)
    return probe(target)


def validate_render(path):
    meta = probe(path)
    if meta["codec"] != "h264":
        raise MediaError("The returned edit must be H.264.")
    execute([*decode(path), "-f", "null", "-"], 90)
    return meta


def descriptors(path, meta):
    raw = execute([*decode(path), "-an", "-vf", f"fps={RATE},scale=180:180:flags=area",
                   "-pix_fmt", "rgb24", "-f", "rawvideo", "-"])
    rgb = np.frombuffer(raw, np.uint8).reshape(-1, *SHAPE, 3)
    if len(rgb) < RATE-1 or abs(len(rgb)/RATE-meta['duration']) > 0.8:
        raise MediaError("Incomplete video stream.")
    gray = (rgb @ np.array([.2126,.7152,.0722],np.float32)) / 255
    luma = gray.mean(axis=(1,2))
    contrast = gray.std(axis=(1,2))
    diff = np.abs(np.diff(gray,axis=0)).mean(axis=(1,2))
    motion = np.clip(np.r_[0,diff] * 3.8,0,1)
    pcm = np.empty(0,dtype=np.float32)
    if meta["has_audio"]:
        pcm = np.frombuffer(execute([*decode(path),"-vn","-ac","1","-ar","16000","-f","s16le","-"]),
                            dtype="<i2").astype(np.float32) / 32768
    power = np.zeros(len(rgb))
    for i in range(len(rgb)):
        chunk = pcm[i*16000//RATE:(i+1)*16000//RATE]
        if len(chunk):
            power[i] = np.clip(np.sqrt(np.mean(chunk**2))*5,0,1)
    # Abrupt change candidates. Suppress adjacent detections within half a second.
    cuts = [0]
    threshold = max(.14, float(np.median(diff)+4*np.median(np.abs(diff-np.median(diff)))))
    for idx in np.flatnonzero(diff > threshold)+1:
        if idx-cuts[-1] >= 3:
            cuts.append(int(idx))
    # Blend temporal coverage with cuts, favoring the first well-exposed frame near a boundary.
    count = min(9,max(4,math.ceil(meta["duration"]/3)))
    choices = set(np.linspace(0,len(rgb)-1,count,dtype=int).tolist())
    for i in sorted(cuts[1:], key=lambda i: -motion[i])[:5]:
        if min(abs(i-j) for j in choices) >= 3:
            choices.add(i)
    return rgb, luma, contrast, motion, power, cuts, sorted(choices), pcm


def analyze(path, asset_id, lang="en"):
    meta = probe(path)
    rgb, luma, contrast, motion, power, cuts, choices, pcm = descriptors(path, meta)
    def point(i):
        return dict(time=round(i/RATE,3),brightness=round(float(luma[i]),4),
                    audio=round(float(power[i]),4), motion=round(float(motion[i]),4))
    frames, paths = [], []
    select = "+".join(f"eq(n\\,{i})" for i in choices)
    execute([*decode(path), "-an", "-vf",
             f"fps={RATE},select={select},scale=640:640:force_original_aspect_ratio=decrease",
             "-fps_mode","vfr","-q:v","3","-start_number","0","-y",str(path.parent/"frame-%d.jpg")])
    for number,i in enumerate(choices):
        dest = path.parent/f"frame-{number}.jpg"
        if not dest.exists():
            raise MediaError("Could not extract the selected frames.")
        paths.append(str(dest))
        frames.append({**point(i), "url":f"/api/assets/{asset_id}/{dest.name}"})
    ocr, transcript = "", ""
    statuses = {"ocr":"unavailable", "speech":"unavailable" if len(pcm) else "no audio"}
    if (STORE/"ocr").is_file():
        try:
            ocr = execute([str(STORE/"ocr"),*paths],70).decode().strip()[:900]
            statuses["ocr"]="Apple Vision"
        except MediaError:
            statuses["ocr"]="failed"
    if len(pcm) and (STORE/"ggml-tiny.bin").is_file():
        try:
            # Keep native decoder failures outside the application process.
            p = subprocess.run([sys.executable, str(ROOT/"lab"/"speech.py"),lang],input=pcm.tobytes(),
                               capture_output=True, timeout=70,check=True)
            transcript = p.stdout.decode().strip()[:4000]
            statuses["speech"]="Whisper tiny"
        except (subprocess.SubprocessError, UnicodeError):
            statuses["speech"]="failed"
    # Opening sensory activity, an explicit heuristic, not a quality rating.
    a = slice(0, RATE*2)
    hook = .55*motion[a].mean()+.25*min(1,3.5*contrast[a].mean())+.20*power[a].mean()
    # 4x4 spatial colour signature, for comparing cuts locally.
    embedding = rgb.reshape(len(rgb),4,45,4,45,3).mean(axis=(0,2,4)).flatten()/255
    return {**meta,"transcript":transcript,"ocr":ocr,"extractors":statuses,
            "hook":round(float(hook),4),"motion":round(float(motion.mean()),4),
            "brightness":round(float(luma.mean()),4),"audio_energy":round(float(power.mean()),4),
            "cut_rate":round((len(cuts)-1)/meta["duration"],4),"scenes":[round(i/RATE,3) for i in cuts],
            "keyframes":frames,"timeline":[point(i) for i in range(len(rgb))],
            "color_signature":embedding.round(4).tolist()}
