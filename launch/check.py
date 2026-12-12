"""Verify the final mux, decoded frames, sound, and evidence files."""
from pathlib import Path
import sys, json, subprocess, hashlib, re

def check(src):
 here = Path(__file__).resolve().parent / 'capture'
 for k,record in json.loads((here/'shots.json').read_text()).items():
  assert hashlib.sha256((here/(k+'.jpg')).read_bytes()).hexdigest()==record['sha256'],k
 trial=json.loads((here/'trial.json').read_text())
 assert trial['result']['ticks']==24 and trial['population']==10000
 cases=json.loads((here/'edit.json').read_text())['results']['cases']
 for key,delta in [('baseline',.43),('reverse_opening',-.33)]:
  pairs=next(v for v in cases if v['id']==key)['target']['pairs']
  assert [p[0] for p in pairs]==list(range(47,72))
  assert round(100*sum(b-a for _,a,b in pairs)/len(pairs),2)==delta
 study=json.loads((here/'study.json').read_text())
 assert len(study['observed'])==32
 for kind,pp in [('behavior',9.73),('brain',12.02),('combined',9.71)]:
  model=study['models'][kind]
  rms=(sum((a-b)**2 for a,b in zip(study['observed'],model['predictions'],strict=True))/32)**.5
  assert round(100*rms,2)==model['rmse_pp']==pp
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',src]))
 v=next(s for s in info['streams'] if s['codec_type']=='video')
 a=next(s for s in info['streams'] if s['codec_type']=='audio')
 assert (v['width'],v['height'],v['codec_name'],int(v['nb_frames']))==(1920,1080,'h264',1740)
 assert (a['channels'],a['codec_name'],a['sample_rate'])==(2,'aac','48000')
 assert abs(float(info['format']['duration'])-58)<.08
 output=subprocess.run(['ffmpeg','-nostdin','-xerror','-i',src,'-af','volumedetect','-vf','blackdetect=d=0.36:pix_th=0.055','-f','null','-'],capture_output=True,text=True,check=True).stderr
 assert 'black_start:' not in output,output[-1000:]
 peak=float(re.search(r'max_volume: ([-.\d]+) dB',output)[1])
 mean=float(re.search(r'mean_volume: ([-.\d]+) dB',output)[1])
 assert -40<mean<-4 and -24<peak<=0
 print('Verified traces, paired data, 1740 frames, 1080p, 58 s, stereo AAC, mean',mean,'dB, peak',peak,'dB')
if __name__=='__main__':check(sys.argv[1])
