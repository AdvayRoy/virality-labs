"""Compute nonidentifying visual descriptors from explicit thumbnail links.

Input is limited to Oriane's own published report illustrations. Keep only
coarse statistics and checksums. No thumbnails, frames or crops are saved.
"""
import argparse
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np
from PIL import Image

SOURCE = Path(__file__).with_name("oriane.json")
ALLOWED = re.compile(
    r"https://oriane-contents\.s3\.us-east-1\.amazonaws\.com/(?:instagram|tiktok)/"
    r"[A-Za-z0-9_-]+/(?:thumbnail\.webp|thumbnail\.jpg|cover\.jpg)"
)


def signature(raw: bytes):
    with Image.open(io.BytesIO(raw), formats=["JPEG", "WEBP"]) as im:
        if im.width * im.height > 12_000_000:
            raise ValueError("Image too large")
        rgb = np.asarray(im.convert("RGB").resize((64, 64), Image.Resampling.BOX), dtype=np.float32) / 255
    luma = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    chroma = np.max(rgb, axis=2) - np.min(rgb, axis=2)
    # Three RGB marginals and a luminance histogram. Each group has unit mass.
    hist = [np.histogram(plane, bins=8, range=(0, 1))[0] / plane.size
            for plane in [rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2], luma.clip(0, 1)]]
    return dict(brightness=round(float(luma.mean()), 5), contrast=round(float(luma.std()), 5),
                chroma=round(float(chroma.mean()), 5), histogram=np.concatenate(hist).round(6).tolist())


def closest(raw_frames, descriptors):
    """Nearest time within the upload by mean histogram intersection."""
    frames = [(time_s, np.asarray(signature(raw)["histogram"])) for time_s, raw in raw_frames]
    if not frames:
        return {}
    result = {}
    for key, descriptor in descriptors.items():
        score, when = max((float(np.minimum(hist, descriptor["histogram"]).sum()) / 4, t)
                          for t, hist in frames)
        result[key] = {"time": when, "intersection": round(min(1.0, score), 4)}
    return result


def pull(client, url):
    with client.stream("GET", url) as response:
        response.raise_for_status()
        if response.headers.get("content-type", "").split(";")[0] not in {"image/jpeg", "image/webp"}:
            raise ValueError("Unexpected image format")
        data = bytearray()
        for chunk in response.iter_bytes():
            if len(data) + len(chunk) > 4_000_000:
                raise ValueError("File too large")
            data.extend(chunk)
    return bytes(data)


def extract(dest, resume=None):
    records, skipped = {}, {}
    source_hash = hashlib.sha256(SOURCE.read_bytes()).hexdigest()
    rows = json.loads(SOURCE.read_text())
    if resume:
        previous = json.loads(resume.read_text())
        if previous['panel_sha256'] != source_hash:
            raise ValueError("Source panel changed")
        records = previous["records"]
        skipped = previous["skipped"]
    blocked = {r["source"] for r in rows if skipped.get(r["id"]) in {401, 403}}
    with httpx.Client(timeout=8, follow_redirects=False) as client:
        for row in rows:
            url = row["thumbnail"]
            if not url or not ALLOWED.fullmatch(url) or row["source"] in blocked:
                continue
            ident = row["id"]
            if ident in records or ident in skipped:
                continue
            try:
                raw = pull(client, url)
                records[ident] = {**signature(raw), "sha256": hashlib.sha256(raw).hexdigest()}
            except httpx.HTTPStatusError as exc:
                skipped[ident] = exc.response.status_code
                if exc.response.status_code in {401, 403}:
                    blocked.add(row["source"])
                if exc.response.status_code == 429:
                    break
            except (ValueError, httpx.HTTPError, OSError) as exc:
                skipped[ident] = type(exc).__name__
                if len(skipped) >= 5:
                    break
            time.sleep(0.25)
    result = {
        "source": "Public thumbnail links in data/oriane.json",
        "panel_sha256": source_hash,
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
        "method": "64x64 box sample, RGB and Rec.709 luma marginal histograms, eight bins each",
        "records": records, "skipped": skipped, "blocked_reports": sorted(blocked),
        "linked_candidates": sum(bool(r["thumbnail"]) for r in rows),
        "unrequested": sum(bool(r["thumbnail"]) and r["id"] not in records and r["id"] not in skipped
                           for r in rows),
    }
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(result, indent=2) + "\n")
    print(len(records), "usable thumbnails", skipped)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resume", type=Path, help="Retain previous work and skip unavailable sources")
    args = parser.parse_args()
    extract(args.out, args.resume)
