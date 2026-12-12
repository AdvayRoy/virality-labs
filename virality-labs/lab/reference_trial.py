"""Build a metadata-only NEURASCOPE asset from a server-owned Oriane post.

No network, media decoding or fitting to the target's observed performance.
Only approved display metadata and historical study observations enter the asset.
"""
from datetime import datetime, timezone
from hashlib import sha256
from math import isfinite
import re
from urllib.parse import quote, urlsplit

from . import benchmark, model


def _timestamp(value):
    if not isinstance(value, str):
        raise ValueError("A publication date is required for an earlier comparison.")
    stamp = datetime.fromisoformat(value)
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp.astimezone(timezone.utc)


def _thumbnail(value):
    if isinstance(value, str):
        url = urlsplit(value)
        if (url.scheme == "https" and url.netloc in {
                "social-catalog-static.oriane.xyz", "oriane-contents.s3.us-east-1.amazonaws.com"
        } and url.path and not url.query and not url.fragment):
            return [dict(time=0, url=value)]
    return []


def _cohort(topic, duration, published, handle, clip):
    # Match data/oriane_study.py's digest convention internally. Provider handles
    # may include a leading @, while the public reference strips that prefix.
    video_id = sha256(("video/" + clip).encode()).hexdigest()
    excluded = {sha256(("account/" + prefix + handle.casefold()).encode()).hexdigest()
                for prefix in ("", "@")}
    eligible = []
    for row in benchmark.rows():
        if (row["platform"] != "tiktok" or row["topic"] != topic or row["views"] < 100
                or row["window"] not in {"2026-08", "2026-10"} or row["id"] == video_id
                or row["creator"] in excluded or _timestamp(row["published_at"]) >= published):
            continue
        rate = row["engagement_rate"]
        if rate is not None and 0 <= rate <= 1 and row["engagement_basis"] == "interactions_per_view":
            eligible.append(row)

    seconds = round(duration)
    band = [p for p in eligible if abs(p["duration"] - seconds) <= 3]
    # Same minimum as the studio's descriptive comparison, plus the model's
    # distinct-creator requirement. Widen only duration if the band is sparse.
    use_band = len(band) >= 10 and len({r["creator"] for r in band}) >= 3
    chosen = band if use_band else eligible
    if len(chosen) < 10 or len({r["creator"] for r in chosen}) < 3:
        raise ValueError("Too few earlier posts from other creators for this topic.")

    # Trial-local labels preserve creator grouping without revealing the
    # pseudonymous identifiers in the historical study or linking them across trials.
    creators, records = {}, []
    for position, row in enumerate(chosen, 1):
        alias = creators.setdefault(row["creator"], f"Study creator {len(creators)+1}")
        records.append(dict(id=f"study/{position}", creator=alias, platform="tiktok",
                            topic=topic, duration=row["duration"], views=row["views"],
                            engagement_rate=row["engagement_rate"], matched_topic=True,
                            engagement_basis="interactions_per_view"))
    info = dict(scope="duration" if use_band else "topic",
                lower=max(0, seconds-3) if use_band else None,
                upper=seconds+3 if use_band else None,
                periods=sorted({r["window"] for r in chosen}))
    return records, info


def build_asset(post: dict, uid: str) -> dict:
    """Convert a saved or live surprise result to a deterministic simulation input.

    The caller must resolve the record from its own store, never trust a browser's
    copy. Neither the post's comparison object nor its outcome fields are used.
    """
    row = post.get("record") if isinstance(post, dict) else None
    if not isinstance(uid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,100}", uid):
        raise ValueError("Invalid reference trial identifier.")
    if not isinstance(row, dict) or row.get("platform") != "tiktok":
        raise ValueError("Choose an Oriane TikTok post.")
    topic = row.get("topic")
    if topic not in ("Beverages", "Skincare"):
        raise ValueError("The study has no comparison for this topic.")
    duration = row.get("duration")
    if type(duration) not in (int, float) or not isfinite(duration) or duration <= 0:
        raise ValueError("This post needs a measured duration.")
    published = _timestamp(row.get("published_at"))
    clip, creator = row.get("platform_id"), row.get("creator")
    if (not isinstance(clip, str) or not re.fullmatch(r"[0-9]{15,22}", clip)
            or not isinstance(creator, str) or not re.fullmatch(r"@?[\w.-]{1,100}", creator)):
        raise ValueError("This post needs a valid source and creator.")
    handle = creator.lstrip("@")
    original = f"https://www.tiktok.com/@{quote(handle, safe='._-')}/video/{clip}"

    # An old full-projection record can still contain a shortened 340-character
    # transcript. Never infer a whole-video rate from any displayed excerpt.
    words = row.get("word_count")
    if type(words) is not int or words <= 0:
        words = None
    features = dict(duration=duration, word_count=words, keyframes=_thumbnail(row.get("thumbnail")),
                    transcript="", ocr="", timeline=[], scenes=[], has_audio=None)
    records, scope = _cohort(topic, duration, published, handle, clip)
    selection = ("Within three seconds of the rounded duration." if scope["scope"] == "duration"
                 else "All durations because the nearby group was too small.")
    detail = (f"Earlier TikTok posts matching the {topic.lower()} search, each with at least 100 views. "
              f"{selection} The source post and its creator handle are excluded.")
    asset = dict(id=uid, sample=False, reference_only=True, parent_id=None, edit=None,
                 name=f"@{handle} · TikTok", url=original, recommendations=[], features=features,
                 context=dict(platform="tiktok", category=topic, objective="engagement", creator=handle,
                              language=row.get("language") or "", region=row.get("country") or ""),
                 evidence=dict(status="study", detail=detail, records=records))

    prior = model.benchmark(asset)
    if prior["reference_count"] != len(records):
        raise ValueError("Could not reproduce the historical reference group.")
    asset["prior"] = prior
    inputs = ["Duration", "Historical interactions per view by creator"]
    neutral = ["Opening", "Pace", "Brightness", "Audio"]
    if words is not None:
        inputs.append("Text density")
        basis = ("Whitespace tokens in the returned transcript and distinct screen-text lines, "
                 "counted before shortening. The same words can occur in both.")
    else:
        neutral.append("Text density")
        basis = "No complete word count. Display excerpts do not affect this trial."
    asset["reference_trial"] = dict(
        **scope, creator=handle, topic=topic, url=original,
        embed_url=f"https://www.tiktok.com/player/v1/{clip}",
        published_at=row["published_at"], retrieved_at=post.get("retrieved_at"),
        duration=duration, word_count=words, text_basis=basis, inputs=inputs, neutral=neutral,
        reference_count=prior["reference_count"], creator_count=prior["creator_count"],
        prior_rate=prior["prior_rate"], selection=detail,
        limitation=("Only metadata informs this synthetic audience. The studio did not analyze the footage. "
                    "The target's public results are withheld. Earlier publication dates do not guarantee "
                    "that historical counts were available at posting time. This is not a forecast."))
    return asset
