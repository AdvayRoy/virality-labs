"""Optional fresh captures from the running release. No credentials or paid paths.
A new local reference trial is created. Product screenshots use Oriane covers only.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument("--origin",default="http://127.0.0.1:8766")
parser.add_argument("--part",choices=("all","home","trial","science"),default="all")
parser.add_argument("--out",type=Path,default=ROOT/"capture")
args=parser.parse_args()
origin=args.origin.rstrip("/")
assert re.fullmatch("http://127[.]0[.]0[.]1:[0-9]+",origin), "Only a local release is supported."
out=args.out
out.mkdir(parents=True,exist_ok=True)
manifest=out/"shots.json"
shots=json.loads(manifest.read_text()) if manifest.exists() else {}

with sync_playwright() as pw:
    browser=pw.chromium.launch(channel="chrome",headless=True,args=["--disable-background-timer-throttling"])
    page=browser.new_page(viewport={"width":1600,"height":900},device_scale_factor=2,service_workers="block")
    page.set_default_timeout(25000)
    errors=[]
    unsafe=[]
    def gate(route):
        req=route.request
        loc=urlsplit(req.url)
        if req.url.startswith(origin+"/"):
            if req.method=="GET" and not loc.path.endswith((".mov",".mp4",".webm")):
                return route.continue_()
            if req.method=="POST" and loc.path in {"/api/reference/example-0","/api/simulations"}:
                return route.continue_()
            unsafe.append(loc.path)
        elif (req.resource_type=="image" and loc.scheme=="https" and
              loc.hostname in ("social-catalog-static.oriane.xyz","oriane-contents.s3.us-east-1.amazonaws.com")
              and "thumbnail" in loc.path and req.method=="GET"):
            return route.continue_()
        route.abort()
    page.route("**/*",gate)
    page.on("pageerror",lambda e:errors.append(str(e)))
    def test(name):return page.get_by_test_id(name)
    def button(name):return page.get_by_role("button",name=name,exact=True)
    def settle(delay=260):
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(delay)
    def still(selector):
        page.wait_for_function("q=>document.querySelector(q)?.naturalWidth>0",arg=selector)
    def shot(name,locator=None,delay=180,quality=98,rect=None):
        if delay:settle(delay)
        target=page if locator is None else locator
        if page.locator("iframe:visible,video:visible").count():
            raise RuntimeError("Clip playback is outside the capture scope.")
        options={"clip":rect} if rect is not None else {}
        payload=target.screenshot(path=str(out/(name+".jpg")),type="jpeg",quality=quality,**options)
        shots[name]=dict(sha256=sha256(payload).hexdigest(),route=urlsplit(page.url).path)
        if not name.startswith(("hero-","tick-")):print(name,flush=True)
    def save():
        manifest.write_text(json.dumps(shots,indent=2,sort_keys=True)+"\n")
    def home():
        page.goto(origin+"/")
        test("demo").wait_for()
        still(".orb-phone img")
        page.locator(".orb-share b").wait_for()
        assert "@geenahunt" in page.locator(".orb-phone").inner_text().lower()
        assert "SOL" not in page.locator(".cover").inner_text()
        page.mouse.move(6,5)
        settle(1200)
        shot("home")
        rect=page.locator(".orbit").bounding_box()
        (out/"orbit.json").write_text(json.dumps(rect))
        # Real browser animation. Select the frame cadence during composition.
        for i in range(48):
            shot("hero-%02d"%i,delay=0,quality=95,rect=rect)
        save()
        test("atlas").first.click()
        page.locator(".at-bars").wait_for()
        shot("library",test("atlas-dialog"))
        page.get_by_label("All sources").select_option("Study")
        shot("study",test("atlas-dialog"))
        page.get_by_role("button",name="How we count").click()
        shot("count",test("atlas-dialog"))
        atlas=page.request.get(origin+"/api/atlas").json()
        assert atlas["points"]==sum(len(row["metrics"]) for row in atlas["rows"])
        (out/"library.json").write_text(json.dumps({k:atlas[k] for k in ("points","posts","fields")},indent=2))
        save()
    def trial():
        page.goto(origin+"/?launch#home")
        test("demo").click()
        test("simulate").wait_for()
        still(".rd-screen img")
        assert "@geenahunt" in page.locator(".refdesk").inner_text().lower()
        page.mouse.move(4,5)
        shot("reference",delay=650)
        shot("post",page.locator(".refdesk .panel"))
        button("Timeline").click()
        shot("timeline",page.locator(".refdesk .panel"))
        button("Model").click()
        shot("model",page.locator(".refdesk .panel"))
        button("Creative brief").click()
        test("surprise-dialog").wait_for()
        if button("View cover").count():button("View cover").click()
        still(".sp-player img")
        button("Reference").click()
        shot("brief-source",test("surprise-dialog"))
        test("edit-reference-brief").click()
        shot("brief",test("surprise-dialog"))
        button("Close post").click()
        save()
        assert page.locator("#rd-size").input_value()=="10000"
        with page.expect_response(lambda r:r.request.method=="POST" and r.url.endswith("/api/simulations")) as response:
            test("simulate").click()
        sid=response.value.json()["id"]
        test("network").wait_for()
        still(".origin img")
        test("results").wait_for(timeout=50000)
        shot("results",delay=420)
        run=page.request.get(origin+"/api/simulations/"+sid).json()
        asset=page.request.get(origin+"/api/assets/"+run["asset_id"]).json()
        assert run["status"]=="complete" and run["seed"]==42 and run["population"]==10000
        assert asset["reference_only"] and asset["reference_trial"]["creator"]=="geenahunt"
        result=run["result"]
        log=dict(record=asset["reference_trial"],seed=run["seed"],population=run["population"],
                 result={k:result[k] for k in ("reached","exposures","watches","skips","shares","social","ticks","population_hash")})
        events=page.request.get(origin+"/api/simulations/"+sid+"/events").text()
        packets=[json.loads(row[6:]) for row in events.splitlines() if row.startswith("data: ")]
        assert len(packets)==26 and len(packets[0]["agents"])==run["population"]
        assert packets[-1]["result"]==result
        log["steps"]=[m["stats"] for m in packets[1:-1]]
        scrub=page.get_by_label("Simulation tick",exact=True)
        for i in range(1,25):
            scrub.fill(str(i))
            page.wait_for_function("(n)=>+document.querySelector('.tick-scrub').value===n",arg=i)
            settle(100)
            shot("tick-%02d"%i,page.locator(".world"),delay=0,quality=95)
        save()
        for key,title in [("skip","Explain a skip"),("share","Trace a share")]:
            button(title).click()
            panel=test("viewer-audit")
            panel.locator(".au-draw").first.wait_for()
            link=panel.locator(".au-log").filter(has_text=key).first
            link.click()
            panel.evaluate("el=>el.scrollTo(0,0)")
            page.mouse.move(4,6)
            shot(key+"-detail",panel,delay=350)
            shot(key+"-map",page.locator(".world"))
            vid=int(re.search(r"#(\d+)",panel.inner_text()).group(1))
            selected=int(panel.locator(".au-tick select").input_value())
            audit=page.request.get(origin+f"/api/simulations/{sid}/viewer/{vid}").json()
            row=audit["ticks"][selected-1]
            assert row["action"]==key
            log[key]=dict(id=vid,tick=selected,segment=audit["segment"],p_watch=row["p_watch"],
                          attention_draw=row["attention_draw"],source=row["source"])
            button("Close inspection").click()
        test("trace").click()
        shot("trace",page.locator(".simulation .panel"))
        (out/"trial.json").write_text(json.dumps(log,indent=2))
        save()
        print("Verified trial",log["result"],log["skip"],log["share"],flush=True)
    def science():
        page.goto(origin+"/science")
        page.locator("#plot circle").first.wait_for(state="attached")
        settle(500)
        assert "32 YouTube videos" in page.locator(".lede").first.inner_text()
        shot("science")
        shot("chart",page.locator(".plotbox").first)
        page.locator('#target button[data-key="frequency"]').click()
        page.locator('#predictor button[data-key="brain"]').click()
        shot("chart-views",page.locator(".plotbox").first,delay=500)
        page.locator("#field").evaluate("e=>e.scrollIntoView({behavior:'instant'})")
        page.mouse.move(3,3)
        shot("field",delay=600)
        save()
    try:
        for part,fn in [("home",home),("trial",trial),("science",science)]:
            if args.part in (part,"all"):fn()
        if errors or unsafe:raise RuntimeError((errors,unsafe))
    except Exception:
        print("Active route",page.url,"controls:",page.locator("button").all_inner_texts()[:24],flush=True)
        raise
    finally:browser.close()
