"""Static checks for the portable client export. No network or browser required."""
import base64
import hashlib
import html
import re

from lab import decision


def test_secure_review(tmp_path,monkeypatch):
    monkeypatch.setattr(decision,"STORE",tmp_path)
    payload=b"video"*23000
    for key in ("first","second"):
        (tmp_path/key).mkdir()
        (tmp_path/key/"video.mp4").write_bytes(payload)
    attack='"></span><script>alert("oops")</script>{{video_a}}'
    reference=dict(creator=attack,platform="tiktok",views=320,likes=11,shares=2,
                   url="https://www.tiktok.com/@real/video/12345",published_at="2026-02-04")
    rows=[reference,dict(reference,url="https://app.devin.ai/sessions/private"),
          dict(reference,url="https://www.tiktok.com@bad.test/video"),dict(reference,url="javascript:alert(2)")]
    a=dict(name=attack,id="first",features=dict(duration=1.0),evidence=dict(status="live",records=rows))
    b=dict(a,id="second",edit=dict(summary=attack))
    d=dict(title="Test both cuts",detail="Two pairs",metric="share rate",objective="shares",original=.02,
           revised=.02,delta_pp=0,seeds=2,population=200,interval_pp=[-.01,.01],pairs=[[6,.02,.01],[7,.02,.03]])
    result="".join(x.decode() if isinstance(x,bytes) else x for x in decision.document(a,b,d))
    assert result.count("<script>")==1 and html.escape(attack) in result
    assert result.count('href="https://')==1 and reference["url"] in result
    assert "2026-02-04" in result and "320 views" in result
    assert "bad.test" not in result and "app.devin.ai" not in result and "javascript:alert" not in result
    script=result.split("<script>")[1].split("</script>")[0]
    assert "sha256-"+base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() in result
    streams=re.findall(r'src="data:video/mp4;base64,([^"]+)"',result)
    assert len(streams)==2 and all(base64.b64decode(s,validate=True)==payload for s in streams)
