"""Render the 58-second release master from real, saved studio frames."""
import argparse, concurrent.futures as cf, subprocess as sp, tempfile, json, os
from pathlib import Path
from renderer import HERE, stage, frame
from score import track
FPS=30
def run(*args):
 sp.run(['ffmpeg','-nostdin','-loglevel','error','-y',*map(str,args)],check=True)
def prepare():
 d=HERE/'capture'
 trial=json.loads((d/'trial.json').read_text())
 assert trial['population']==10000 and len(trial['steps'])==24
 assert trial['steps'][-1]['reached']==trial['result']['reached']
 assert len(list(d.glob('scrub-*.jpg')))==32
 for side,file in [('left','studio.mp4'),('right','Virality-Labs-Edit.mp4')]:
  path=HERE.parent/'site'/file
  run('-threads',2,'-i',path,'-an','-vf','fps=30','-frames:v','120','-start_number',0,'-q:v',2,d/(side+'-%02d.jpg'))
def chunk(spec):
 for attempt in range(3):
  try:
   return render_part(spec)
  except Exception as exc:
   if attempt==2:raise
   print("Retrying segment",spec[0],str(exc)[:120],flush=True)

def render_part(spec):
 start,end,output=spec
 with stage('launch.html',1920,1080) as page:
  args=['ffmpeg','-v','error','-y','-filter_threads','1','-threads','1','-framerate','30','-f','image2pipe','-vcodec','mjpeg','-i','-','-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p','-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-c:v','libx264','-preset','veryfast','-threads','2','-crf','16','-an',str(output)]
  proc=sp.Popen(args,stdin=sp.PIPE)
  try:
   for i in range(start*FPS,end*FPS):
    proc.stdin.write(frame(page,i/FPS))
    if i%120==0:print('Frame',i,'of 1740',flush=True)
  finally:
   proc.stdin.close()
   if proc.wait(): raise RuntimeError('Encoding failed')
def main():
 parser=argparse.ArgumentParser()
 parser.add_argument('--out',type=Path,default=HERE.parent)
 parser.add_argument('--proof',action='store_true')
 parser.add_argument('--workers',type=int,default=2)
 opt=parser.parse_args()
 out=opt.out.resolve();out.mkdir(parents=True,exist_ok=True)
 prepare()
 with stage('launch.html?poster',1920,1080) as page:
  (out/'Launch-Poster.jpg').write_bytes(frame(page,0))
 if opt.proof:
  with stage('launch.html',1920,1080) as page:
   for j,t in enumerate([.6,1.4,2.6,4.8,6.9,9.8,11.7,13.5,15.7,18.9,21,23.6,25.5,27.6,29.9,31.8,33.1,35.1,37.9,39.8,42.3,44.8,47.7,50.4,53,56.5]):
    (out/('frame-%02d.jpg'%j)).write_bytes(frame(page,t))
  return
 with tempfile.TemporaryDirectory(dir=out) as temp:
  d=Path(temp);audio=d/'score.wav'
  sections=[0,8,14,20,26,33,40,46,52,58]
  parts=[(a,b,d/('segment%d.mp4'%a)) for a,b in zip(sections,sections[1:])]
  with cf.ThreadPoolExecutor(max_workers=opt.workers) as pool:
   jobs=[pool.submit(chunk,spec) for spec in parts]
   track(audio,58)
   for job in jobs:job.result()
  index=d/'parts.txt'
  index.write_text(''.join("file '"+s[2].name+"'\n" for s in parts))
  run('-f','concat','-safe',0,'-i',index,'-i',audio,'-c:v','copy','-c:a','aac','-b:a','224k','-metadata','title=Virality Labs | Test the opening','-movflags','+faststart',d/'launch.mp4')
  os.replace(d/'launch.mp4',out/'Virality-Labs-Launch.mp4')
if __name__=='__main__':main()
