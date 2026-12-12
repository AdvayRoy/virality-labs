"""Single-machine studio. Local files and an Oriane SQLite ledger. No external job queue."""
import asyncio
from collections import deque
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import threading
import time
from typing import Literal
from urllib.parse import urlsplit
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, UploadFile, Form, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import media, devin, oriane, editing, decision, benchmark, sensitivity
from .simulation import simulate
from .model import benchmark as model_benchmark
from . import live, outcomes
from .media import ROOT, STORE

load_dotenv(os.environ.get("VIRALITY_ENV_PATH") or ROOT/".env")
STORE.mkdir(exist_ok=True,mode=0o700)
DISCOVERY=ROOT/"data"/"oriane_rich.json"
search_lock=threading.BoundedSemaphore(1)
LIVE_SAMPLE=ROOT/"data"/"oriane_live.json"
DEMO=ROOT/"data"/"SOL.mp4"
REPLAY=ROOT/"data"/"demo"
RESEARCH=ROOT/"research"
MODE=devin.mode()
app=FastAPI(title="Virality Labs",docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(TrustedHostMiddleware,allowed_hosts=["localhost","127.0.0.1","testserver"])
pool=ThreadPoolExecutor(max_workers=4)
render_lock=threading.BoundedSemaphore(2)
sim_lock=threading.BoundedSemaphore(3)
devin_lock=threading.BoundedSemaphore(1)
requests=deque()
guard=threading.Lock()
decision_guard=threading.Lock()
stress_guard=threading.Lock()
opening_guard=threading.Lock()
audit_slots=threading.BoundedSemaphore(2)
preview_slots=threading.BoundedSemaphore(4)


class Options(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    platform:Literal["tiktok","instagram","youtube"]="tiktok"
    language:str=Field(default="en",max_length=32)
    category:str=Field(default="",max_length=100)
    region:str=Field(default="",max_length=64)
    objective:Literal["retention","engagement","shares"]="engagement"
    creator:str=Field(default="",max_length=100)


class SimulationRequest(BaseModel):
    asset_id:str
    seed:int=Field(ge=0,lt=2**53,strict=True)
    population:int=Field(ge=100,le=100000,strict=True)


class EditRequest(BaseModel):
    audience:int|None=Field(default=None,ge=0,le=5,strict=True)
    goal:Literal["watch","shares","engagement"]="watch"
    simulation_id:str
    provider:Literal["local","devin","replay"]
    start:float|None=Field(default=None,gt=0,le=120,allow_inf_nan=False)
    consent:bool=Field(default=False,strict=True)


@app.middleware("http")
async def local_only(request:Request, call_next):
    if request.method=="POST":
        origin=request.headers.get("origin")
        if (origin and urlsplit(origin).hostname not in ("127.0.0.1","localhost","testserver")) or request.headers.get("sec-fetch-site")=="cross-site":
            return JSONResponse({"detail":"Use the local studio."},status_code=403)
        length=request.headers.get("content-length","")
        maximum=media.LIMIT+65536 if request.url.path in ("/api/assets","/api/alternatives") else 8192
        if not length.isdigit() or int(length)>maximum:
            return JSONResponse({"detail":"Request exceeds the studio limit."},status_code=413)
        now=time.monotonic()
        with guard:
            while requests and now-requests[0]>60:requests.popleft()
            if len(requests)>=36:
                return JSONResponse({"detail":"Too many jobs. Try again in a minute."},status_code=429)
            requests.append(now)
    response=await call_next(request)
    response.headers["X-Content-Type-Options"]="nosniff"
    response.headers["Referrer-Policy"]="no-referrer"
    response.headers["X-Frame-Options"]="DENY"
    if request.url.path.startswith("/api/"):response.headers["Cache-Control"]="private, no-store"
    return response


@app.exception_handler(media.MediaError)
async def media_failure(request,exc):
    return JSONResponse({"detail":str(exc)},status_code=422)


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream,'sha256').hexdigest()


def write(path,data):
    tmp=path.with_suffix(".part")
    tmp.write_text(json.dumps(data,allow_nan=False,ensure_ascii=False))
    tmp.replace(path)


def read(kind,uid):
    if not re.fullmatch("[0-9a-f]{32}",uid):
        raise HTTPException(404,"Unknown identifier.")
    path=STORE/uid/f"{kind}.json"
    if not path.is_file():raise HTTPException(404,"This item is unavailable.")
    return json.loads(path.read_text())


def editable(asset):
    if asset.get("reference_only"):
        raise HTTPException(409,"This post plays on TikTok. Upload a source file you can edit to render a new cut.")


def allocate():
    if shutil.disk_usage(STORE).free<450*1024**2:
        raise HTTPException(507,"Low disk space. Free 450 MB before starting another job.")
    path=STORE/uuid4().hex
    path.mkdir(mode=0o700)
    return path


@contextmanager
def slot(lock):
    if not lock.acquire(False):
        raise HTTPException(429,"Another job is running. Please retry shortly.")
    try:yield
    finally:lock.release()


def replay_available():
    return all((REPLAY/p).is_file() for p in ["cloud.mp4","cloud.json"])


@app.get("/api/status")
def status():
    return dict(studio="Virality Labs",oriane=oriane.configured(),oriane_frames=oriane._opted_in("ORIANE_ALLOW_FRAME_UPLOAD"),
                oriane_text=os.getenv("ORIANE_ALLOW_TEXT_SEARCH","").lower()=="true",
                devin=MODE!="off",devin_mode=MODE,devin_max_acu=devin.bound("DEVIN_MAX_ACU",2,1,5) if MODE=="api" else None,
                oriane_max=live.MAX_PER_QUERY,cloud_quota_blocked=(STORE/"cloud-out-of-quota").exists(),demo=DEMO.is_file(),replay=replay_available())


@app.get("/api/launch-review")
def launch_review():
    # Only the prepared studio film and its verified returned file are eligible.
    trial="f32414fda43740818b9006f8cba7ecb6"
    if (STORE/trial/"run.json").is_file():
        try:
            binding=reopen_review(trial)
            if list(binding["hashes"])==["4adea1e04be090aefb546781746c8da708839156c9eca6f049c2801bd03e568c",
                                        "6a76d699dd62b39bb0f3756fc210a3af66f312d41a77fad7e5343bbf48e42110"]:
                return {"trial":trial}
        except HTTPException:
            pass
    return {"trial":None}


@app.get("/api/showcase")
def showcase():
    # This is the public SOL review supplied with the local demo. No user
    # projects are enumerated. Source-only installs recreate it on request.
    trial="aaf79478623a432eb05e29fe9a25c40b"
    if (STORE/trial/"run.json").exists():
        try:
            binding=reopen_review(trial)
            if read("asset",binding["asset"]).get("sample"):
                return {"trial":trial}
        except HTTPException:
            pass
    return {"trial":None}


@app.get("/api/benchmarks")
def benchmarks(topic:Literal["Beverages","Skincare"],seconds:int,window:Literal["both","2026-08","2026-10"]="both"):
    if not 1<=seconds<=120:raise HTTPException(422,"Use 1–120 seconds.")
    return benchmark.reference(topic,seconds,window)


class FrameRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    index:int=Field(strict=True,ge=0,le=30)
    consent:bool=Field(default=False,strict=True)


@app.post("/api/assets/{uid}/visual")
def frame_search(uid:str,req:FrameRequest):
    if not req.consent:raise HTTPException(403,"Confirm sharing the selected still.")
    asset=read("asset",uid)
    editable(asset)
    if not asset["sample"] and not oriane._opted_in("ORIANE_ALLOW_FRAME_UPLOAD"):
        raise HTTPException(403,"Matching uploaded frames is disabled.")
    with slot(search_lock):
        try:return live.visual(asset,STORE/uid,req.index)
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
        except oriane.OrianeError as exc:raise HTTPException(503,str(exc)) from None


class PostPair(BaseModel):
    model_config=ConfigDict(extra="forbid")
    a:str=Field(max_length=1024)
    b:str=Field(max_length=1024)
    consent:bool=Field(default=False,strict=True)


@app.post("/api/outcomes")
def lookup_public(req:PostPair):
    if not req.consent:raise HTTPException(403,"Confirm the public post search.")
    with slot(search_lock):
        try:return outcomes.lookup(req.a,req.b)
        except ValueError as exc:raise HTTPException(422,str(exc)) from None
        except oriane.OrianeError as exc:raise HTTPException(503,str(exc)) from None


@app.get("/api/reviews/{trial}")
def reopen_review(trial:str):
    """Return local linkage only. The client keeps all authored feedback."""
    revision=read("run",trial)
    after=read("asset",revision["asset_id"])
    if not after.get("parent_id") or revision.get("status")!="complete":
        raise HTTPException(409,"This comparison is unavailable.")
    before=read("asset",after["parent_id"])
    base=read("run",after["edit"]["simulation_id"])
    if base["asset_id"]!=before["id"] or base["status"]!="complete" or not (STORE/after["id"]/"decision-report.json").is_file():
        raise HTTPException(409,"Could not verify the original run.")
    if any(digest(STORE/v["id"]/"video.mp4")!=v["sha256"] for v in [before,after]):
        raise HTTPException(409,"The files no longer match the saved review.")
    return dict(asset=before["id"],original=base["id"],job=after["id"],revised=trial,
                hashes=[before["sha256"],after["sha256"]],durations=[v["features"]["duration"] for v in [before,after]])


@app.get("/api/paths/{trial}")
def audience_paths(trial:str):
    from .paths import compare
    revised=read("run",trial)
    after=read("asset",revised["asset_id"])
    if not after.get("parent_id") or revised.get("status")!="complete":
        raise HTTPException(409,"Finish both simulations before tracing changes.")
    original=read("run",after["edit"]["simulation_id"])
    if original["asset_id"]!=after["parent_id"] or original["status"]!="complete":
        raise HTTPException(409,"The selected cuts do not match.")
    try:
        return JSONResponse(compare(STORE, original, revised))
    except (ValueError,OSError):
        raise HTTPException(409,"The original traces are missing or inconsistent.") from None


@app.get("/api/references")
def references():
    return json.loads(oriane.REPORTS.read_text())


def analyze(folder,name,context,original=None,edit=None,sample=False,*,use_live=True,inspiration=None):
    video=folder/"video.mp4"
    locked = None
    if sample or (edit and edit["provider"]=="replay") or (not original and context["language"]=="en"):
        tag = "original" if not original else "cloud"
        cached=REPLAY/tag/"features.json"
        if cached.exists():
            saved=json.loads(cached.read_text())
            if saved["sha256"]==digest(video):
                locked=saved["features"]
                for frame in locked["keyframes"]:
                    frame_name=Path(frame["url"]).name
                    shutil.copyfile(cached.parent/frame_name,folder/frame_name)
                    frame["url"]=f"/api/assets/{folder.name}/{frame_name}"
    f=locked or media.analyze(video,folder.name,context["language"])
    # Preserve the entire evidence pool and the duration stratum for paired runs.
    if original:
        evidence=original["evidence"]
    elif sample:
        evidence=oriane.published(f,context,folder=folder)
        if DISCOVERY.exists():
            rich=json.loads(DISCOVERY.read_text())
            evidence["discovery"]={**rich,"status":"saved","cached":True}
        elif LIVE_SAMPLE.exists():
            data=json.loads(LIVE_SAMPLE.read_text())
            evidence["live_records"]=data["records"] if isinstance(data,dict) else data
            if isinstance(data,dict):
                evidence["live_detail"]=data.get("detail","Saved Oriane search")
    else:
        if use_live and oriane.configured():
            with slot(search_lock):
                evidence=live.fetch(f,context,folder)
            if not evidence.get("records"):
                evidence=oriane.published(f,context,evidence.get("detail","Live results unavailable."),folder)
        else:
            evidence=oriane.published(f,context,folder=folder)
    recs=editing.recommend(f,context,evidence)
    asset=dict(id=folder.name,name=name,url=f"/api/assets/{folder.name}/video.mp4",
               context=context,features=f,evidence=evidence,recommendations=recs,edit=edit,
               sample=sample,cached_features=bool(locked),parent_id=original["id"] if original else None,sha256=digest(video))
    if inspiration:asset["inspiration"]=inspiration
    asset["prior"]=model_benchmark(asset)
    write(folder/"asset.json",asset)
    return asset


@app.post("/api/assets")
def upload(file:UploadFile,context:str=Form("{}"),use_live:bool=Form(True),reference:str=Form("")):
    # A brief can travel with a draft without becoming evidence or altering a prior.
    inspiration=resolve_post(reference) if reference else None
    try:options=Options.model_validate_json(context)
    except ValidationError:raise HTTPException(422,"Please check video settings.") from None
    name=Path((file.filename or "").replace("\\","/")).name
    if Path(name).suffix.lower() not in {".mov",".mp4"} or len(name)>180:
        raise HTTPException(422,"Select an MP4 or MOV video.")
    if file.size is not None and file.size>media.LIMIT:
        raise HTTPException(413,"The file exceeds 100 MB.")
    with slot(render_lock):
        folder=allocate()
        source=folder/("source"+Path(name).suffix.lower())
        with source.open("xb") as output:
            shutil.copyfileobj(file.file,output,1024*512)
        media.normalize(source,folder/"video.mp4")
        return analyze(folder,name,options.model_dump(),use_live=use_live,inspiration=inspiration)


@app.post("/api/alternatives")
def upload_revision(simulation_id:str=Form(...), file:UploadFile=...):
    from .alternative import attach
    run=read("run",simulation_id)
    original=read("asset",run["asset_id"])
    editable(original)
    if run["status"]!="complete" or original.get("parent_id"):
        raise HTTPException(409,"Finish the original simulation before adding a cut.")
    with slot(render_lock):
        return attach(original,run,file)


demo_lock=threading.Lock()


@app.get("/api/collections")
def collections():
    return json.loads((ROOT/"data"/"oriane_collections.json").read_text())


@app.post("/api/studio-film")
def studio_film():
    """Reusable, editable product footage. No third-party player is imported."""
    source=ROOT/"data"/"studio.mp4"
    if not source.is_file():raise HTTPException(404,"The product film is missing.")
    with demo_lock, slot(render_lock):
        version=[digest(p) for p in [source,Path(media.__file__),Path(editing.__file__),oriane.REPORTS]]
        stamp=STORE/"studio-film.json"
        if stamp.exists():
            cached=json.loads(stamp.read_text())
            path=STORE/cached["id"]
            if (cached.get("version")==version and (path/"asset.json").is_file()
                    and (path/"video.mp4").is_file() and digest(path/"video.mp4")==cached.get("sha256")):
                return read("asset",cached["id"])
        folder=allocate()
        media.normalize(source,folder/"video.mp4")
        film=analyze(folder,"Virality Labs · Launch.mp4",Options(category="Video editing software").model_dump(),use_live=False)
        write(stamp,dict(id=film["id"],version=version,sha256=film["sha256"]))
        return film


@app.post("/api/demo")
def demo():
    if not DEMO.is_file():raise HTTPException(404,"Sample not installed.")
    with demo_lock, slot(render_lock):
        stamp=STORE/"sample.json"
        version=["sample-v7",digest(DISCOVERY) if DISCOVERY.is_file() else None,digest(REPLAY/"source.mp4") if (REPLAY/"source.mp4").is_file() else None,digest(REPLAY/"original"/"features.json") if (REPLAY/"original"/"features.json").is_file() else None,digest(LIVE_SAMPLE) if LIVE_SAMPLE.is_file() else None,digest(DEMO),digest(oriane.REPORTS),oriane.configured(),digest(Path(oriane.__file__)),digest(Path(media.__file__)),digest(Path(editing.__file__)),digest(oriane.APPEARANCE) if oriane.APPEARANCE.is_file() else None]
        if stamp.exists():
            saved=json.loads(stamp.read_text())
            if saved["version"]==version and (STORE/saved["id"]/"asset.json").is_file():
                return read("asset",saved["id"])
        folder=allocate()
        if (REPLAY/"source.mp4").is_file():
            shutil.copyfile(REPLAY/"source.mp4",folder/"video.mp4")
        else:
            media.normalize(DEMO,folder/"video.mp4")
        original=analyze(folder,DEMO.name,Options(category="Food & Drink").model_dump(),sample=True)
        write(stamp,{"id":original["id"],"version":version})
        return original


class ReferenceRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    mode:Literal["refresh","saved","select"]
    ids:list[str]=Field(default_factory=list,max_length=60)
    consent:bool=Field(default=False,strict=True)


@app.post("/api/assets/{uid}/references")
def update_references(uid:str,req:ReferenceRequest):
    """An experiment always owns an immutable reference set. Re-benchmarking forks the original."""
    asset=read("asset",uid)
    editable(asset)
    if asset.get("parent_id"):raise HTTPException(409,"Start from the original to preserve the comparison.")
    parent=STORE/uid
    if req.mode=="select":
        source=asset["evidence"].get("discovery") or asset["evidence"]
        ids=set(req.ids)
        if source["status"] not in {"live","saved"} or not ids or not ids<={r["id"] for r in source["records"]}:
            raise HTTPException(422,"Choose posts in the current search.")
        for row in source["records"]:
            row.setdefault("suggested",row["matched_topic"])
            row["matched_topic"]=row["id"] in ids
        selected=[r for r in source["records"] if r["matched_topic"]]
        evidence={**source,"detail":f"Manual selection of {len(ids)} posts from {len(source['records'])} results.","selected":True,"benchmark":live._benchmark(selected),"cached":True,"credits_consumed":0}
    elif req.mode=="refresh":
        if not req.consent:raise HTTPException(403,"Confirm this Oriane search first.")
        if not oriane.configured():raise HTTPException(503,"Add an Oriane key to refresh.")
        with slot(search_lock):
            evidence=live.fetch(asset["features"],asset["context"],parent,refresh=True,sample=asset["sample"])
        if not evidence.get("records") or evidence.get("status")!="live" or evidence.get("cached"):
            raise HTTPException(503,evidence.get("detail") or "No fresh matches. The previous set is intact.")
    else:
        if not asset.get("sample") or not DISCOVERY.is_file():raise HTTPException(409,"No saved study for this clip.")
        evidence=json.loads(DISCOVERY.read_text())
        evidence.update(status="saved",cached=True,credits_consumed=0)
    if digest(parent/"video.mp4")!=asset["sha256"]:raise HTTPException(409,"The source changed. Load it again.")
    folder=allocate()
    shutil.copyfile(parent/"video.mp4",folder/"video.mp4")
    for frame in asset["features"]["keyframes"]:
        file=Path(frame["url"]).name
        if not re.fullmatch(r"frame-\d+\.jpg",file):raise HTTPException(422,"Missing keyframe.")
        shutil.copyfile(parent/file,folder/file)
        frame["url"]=f"/api/assets/{folder.name}/{file}"
    asset.update(id=folder.name,url=f"/api/assets/{folder.name}/video.mp4",evidence=evidence,
                 recommendations=editing.recommend(asset["features"],asset["context"],evidence))
    asset["prior"]=model_benchmark(asset)
    write(folder/"asset.json",asset)
    return asset


@app.get("/api/assets/{uid}")
def get_asset(uid:str):
    return read("asset",uid)


def stress_test(previous,asset,run):
    """Cache only for this exact pair, seed, configuration and model versions."""
    saved=STORE/asset["id"]/"sensitivity-v1.json"
    fingerprint=hashlib.sha256(json.dumps([previous,asset,run],sort_keys=True).encode())
    for module in ("sensitivity","model","simulation","decision","oasis_recsys"):
        fingerprint.update(Path(__file__).with_name(module+".py").read_bytes())
    code=fingerprint.hexdigest()
    with stress_guard:
        if saved.is_file():
            cached=json.loads(saved.read_text())
            if cached["fingerprint"]==code:return cached["result"]
        try:
            result=sensitivity.check_pair(previous,asset,run)
        except ValueError as exc:
            raise HTTPException(409,str(exc)) from None
        baseline,neutral,social,reverse=(c["delta_pp"] for c in result["cases"])
        if result["extraction_warning"]:
            risk="extraction"
            message="Verify the transcripts before interpreting this pair."
        elif abs(baseline)<.10:
            risk="small"
            message="The simulated gap is under 0.10 points. Test both before deciding."
        elif baseline*neutral<=0 or baseline*social<=0:
            risk="unstable"
            message="The lead disappears under a neutral assumption. Run a randomized test before choosing."
        elif abs(neutral)<abs(baseline)*.5 or baseline*reverse<0:
            risk="opening"
            message="The result depends on how viewers respond to the opening. Test the first seconds with viewers."
        else:
            risk="consistent"
            message="The same cut leads under all four assumptions. Confirm it with a randomized audience test."
        result.update(risk=risk, guidance=message)
        write(saved,{"fingerprint":code,"result":result})
        return result


@app.get("/api/assets/{uid}/{name}")
def media_item(uid:str,name:str,trial:str=""):
    asset=read("asset",uid)
    editable(asset)
    if name in ("decision","brief","sensitivity") and asset.get("parent_id"):
        previous=read("asset",asset["parent_id"])
        run=read("run",asset["edit"]["simulation_id"])
        if name=="sensitivity":
            return stress_test(previous,asset,run)
        saved=STORE/uid/"decision-report.json"
        with decision_guard:
            if not saved.exists():
                write(saved,decision.decide(previous,asset,run))
            summary=json.loads(saved.read_text())
        if name=="decision":return summary
        if trial:
            check=read("run",trial)
            if check["asset_id"]!=uid or check["status"]!="complete":
                raise HTTPException(409,"Cut and comparison do not match.")
        # The client receives the same assumption warning as the comparison screen.
        report=stress_test(previous,asset,run)
        revised_summary={**summary, "sensitivity":report["cases"], "detail":summary["detail"]+" "+report["guidance"]}
        return StreamingResponse(decision.document(previous,asset,revised_summary,trial),
                media_type="text/html",headers={"Content-Disposition":'attachment; filename="Creative-review.html"'})
    if name=="sources.json":
        return JSONResponse({"source_sha256":asset["sha256"],"evidence":asset["evidence"],"prior":asset.get("prior")},
                headers={"Content-Disposition":'attachment; filename="Oriane-evidence.json"'})
    if name=="download":return FileResponse(STORE/uid/"video.mp4",filename="Virality-Labs-"+uid[:8]+".mp4")
    if name=="manifest.json" and asset.get("edit"):return JSONResponse(asset["edit"],headers={"Content-Disposition":'attachment; filename="edit-manifest.json"'})
    if (name=="video.mp4" or re.fullmatch(r"frame-\d+\.jpg",name)) and (STORE/uid/name).is_file():
        return FileResponse(STORE/uid/name)
    raise HTTPException(404,"Unknown media file.")


def run_simulation(folder,run,asset):
    try:
        with (folder/"trace.ndjson").open("w") as trace,(folder/"events.ndjson").open("w") as stream:
            def persist(event):
                trace.write(json.dumps(event,separators=(",",":"),allow_nan=False)+"\n")
            packets=simulate(asset,run["seed"],run["population"],simulation_id=folder.name,trace=persist)
            for packet in packets:
                if packet["type"]=="complete":
                    trace.flush()
                    run.update(result=packet["result"],status="complete")
                    write(folder/"run.json",run)
                stream.write(json.dumps(packet,separators=(",",":"),allow_nan=False)+"\n")
                stream.flush()
                if packet["type"]=="tick":time.sleep(.27)
    except Exception:
        run.update(status="failed")
        write(folder/"run.json",run)
    finally:sim_lock.release()


@app.post("/api/simulations")
def start_simulation(req:SimulationRequest):
    asset=read("asset",req.asset_id)
    if asset["parent_id"]:
        edit=asset["edit"]
        base=read("run",edit["simulation_id"])
        if req.seed!=base["seed"] or req.population!=base["population"]:
            raise HTTPException(409,"Use the original seed and population for a matched comparison.")
    folder=allocate()
    if not sim_lock.acquire(False):raise HTTPException(429,"Simulation capacity reached.")
    run=dict(**req.model_dump(),id=folder.name,status="running",result=None)
    write(folder/"run.json",run)
    (folder/"events.ndjson").touch()
    pool.submit(run_simulation,folder,run,asset)
    return {"id":folder.name}


@app.get("/api/simulations/{uid}")
def get_simulation(uid:str):
    return read("run",uid)


@app.get("/api/simulations/{uid}/events")
def events(uid:str):
    read("run",uid)
    async def iterator():
        timeout=time.monotonic()+70
        with (STORE/uid/"events.ndjson").open("rb") as stream:
            while time.monotonic()<timeout:
                pos=stream.tell()
                line=stream.readline()
                if line.endswith(b"\n"):
                    yield b"data: "+line+b"\n"
                    if line.startswith(b'{"type":"complete"'):return
                else:
                    stream.seek(pos)
                    if read("run",uid)["status"]=="failed":break
                    await asyncio.sleep(.06)
        yield b'data: {"type":"error","detail":"Simulation interrupted. Please start a new run."}\n\n'
    return StreamingResponse(iterator(),media_type="text/event-stream",headers={"X-Accel-Buffering":"no"})


@app.get("/api/simulations/{uid}/viewer/{agent_id}")
def explain_viewer(uid:str,agent_id:int,through:int|None=None):
    from .audit import inspect_agent
    run=read("run",uid)
    if run["status"]!="complete":
        raise HTTPException(409,"Finish the simulation to inspect this viewer.")
    if not 0<=agent_id<run["population"] or through is not None and not 1<=through<=24:
        raise HTTPException(422,"Choose a viewer and tick in this simulation.")
    with slot(audit_slots):
        try:
            return inspect_agent(read("asset",run["asset_id"]),run,agent_id,through=through)
        except ValueError:
            raise HTTPException(409,"This replay no longer matches the recorded simulation.") from None


@app.get("/api/simulations/{uid}/openings")
def compare_openings(uid:str):
    from .openings import audition
    run=read("run",uid)
    asset=read("asset",run["asset_id"])
    editable(asset)
    if run["status"]!="complete" or asset.get("parent_id"):
        raise HTTPException(409,"Finish the original simulation first.")
    key=hashlib.sha256(json.dumps([run,asset],sort_keys=True).encode())
    for name in ("openings","model","simulation","media","editing","oasis_recsys"):
        key.update(Path(__file__).with_name(name+".py").read_bytes())
    cache=STORE/uid/"openings.json"
    with opening_guard:
        if cache.is_file():
            saved=json.loads(cache.read_text())
            if saved["code"]==key.hexdigest():return saved["result"]
        with slot(audit_slots):
            result=audition(asset,run)
        write(cache,{"code":key.hexdigest(),"result":result})
        return result


@app.get("/api/simulations/{uid}/audience-cut")
def audience_cut(uid:str,audience:int=0,goal:Literal["watch","shares","engagement"]="watch"):
    from . import audience_edit
    run=read("run",uid)
    asset=read("asset",run["asset_id"])
    editable(asset)
    if run["status"]!="complete" or asset.get("parent_id"):
        raise HTTPException(409,"Finish the original simulation first.")
    source=STORE/asset["id"]/"video.mp4"
    if digest(source)!=asset["sha256"]:raise HTTPException(409,"Source integrity check failed.")
    cache=STORE/uid/"audience-plan.json"
    key=hashlib.sha256(json.dumps([run,asset],sort_keys=True).encode())
    for name in ("audience_edit","openings","model","simulation","media","oasis_recsys"):
        key.update(Path(__file__).with_name(name+".py").read_bytes())
    with opening_guard:
        saved=json.loads(cache.read_text()) if cache.exists() else {}
        if saved.get("code")!=key.hexdigest():
            with slot(audit_slots):
                saved={"code":key.hexdigest(),"result":audience_edit.screen(source,asset,run)}
            write(cache,saved)
    try:spec=audience_edit.plan(asset,saved["result"],audience,goal)
    except ValueError as exc:raise HTTPException(422,str(exc)) from None
    spec["sent_references"]=len(devin.handoff(asset,run["result"],spec,MODE=="api")["evidence"])
    return spec


@app.get("/api/simulations/{uid}/plan")
def edit_preview(uid:str):
    run=read("run",uid)
    if run.get("status")!="complete":raise HTTPException(409,"Wait until simulation completes.")
    asset=read("asset",run["asset_id"])
    editable(asset)
    spec=editing.plan(asset,run["result"])
    return dict(duration=spec["duration"],changes=spec["changes"],segments=spec["segments"],
                reference_count=run["result"]["model"]["reference_count"],
                sent_references=len(devin.handoff(asset,run["result"],spec,MODE=="api")["evidence"]),
                max_acu=devin.bound("DEVIN_MAX_ACU",2,1,5) if MODE=="api" else None)


@app.get("/api/simulations/{uid}/trace")
def trace(uid:str):
    if read("run",uid)["status"]!="complete":raise HTTPException(409,"Simulation in progress.")
    return FileResponse(STORE/uid/"trace.ndjson",filename="trace-"+uid[:8]+".ndjson",media_type="application/x-ndjson")


def run_edit(folder,job,asset,run):
    def update(**fields):
        job.update(**fields)
        write(folder/"job.json",job)
    try:
        update(status="running")
        source=STORE/asset["id"]/"video.mp4"
        out=folder/"video.mp4"
        provider=job["provider"]
        spec=job.get("audience_plan") or job.get("timeline") or editing.plan(asset,run["result"])
        if job.get("opening_start") is not None:
            start,duration=job["opening_start"],asset["features"]["duration"]
            spec={"summary":f"Started at {start:.3f}s. Kept the rest of the original at its recorded speed.",
                  "changes":[f"Removed the first {start:.3f} seconds after testing opening activity. Check audio and context."],
                  "duration":round(duration-start,4),"segments":[{"start":start,"end":duration,"speed":1.0}]}
        write(folder/"decision.json",spec)
        if provider=="devin":
            manifest=devin.render(source,out,asset,run["result"],spec,MODE,update)
        elif provider=="replay":
            cached=json.loads((REPLAY/"cloud.json").read_text())
            if cached["source_sha256"]!=asset["sha256"] or cached["output_sha256"]!=digest(REPLAY/"cloud.mp4"):
                raise devin.DevinError("The previously rendered files no longer match this sample.")
            update(session_id=cached["session_id"],session_url=cached["session_url"],detail="Loading a verified Devin Cloud edit")
            shutil.copyfile(REPLAY/"cloud.mp4",out)
            manifest=cached["manifest"]
        else:
            update(detail="Local FFmpeg · Rendering the edit")
            if job.get("timeline"):
                from .timeline import render
                manifest=render(source,out,spec)
            else:
                editing.render(source,out,spec)
                manifest=spec
        update(detail="Validating frames and measuring the revised video")
        if provider!="replay" and not job.get("timeline"):media.validate_render(out)
        if digest(source)!=asset["sha256"]:raise media.MediaError("Source integrity check failed.")
        edit={**manifest,"provider":provider,"simulation_id":run["id"],"session_id":job["session_id"],"session_url":job["session_url"],
              "source_sha256":asset["sha256"],"output_sha256":digest(out),
              "transport":("cloud replay" if provider=="replay" else MODE if provider=="devin" else "ffmpeg")}
        if spec.get("target"):
            edit["audience_test"]=spec["target"]
        result=analyze(folder,"SOL • Edit.mp4" if asset["sample"] else "Edit.mp4",asset["context"],asset,edit)
        label={"devin":"Devin "+MODE.upper(),"local":"Local FFmpeg","replay":"Previous Devin Cloud run"}[provider]
        update(asset=result,status="complete",detail=label+" · "+manifest["summary"])
    except (media.MediaError,devin.DevinError) as exc:
        update(status="failed",detail=str(exc))
    except Exception:
        update(status="failed",detail="The edit failed validation. The original is intact.")
    finally:
        render_lock.release()
        if job["provider"]=="devin":devin_lock.release()


class TimelineRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    simulation_id:str
    segments:list[dict]=Field(min_length=1,max_length=32)


@app.get("/api/proposal/{uid}")
def suggest_sequence(uid:str,mode:Literal["tighten","fast","highlight"]):
    from .timeline import propose
    asset=read("asset",uid)
    editable(asset)
    try:
        return propose(asset,mode)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None


@app.post("/api/timeline")
def render_sequence(req:TimelineRequest):
    from .timeline import validate
    run=read("run",req.simulation_id)
    asset=read("asset",run["asset_id"])
    editable(asset)
    if run["status"]!="complete" or asset.get("parent_id"):
        raise HTTPException(409,"Run the original before testing a timeline.")
    try:
        spec=validate(asset,req.segments)
    except ValueError as exc:
        raise HTTPException(422,str(exc)) from None
    if digest(STORE/asset["id"]/"video.mp4")!=asset["sha256"]:
        raise HTTPException(409,"The original has changed. Import it again.")
    folder=allocate()
    if not render_lock.acquire(False):raise HTTPException(429,"Rendering capacity reached.")
    job=dict(id=folder.name,provider="local",status="queued",detail="Waiting for timeline render",
             session_id=None,session_url=None,asset=None,timeline=spec)
    write(folder/"job.json",job)
    pool.submit(run_edit,folder,job.copy(),asset,run)
    return job


@app.post("/api/edits")
def edit(req:EditRequest):
    run=read("run",req.simulation_id)
    asset=read("asset",run["asset_id"])
    editable(asset)
    if run["status"]!="complete":raise HTTPException(409,"Finish the simulation before editing.")
    if req.audience is not None and (req.provider!="devin" or req.start is not None):
        raise HTTPException(422,"Use the Devin audience workflow.")
    if req.start is not None:
        if (req.provider!="local" or asset.get("parent_id") or req.start>asset["features"]["duration"]-1
                or digest(STORE/asset["id"]/"video.mp4")!=asset["sha256"]):
            raise HTTPException(422,"Choose a valid local opening on the original.")
        if not any(c["start"]==req.start for c in compare_openings(run["id"])["candidates"]):
            raise HTTPException(422,"Choose an opening from this simulation.")
    if req.provider=="replay" and (not asset["sample"] or not replay_available()):
        raise HTTPException(409,"A completed session is available only for the original sample.")
    if req.provider=="devin":
        if not req.consent:raise HTTPException(403,"Confirm transfer to Devin first.")
        if MODE=="api" and (STORE/"cloud-out-of-quota").exists():raise HTTPException(409,"Cloud quota exhausted. Verify your balance before restarting.")
        if MODE=="off":raise HTTPException(503,"Connect the Devin API or sign in to Devin CLI.")
    plan=audience_cut(req.simulation_id,req.audience,req.goal) if req.audience is not None else None
    folder=allocate()
    if not render_lock.acquire(False):raise HTTPException(429,"Rendering capacity reached.")
    if req.provider=="devin" and not devin_lock.acquire(False):
        render_lock.release()
        raise HTTPException(429,"A Devin session is already running.")
    job=dict(id=folder.name,provider=req.provider,status="queued",detail="Waiting for editor",
             session_id=None,session_url=None,asset=None)
    if plan:job["audience_plan"]=plan
    if req.start is not None:job["opening_start"]=req.start
    write(folder/"job.json",job)
    pool.submit(run_edit,folder,job.copy(),asset,run)
    return job


@app.get("/api/edits/{uid}")
def get_job(uid:str):
    return read("job",uid)


@app.get("/api/atlas")
def oriane_atlas():
    from .atlas import atlas
    return JSONResponse(atlas())


def keep_post(post):
    # A client can select a saved post but cannot author its model inputs.
    folder=allocate()
    doc={**post,"trial_id":folder.name}
    write(folder/"post.json",doc)
    return doc


@app.get("/api/examples")
def example_posts():
    from .atlas import atlas
    from .surprise import _comparison
    items=json.loads((ROOT/"data"/"oriane_examples.json").read_text())
    library=atlas()
    return {"points":library["points"],"posts":library["posts"],"fields":library["fields"],
            "clips":[{**p,"trial_id":"example-"+str(i),"baseline":_comparison(p["record"])}
                      for i,p in enumerate(items)]}


def resolve_post(key):
    if key.startswith("example-"):
        for post in example_posts()["clips"]:
            if post["trial_id"]==key:return post
        raise HTTPException(404,"Unknown example.")
    return read("post",key)


@app.post("/api/reference/{key}")
def import_reference(key:str):
    from .reference_trial import build_asset
    post=resolve_post(key)
    folder=allocate()
    try:asset=build_asset(post,folder.name)
    except ValueError:
        raise HTTPException(422,"Cannot run this reference. Choose a post with a duration and comparable records.") from None
    asset["source_post"]=post
    write(folder/"asset.json",asset)
    return asset


@app.get("/api/preview/{index}")
def audience_preview(index:int):
    from .reel import preview
    if not 0<=index<len(example_posts()["clips"]):
        raise HTTPException(404,"No preview for this post.")
    return preview(index)


@app.get("/api/experiment/{index}")
def experiment(index:int,mode:Literal["off","standard","double"]="off",seed:int=42):
    from .reel import experiment as matched
    if not 0<=index<len(example_posts()["clips"]) or not 0<=seed<=9999999:
        raise HTTPException(422,"Choose an available post and a valid seed.")
    async def iterator():
        if not preview_slots.acquire(False):
            yield b'data: {"error":"Busy"}\n\n'
            return
        try:
            for packet in matched(index,mode,seed):
                yield ('data: '+json.dumps(packet,separators=(",",":"))+'\n\n').encode()
                await asyncio.sleep(.145)
        finally:
            preview_slots.release()
    return StreamingResponse(iterator(),media_type="text/event-stream",
                             headers={"X-Accel-Buffering":"no","Cache-Control":"no-store"})


class DiscoveryRequest(BaseModel):
    model_config=ConfigDict(extra="forbid")
    term:str=Field(max_length=80,min_length=2)
    field:Literal["caption","transcript","onScreenText"]


@app.post("/api/discovery")
def search_posts(req:DiscoveryRequest):
    from .discovery import search
    with slot(search_lock):
        try:
            return search(req.term,req.field)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from None
        except oriane.OrianeError as exc:
            raise HTTPException(503,str(exc)) from None


class PublicLink(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    url:str=Field(min_length=1,max_length=1024)


@app.post("/api/lookup")
def public_link(req:PublicLink):
    from .lookup import lookup
    with slot(search_lock):
        try:
            return keep_post(lookup(req.url))
        except ValueError:
            raise HTTPException(422,"Paste the full tiktok.com/@creator/video/… address from your browser.") from None
        except oriane.OrianeError as exc:
            raise HTTPException(503,str(exc)) from None


@app.post("/api/surprise")
def real_post():
    from .surprise import surprise
    with slot(search_lock):
        try:
            return keep_post(surprise())
        except Exception:
            raise HTTPException(503,"Live post unavailable. Try the saved Oriane collection or check the credit budget.") from None


@app.get("/agency")
def agency():
    html=(ROOT/"docs"/"Pilot.html").read_text()
    return HTMLResponse(html.replace("../web/public/mark.svg","/mark.svg").replace("../film/fonts/","/agency/fonts/").replace("http://127.0.0.1:8766/", "/"))


@app.get("/agency/fonts/{font}")
def agency_fonts(font:str):
    if font not in {"inter.woff2","mono.woff2"}:
        raise HTTPException(404,"Unknown font.")
    return FileResponse(ROOT/"film"/"fonts"/font)


@app.get("/science")
def evidence_page():
    return FileResponse(RESEARCH/"behavior.html",media_type="text/html")


@app.get("/research/{name}")
def research(name:str):
    if name not in {"behavior.pdf","behavior.json","search-comparison.json","cloud-comparison.json","report.pdf","results.json","manifest.json","model-card.md","capabilities.json","predictions.csv","config.json","paired.csv","empirical.json","live-study.json","live-study.md","trace.ndjson.gz","study-manifest.json"} or not (RESEARCH/name).is_file():
        raise HTTPException(404,"Research file unavailable.")
    return FileResponse(RESEARCH/name)


app.mount("/",StaticFiles(directory=ROOT/"web"/"dist",html=True,check_dir=False),name="studio")
