"""No network. Verify URL handling, ID-based lookup order and missingness."""
import pytest
from lab import outcomes, oriane

A=("first", "7716910075796851990")
B=("second", "7717662131767741718")


def test_full_post_only():
    assert outcomes.parse_link("https://www.tiktok.com/@first/video/"+A[1]+"?x=1")==A
    for domain in ("www.tiktok.com@invalid.test","tiktok.com.evil.org","127.0.0.1","tiktok.com:8080"):
        with pytest.raises(ValueError): outcomes.parse_link("https://"+domain+"/@first/video/"+A[1])
    with pytest.raises(ValueError):outcomes.parse_link("https://www.tiktok.com/@first")
    with pytest.raises(ValueError):outcomes.pair(None,[A,A],0)


def test_comparison_order():
    class Mock:
        charged=4
        log=[{"retrieved_at":"2026-12-12","cached":False}]
        def run(self,req):
            assert req.limit==2 and req.projection=="basic"
            assert req.filters["filters"]["platformId"]["includes"]==[dict(platform="tiktok",platformId=x[1]) for x in [A,B]]
            return dict(rows=[dict(platform="tiktok",platform_id=id,creator=name,views=500,shares=5,
                                   likes=10,comments=None if name=="second" else 0) for name,id in [B,A]])
    x=outcomes.pair(Mock(),[A,B],21)
    assert not x["same_creator"]
    assert x["records"][0]["shares_per_view"]==.01 and x["records"][0]["interactions_per_view"]==.03
    assert x["records"][1]["interactions_per_view"] is None
    with pytest.raises(oriane.OrianeError):outcomes.pair(Mock(),[("wrong",A[1]),B],102)
