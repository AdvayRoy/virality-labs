"""Local-only integration tests for independently uploaded revisions."""
from hashlib import sha256
from io import BytesIO
import json
import shutil

from fastapi import HTTPException, UploadFile
from fastapi.testclient import TestClient
import pytest

from lab import decision, media
from lab.alternative import attach
from lab.simulation import simulate


@pytest.fixture
def studio(tmp_path, monkeypatch):
    for key in ("ORIANE_API_KEY", "DEVIN_API_KEY", "DEVIN_ORG_ID"):
        monkeypatch.setenv(key, "")
    monkeypatch.setenv("DEVIN_CLI", "false")
    monkeypatch.setenv("VIRALITY_ENV_PATH", str(tmp_path / "missing"))
    from lab import server

    for module in (server, media, decision):
        monkeypatch.setattr(module, "STORE", tmp_path)

    def forbidden(*args, **kwargs):
        pytest.fail("A second upload must not query providers or refresh references.")

    monkeypatch.setattr(server.oriane, "configured", lambda: True)
    monkeypatch.setattr(server.oriane, "published", forbidden)
    monkeypatch.setattr(server.live, "fetch", forbidden)
    monkeypatch.setattr(server.devin, "render", forbidden)
    original = json.loads((media.ROOT / "research/inputs.json").read_text())[0]
    folder = server.allocate()
    shutil.copyfile(media.ROOT / "data/demo/source.mp4", folder / "video.mp4")
    original.update(id=folder.name, name="Source.mp4", parent_id=None, sample=True)
    original["evidence"]["discovery"] = {"status": "saved", "records": []}
    server.write(folder / "asset.json", original)
    run = _run(server, original)
    with TestClient(server.app) as client:
        yield server, client, original, run


def _run(server, asset):
    folder = server.allocate()
    result = next(x["result"] for x in simulate(asset, 42, 200, emit_agents=False)
                  if x["type"] == "complete")
    run = dict(id=folder.name, asset_id=asset["id"], status="complete", seed=42,
               population=200, result=result)
    server.write(folder / "run.json", run)
    return run


@pytest.mark.parametrize("ext", ["mp4", "mov"])
def test_upload_public_contract_and_persistence(studio, tmp_path, ext):
    server, client, a, run = studio
    source = tmp_path / f"revision.{ext}"
    media.execute(["ffmpeg", "-nostdin", "-v", "error", "-f", "lavfi", "-i",
                   "testsrc2=size=240x320:rate=24:duration=2", "-c:v", "libx264",
                   "-pix_fmt", "yuv420p", "-n", str(source)])
    assert source.stat().st_size > 8192
    name = f"My cut.{ext.upper()}"
    with source.open("rb") as upload:
        response = client.post("/api/alternatives", data={"simulation_id": run["id"]},
                               files={"file": ("C:\\private\\" + name, upload)})
    assert response.status_code == 200, response.text
    job = response.json()
    b = job["asset"]
    folder = tmp_path / b["id"]
    assert job["id"] == b["id"] and job["status"] == "complete"
    assert job["provider"] == b["edit"]["provider"] == "manual"
    assert job["session_id"] is job["session_url"] is None
    assert b["name"] == name and b["parent_id"] == a["id"] and not b["sample"]
    assert b["context"] == a["context"] and b["evidence"] == a["evidence"]
    assert b["prior"] == server.model_benchmark(a)
    assert b["features"]["codec"] == "h264" and b["features"]["duration"] == 2
    assert not b["features"]["has_audio"] and b["features"]["keyframes"]
    assert client.get(b["features"]["keyframes"][0]["url"]).content.startswith(b"\xff\xd8")
    assert client.get(f"/api/edits/{job['id']}").json() == job
    url = f"/api/assets/{b['id']}"
    assert client.get(url).json() == b
    edit = client.get(url + "/manifest.json").json()
    assert edit == b["edit"] and edit["duration"] == 2 and not edit["segments"]
    assert edit["summary"] and edit["changes"] and edit["simulation_id"] == run["id"]
    assert edit["input_sha256"] == sha256(source.read_bytes()).hexdigest()
    assert edit["source_sha256"] == a["sha256"]
    video = client.get(url + "/download").content
    assert sha256(video).hexdigest() == b["sha256"] == edit["output_sha256"]
    assert all(f.name == "video.mp4" or f.suffix in {".jpg", ".json"} for f in folder.iterdir())
    assert server.read("asset", a["id"]) == a
    assert server.read("run", run["id"]) == run
    if ext == "mp4":
        assert client.post("/api/simulations", json=dict(
            asset_id=b["id"], seed=43, population=200)).status_code == 409
        trial = _run(server, b)
        summary = client.get(url + "/decision").json()
        sensitivity = client.get(url + "/sensitivity").json()
        assert sensitivity["cases"][0]["delta_pp"] == summary["delta_pp"]
        review = client.get("/api/reviews/" + trial["id"]).json()
        assert review["job"] == job["id"] and review["original"] == run["id"]
        assert review["hashes"] == [a["sha256"], b["sha256"]]
        brief = client.get(url + "/brief", params={"trial": trial["id"]})
        assert brief.status_code == 200 and brief.content.count(b"data:video/mp4;base64,") == 2
        assert edit["summary"] in brief.text


def test_invalid_or_oversize_input_leaves_original_intact(studio, monkeypatch):
    server, client, a, run = studio
    before = set(server.STORE.iterdir())
    for name in ("file.m3u8", "x" * 181 + ".mov", "broken.mp4"):
        response = client.post("/api/alternatives", data={"simulation_id": run["id"]},
                               files={"file": (name, b"broken")})
        assert response.status_code == 422
    monkeypatch.setattr(media, "LIMIT", 10)
    for size in (None, 1, 11):
        upload = UploadFile(BytesIO(b"x" * 11), filename="x.mov", size=size)
        with pytest.raises(HTTPException) as err:
            attach(a, run, upload)
        assert err.value.status_code == 413
    assert set(server.STORE.iterdir()) == before
    assert server.digest(server.STORE / a["id"] / "video.mp4") == a["sha256"]


def test_reject_inconsistent_original(studio):
    server, _, a, run = studio
    for original, base in [(dict(a, parent_id="another"), run), (a, dict(run, status="running")),
                           (a, dict(run, asset_id="another")), (dict(a, sha256="changed"), run)]:
        with pytest.raises(HTTPException) as err:
            attach(original, base, UploadFile(BytesIO(b"x"), filename="x.mp4"))
        assert err.value.status_code == 409
