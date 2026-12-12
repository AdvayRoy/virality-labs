"""Verify the offline capture manifest, simulation arithmetic and finished media."""
from argparse import ArgumentParser
from hashlib import sha256
import json
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def load(name):
    return json.loads((HERE / "capture" / (name + ".json")).read_text())


def captures():
    shots = load("shots")
    names = {"home", "reference", "timeline", "model", "library", "study", "results",
             "skip-detail", "skip-map", "share-detail", "share-map", "brief-source",
             "brief", "chart", "chart-views"}
    names.update(f"hero-{i:02d}" for i in range(48))
    names.update(f"tick-{i:02d}" for i in range(1, 25))
    require(not names.difference(shots), "Missing required captures")
    for name, meta in shots.items():
        path = HERE/"capture"/(name+".jpg")
        require(sha256(path.read_bytes()).hexdigest() == meta["sha256"], f"Changed capture {name}")
    lib, run = load("library"), load("trial")
    require(lib["points"] == sum(lib["fields"].values()), "Inconsistent field count")
    require(lib["posts"] == lib["fields"]["views"], "Expected one view count per post")
    require(run["seed"] == 42 and run["population"] == 10000, "Unexpected trial")
    require(run["record"]["creator"] == "geenahunt", "Unexpected example")
    require(run["result"]["ticks"] == len(run["steps"]) == 24, "Missing steps")
    prev = {}
    for step in run["steps"]:
        require(step["reached"] <= min(run["population"], step["exposures"]), "Invalid reach")
        require(step["skips"] + step["watches"] == step["exposures"], "Inconsistent actions")
        require(all(step[key] >= prev.get(key, 0) for key in step), "Non-cumulative totals")
        prev = step
    require(all(v == prev[k] for k, v in run["result"].items() if k in prev), "Final totals")
    require(run["skip"]["attention_draw"] >= run["skip"]["p_watch"], "Skip probability")
    require(run["share"]["attention_draw"] < run["share"]["p_watch"], "Share prerequisite")
    print(f'Checked {len(shots)} captures, {lib["points"]} populated fields and 24 steps.')


def check_movie(path, width, height, duration):
    raw = subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)])
    tracks = {row["codec_type"]: row for row in json.loads(raw)["streams"]}
    v = tracks["video"]
    require((v["width"], v["height"]) == (width, height), str(path))
    if duration:
        a = tracks["audio"]
        require((v["codec_name"], v["pix_fmt"], v["r_frame_rate"]) == ("h264", "yuv420p", "30/1"), str(path))
        require((a["codec_name"], a["channels"], int(a["sample_rate"])) == ("aac", 2, 48000), str(path))
        require(int(v["nb_frames"]) == duration * 30, "Frame count")
        require(all(abs(float(track["duration"]) - duration) < .035 for track in (v, a)), "Duration")
        require(v["color_space"] == "bt709", "Color space")
    subprocess.run(["ffmpeg", "-xerror", "-v", "error", "-filter_threads", "1", "-threads", "1",
                    "-i", str(path), "-f", "null", "-"], check=True)
    print(f'{path.name} {width} × {height} {duration or "poster"} decoded.')


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="Directory containing both MP4s and Poster.jpg")
    args = parser.parse_args()
    captures()
    if args.out:
        check_movie(args.out/"Poster.jpg", 1920, 1080, 0)
        check_movie(args.out/"Virality-Labs.mp4", 1920, 1080, 44)
        check_movie(args.out/"Virality-Labs-Vertical.mp4", 1080, 1920, 14)
