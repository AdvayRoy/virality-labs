"""Read the shipped Oriane snapshots. No lookups or viewer data."""
import json
from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from urllib.parse import urlsplit

DATA = Path(__file__).resolve().parents[1] / "data"
FIELDS = ("views", "likes", "comments", "shares", "duration", "published_at")
COLLECTIONS = (("Study", "oriane_study"), ("Search", "oriane_rich"),
               ("Trials", "oriane_examples"), ("Discovery", "oriane_collections"), ("Earlier search", "oriane_live"), ("Reports", "oriane"))
CONTEXT = ("followers", "engagement_rate", "engagement_basis", "rounded_counts",
           "text_kind", "text_words", "text_question", "hashtags_count", "keywords",
           "language", "country", "verified", "following", "posts", "interactions",
           "hashtags", "mentions", "coauthors", "audio_title", "audio_author", "audio_type",
           "transcript", "transcript_chunks", "ocr_frames", "comment_sentiment",
           "comment_sentiment_confidence", "transcript_sentiment", "transcript_sentiment_confidence",
           "popular_comment_count", "projection", "matched_topic", "match_reason",
           "share_rate", "views_per_follower", "interactions_per_follower")


@lru_cache(maxsize=1)
def atlas():
    """A point is one populated field from FIELDS per distinct platform post."""
    unique = {}
    duplicates = 0
    for collection, filename in COLLECTIONS:
        data = json.loads((DATA / (filename + ".json")).read_text())
        if collection == "Trials":data = [p["record"] for p in data]
        if collection == "Discovery":data = [r for group in data for r in group["records"]]
        private = collection == "Study"
        for row in data if isinstance(data, list) else data["records"]:
            # The study uses SHA-256 of video/{platformId}. Keep any overlap
            # private and never emit the hash, creator or URL of study records.
            if private:
                key = row["id"]
            else:
                post = urlsplit(row["url"]).path.rstrip("/").split("/")[-1]
                key = sha256(("video/" + post).encode()).hexdigest()
            identifier = (row["platform"], key)
            metrics = {k: row[k] for k in FIELDS if row.get(k) not in (None, "")}
            if identifier in unique:
                duplicates += 1
                prior = unique[identifier]
                if prior["collection"] != "Study":
                    for k, value in metrics.items():
                        prior["metrics"].setdefault(k, value)
                continue
            details = {k: row[k] for k in CONTEXT if row.get(k) not in (None, "", [])}
            if not private and row.get("caption"):
                details["reference_label" if row.get("caption_kind") else "caption"] = row["caption"]
            unique[identifier] = dict(
                collection=collection, platform=row["platform"], topic=row["topic"],
                title=f"Study post {len(unique)+1:03}" if private else "@" + row["creator"],
                source="/research/study-manifest.json" if private else row["source"],
                url=None if private else row["url"], metrics=metrics, details=details)
    rows = sorted(unique.values(), key=lambda r: ("Trials", "Discovery", "Search", "Study", "Reports", "Earlier search").index(r["collection"]))
    fields = {k: sum(k in r["metrics"] for r in rows) for k in FIELDS}
    collections = {name: sum(r["collection"] == name for r in rows) for name, _ in COLLECTIONS}
    return dict(posts=len(rows), points=sum(fields.values()), duplicates=duplicates,
                fields=fields, collections=collections, rows=rows)
