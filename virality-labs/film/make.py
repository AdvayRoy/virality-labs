"""Deterministic Virality Labs product film from the captured product, no external media."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from check import captures
from renderer import HERE, frame, render, stage
from score import track

def main():
    parser=ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=HERE.parent/"deliverables")
    parser.add_argument("--only",choices=("all","landscape","vertical","poster","proof"),default="all")
    opts=parser.parse_args()
    out=opts.out.resolve()
    out.mkdir(parents=True,exist_ok=True)
    captures()
    if opts.only in ("poster","proof","all"):
        with stage("launch.html?poster",1920,1080) as page:
            (out/"Poster.jpg").write_bytes(frame(page,0))
    with TemporaryDirectory(dir=out) as tmp:
        for mode,seconds,w,h,title in (("landscape",44,1920,1080,"Virality-Labs.mp4"),
                                       ("vertical",14,1080,1920,"Virality-Labs-Vertical.mp4")):
            if opts.only not in ("all","proof",mode): continue
            source="launch.html?"+mode
            if opts.only=="proof":
                with stage(source,w,h) as page:
                    for i,t in enumerate(page.evaluate("window.beats")):
                        (out/(mode+"-%02d.jpg"%i)).write_bytes(frame(page,t))
            else:
                audio=Path(tmp)/(mode+".wav")
                track(audio,seconds,social=mode=="vertical")
                pending=Path(tmp)/title
                render(source,w,h,seconds,30,audio,pending)
                pending.replace(out/title)

if __name__=="__main__":
    main()
