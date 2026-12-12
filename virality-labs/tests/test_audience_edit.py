"""Only the selected exposure rate determines the alternative sent to the editor."""
import pytest
from lab import audience_edit as edit

ASSET={"features":{"duration":8.}}
def sample():
    def window(start, watch, shares):
        return dict(start=start,rates=[{"watch":[.5,.5],"shares":shares},{"watch":watch,"shares":shares}])
    return dict(candidates=[window(0,[.6,.6],[.02,.02]),window(1,[.7,.65],[.01,.01]),window(4,[.55,.55],[.04,.02])],
                seed=42,seeds=2,population=10000)

def test_audience_and_goal():
    a=edit.plan(ASSET,sample(),1,"watch")
    assert a["target"]["selected"]["wins"]==2
    assert a["target"]["selected"]["delta_pp"]==pytest.approx(7.5)
    assert [(r["start"],r["end"]) for r in a["segments"]]==[(1,3),(0,1),(3,8)]
    b=edit.plan(ASSET,sample(),1,"shares")
    assert b["target"]["selected"]["start"]==4
    assert b["target"]["selected"]["wins"]==1
    assert b["duration"]==8

def test_no_forced_win():
    assert edit.plan(ASSET,sample(),0,"watch")["target"]["selected"]["delta_pp"]==0
    report=sample()
    report["candidates"][0]["rates"][1]["watch"]=[.9,.9]
    assert edit.plan(ASSET,report,1,"watch")["target"]["selected"]["delta_pp"]<0

@pytest.mark.parametrize("audience,goal",[(-1,"shares"),(True,"watch"),(9,"engagement"),(1,"invented")])
def test_invalid_target(audience,goal):
    with pytest.raises(ValueError):edit.plan(ASSET,sample(),audience,goal)

def test_reject_missing_audience():
    with pytest.raises(edit.media.MediaError):edit._rate({"exposures":0},"watch")
