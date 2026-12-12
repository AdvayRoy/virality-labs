"""Attach a user-supplied second cut to a completed local audience run."""
import hashlib
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory

from fastapi import HTTPException, UploadFile

from . import media


def _copy_input(file: UploadFile, path: Path) -> str:
    """Bound the bytes actually read even when multipart size is unavailable."""
    total = 0
    digest = hashlib.sha256()
    with path.open("xb") as stream:
        while chunk := file.file.read(512 * 1024):
            total += len(chunk)
            if total > media.LIMIT:
                raise HTTPException(413, "The file exceeds 100 MB.")
            digest.update(chunk)
            stream.write(chunk)
    return digest.hexdigest()


def _describe(original, revision):
    a, b = original["features"], revision["features"]
    edit = revision["edit"]
    if original["sha256"] == revision["sha256"]:
        summary = "Both normalized videos are identical."
    elif original["sha256"] == edit["input_sha256"]:
        summary = "The upload matches cut A. Re-encoding can change the measurements."
    else:
        summary = "Uploaded cut B uses the same audience settings and references as cut A."
    # Report measured differences only. An independent upload has no verified
    # mapping between the original and revised timelines.
    changes = [
        f"Duration · A {a['duration']:.3f} s → B {b['duration']:.3f} s",
        f"Opening activity (0–1) · A {a['hook']:.3f} → B {b['hook']:.3f}",
    ]
    if a["has_audio"] != b["has_audio"]:
        changes.append("Only cut B has audio." if b["has_audio"] else "Only cut A has audio.")
    edit.update(summary=summary, changes=changes, duration=b["duration"], segments=[])


def attach(original: dict, run: dict, file: UploadFile) -> dict:
    """Normalize and measure B, then return a completed job. Caller holds the render slot."""
    from . import server

    if (original.get("parent_id") or run.get("status") != "complete"
            or not run.get("id") or run.get("asset_id") != original["id"]):
        raise HTTPException(409, "Finish the original simulation before adding a cut.")
    name = Path((file.filename or "").replace("\\", "/")).name
    suffix = Path(name).suffix.lower()
    if suffix not in {".mov", ".mp4"} or len(name) > 180 or not name.isprintable():
        raise HTTPException(422, "Select an MP4 or MOV video.")
    if file.size is not None and file.size > media.LIMIT:
        raise HTTPException(413, "The file exceeds 100 MB.")

    before = server.STORE / original["id"] / "video.mp4"
    if not before.is_file() or before.is_symlink() or server.digest(before) != original["sha256"]:
        raise HTTPException(409, "The original video has changed. Load it again.")

    folder = server.allocate()
    try:
        video = folder / "video.mp4"
        with TemporaryDirectory(dir=folder) as private:
            source = Path(private) / ("source" + suffix)
            uploaded = _copy_input(file, source)
            media.normalize(source, video)

        edit = dict(provider="manual", transport="upload", simulation_id=run["id"],
                    session_id=None, session_url=None, source_sha256=original["sha256"],
                    input_sha256=uploaded, output_sha256=server.digest(video))
        # Passing the parent makes the shared analyzer reuse the entire reference
        # panel, including its frozen duration stratum. It skips all discovery.
        asset = server.analyze(folder, name, original["context"], original=original, edit=edit)
        _describe(original, asset)
        server.write(folder / "asset.json", asset)
        job = dict(id=folder.name, provider="manual", status="complete", session_id=None,
                   session_url=None, detail=asset["edit"]["summary"], asset=asset)
        server.write(folder / "job.json", job)
        return job
    except Exception:
        # Only the unpublished, newly allocated revision can be partial.
        shutil.rmtree(folder, ignore_errors=True)
        raise
