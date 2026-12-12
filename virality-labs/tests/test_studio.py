"""Local integration checks. No paid requests or real credentials."""
import hashlib
import json
import shutil
import uuid

import httpx
from fastapi.testclient import TestClient
import pytest

from lab import benchmark, devin, decision, media, oriane


@pytest.fixture
def studio(tmp_path,monkeypatch):
    for k in ("ORIANE_API_KEY","DEVIN_ORG_ID","DEVIN_API_KEY"):
        monkeypatch.setenv(k,"")
    monkeypatch.setenv("DEVIN_CLI","false")
    monkeypatch.setenv("VIRALITY_ENV_PATH",str(tmp_path/"missing"))
    from lab import server
    for module in (server,media,decision,devin,oriane):
        monkeypatch.setattr(module,"STORE",tmp_path)
    monkeypatch.setattr(server,"MODE","off")
    with TestClient(server.app) as client:
        yield server,client


def test_local_studio(studio):
    _,c=studio
    assert c.get("/api/status").json()["devin_mode"]=="off"
    assert c.post("/api/demo",json={},headers={"origin":"https://example.org"}).status_code==403
    assert c.post("/api/simulations",json={"seed":42,"asset_id":"abc","population":100001}).status_code==422
    assert c.get("/.env").status_code==404
    assert c.get("/research/.env").status_code==404
    for f in ["report.pdf","model-card.md","cloud-comparison.json","live-study.json","results.json"]:
        assert c.get("/research/"+f).status_code==200


def test_demo_and_consent(studio):
    server,c=studio
    asset=c.post("/api/demo",json={}).json()
    assert asset['cached_features'] and asset['sample']
    discovery=asset["evidence"]["discovery"]
    assert discovery["status"]=="saved" and discovery["cached"]
    assert len(discovery["records"])>=10 and discovery["coverage"]["full"]>0
    assert len(asset["evidence"]["records"])==13
    assert asset['recommendations'][0]['time']==1.667
    assert set(asset['recommendations'][0]['evidence_ids'])<={r['id'] for r in asset['evidence']['records']}
    assert asset["sha256"]==hashlib.sha256(c.get(asset["url"]).content).hexdigest()
    job=server.allocate()
    server.write(job/"run.json",dict(asset_id=asset['id'],status="complete",seed=42,population=10000))
    assert c.post("/api/edits",json=dict(provider="devin",simulation_id=job.name)).status_code==403
    assert c.post("/api/edits",json=dict(provider="devin",consent=True,simulation_id=job.name)).status_code==503
    other=server.allocate()
    server.write(other/"asset.json",dict(parent_id=asset['id'],edit={'simulation_id':job.name}))
    assert c.post("/api/simulations",json=dict(asset_id=other.name,seed=43,population=10000)).status_code==409


def test_holdout_descriptions():
    b=benchmark.reference("Beverages",12,"both")
    assert b['n']==sum(b['histogram'])==57
    assert b["quartiles"][1]==pytest.approx(.0355691,abs=.000001)
    assert b["n"]==sum(benchmark.reference('Beverages',12,m)['n'] for m in ('2026-08','2026-10'))
    assert 'quartiles' not in benchmark.reference('Beverages',118,'2026-08')


def test_devin_return_path(tmp_path):
    root=media.ROOT/"data"/"demo"
    saved=json.loads((root/"cloud.json").read_text())
    def fake(request):
        if "/sessions/" in request.url.path:
            return httpx.Response(200,json={"status_enum":"blocked","structured_output":{
                k:"https://example.invalid/attachments/return-id/"+k for k in ("edited.mp4","manifest.json")}})
        if request.url.path.endswith("manifest.json"):
            return httpx.Response(200,json=saved['manifest'])
        assert request.url.path.endswith("/attachments/return-id/edited.mp4")
        return httpx.Response(200,content=(root/"cloud.mp4").read_bytes())
    with httpx.Client(transport=httpx.MockTransport(fake)) as c:
        devin._poll_legacy(c,tmp_path,'abcd',10,lambda **_:None)
    assert hashlib.sha256((tmp_path/'edited.mp4').read_bytes()).hexdigest()==saved['output_sha256']
    assert devin._validate(tmp_path,12)==saved['manifest']
    meta=saved['manifest']
    meta['segments'][0]['end']=1000
    (tmp_path/'manifest.json').write_text(json.dumps(meta))
    with pytest.raises(devin.DevinError):devin._validate(tmp_path,12)


def test_unexpected_attachment_host(tmp_path):
    def redirect(request):
        return httpx.Response(307,headers={'location':'https://example.org/video'})
    with httpx.Client(transport=httpx.MockTransport(redirect)) as client:
        with pytest.raises(devin.DevinError):
            devin._download(client,'https://api.devin.ai/v1',{'name':'edited.mp4','attachment_id':'abc'},tmp_path)
    assert not list(tmp_path.iterdir())


def test_paired_report_recomputes():
    root=media.ROOT/"data"/"demo"
    a,b=json.loads((media.ROOT/"research"/"inputs.json").read_text())
    b["features"]=json.loads((root/"cloud"/"features.json").read_text())["features"]
    b["parent_id"]=a["id"]
    expected=json.loads((media.ROOT/"research"/"cloud-comparison.json").read_text())
    d=decision.decide(a,b,{"population":10000,"seed":42})
    assert d==expected


def test_immutable_references_and_plan(studio,monkeypatch):
    server,c=studio
    a=c.post("/api/demo",json={}).json()
    rich=a['evidence']['discovery']
    url='/api/assets/'+a['id']+'/references'
    assert c.post(url,json={'mode':'refresh','consent':False}).status_code==403
    assert c.post(url,json={'mode':'refresh','consent':'yes'}).status_code==422
    assert c.post(url,json={'mode':'refresh','consent':True}).status_code==503
    assert c.post(url,json={'mode':'select','ids':['invalid']}).status_code==422
    assert c.post(url,json={'mode':'select','ids':[]}).status_code==422
    b=c.post(url,json={'mode':'saved'}).json()
    assert b['id']!=a['id'] and b['evidence']['records']==rich['records']
    assert b['prior']['reference_count']>=5
    assert b['features']['keyframes'][0]['url']!=a['features']['keyframes'][0]['url']
    assert c.get(b['features']['keyframes'][0]['url']).status_code==200
    pick=[r['id'] for r in rich['records'][:2]]
    chosen=c.post(url,json={'mode':'select','ids':pick}).json()
    assert chosen['prior']['reference_count']==0 and chosen['evidence']['benchmark']['count']==2
    assert [r['id'] for r in chosen['evidence']['records'] if r['matched_topic']]==pick
    data=c.get('/api/assets/'+chosen['id']+'/sources.json').json()
    assert data['source_sha256']==a['sha256'] and data['prior']==chosen['prior']
    assert c.get('/api/assets/'+a['id']).json()==a
    monkeypatch.setattr(oriane,'configured',lambda: True)
    monkeypatch.setattr(server.live,'fetch',lambda *args,**kw:{**rich,'status':'live','cached':False} if kw==dict(refresh=True,sample=True) else {})
    fresh=c.post(url,json={'mode':'refresh','consent':True}).json()
    assert fresh['evidence']['status']=='live' and fresh['sha256']==a['sha256']
    assert fresh['prior']['reference_ids']==b['prior']['reference_ids']
    job=server.allocate()
    run=dict(asset_id=b['id'],status="complete",seed=42,population=100)
    run['result']=next(it["result"] for it in server.simulate(b,42,100,emit_agents=False) if it["type"]=="complete")
    server.write(job/"run.json",run)
    plan=c.get('/api/simulations/'+job.name+'/plan').json()
    assert len(plan['segments']) and plan['duration']<=a['features']['duration']
    assert plan['reference_count']==b['prior']['reference_count'] and plan['sent_references']<=8


def test_returned_review_and_post_consent(studio,monkeypatch):
    server,c=studio
    a=c.post("/api/demo",json={}).json()
    assert c.get("/api/reviews/not-a-valid-id").status_code==404
    assert c.post("/api/outcomes",json=dict(a="a",b="b",consent=False)).status_code==403
    assert c.post("/api/outcomes",json=dict(a="a",b="b",consent=True)).status_code==422
    base,job,trial=[server.allocate() for _ in range(3)]
    server.write(base/"run.json",dict(asset_id=a["id"],status="complete",id=base.name))
    shutil.copyfile(server.STORE/a["id"]/"video.mp4",job/"video.mp4")
    server.write(job/"asset.json",dict(id=job.name,parent_id=a["id"],sha256=a["sha256"],
                  edit=dict(simulation_id=base.name),features=a["features"]))
    server.write(trial/"run.json",dict(asset_id=job.name,status="complete",id=trial.name))
    url="/api/reviews/"+trial.name
    assert c.get(url).status_code==409
    server.write(job/"decision-report.json",{})
    assert c.get(url).json()["hashes"]==[a["sha256"]]*2
    (job/"video.mp4").write_bytes(b"changed")
    assert c.get(url).status_code==409


def test_frame_permission_and_source(studio,monkeypatch):
    server,c=studio
    monkeypatch.setenv('ORIANE_ALLOW_FRAME_UPLOAD','false')
    a=c.post("/api/demo",json={}).json()
    url="/api/assets/"+a["id"]+"/visual"
    assert c.post(url,json={"index":1}).status_code==403
    assert c.post(url,json={"index":-2,"consent":True}).status_code==422
    monkeypatch.setattr(oriane,"configured",lambda:True)
    assert c.post(url,json={"index":29,"consent":True}).status_code==422
    frame=server.STORE/a["id"]/"frame-0.jpg"
    frame.write_bytes(b"\xff\xd8unexpected")
    assert c.post(url,json={"index":0,"consent":True}).status_code==422
    a["sample"]=False
    server.write(frame.parent/"asset.json",a)
    assert c.post(url,json={"index":1,"consent":True}).status_code==403
