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
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams','-show_format','-of','json',src]))
 v=next(s for s in info['streams'] if s['codec_type']=='video')
 a=next(s for s in info['streams'] if s['codec_type']=='audio')
 assert (v['width'],v['height'],v['codec_name'],int(v['nb_frames']))==(1920,1080,'h264',1500)
 assert (a['channels'],a['codec_name'],a['sample_rate'])==(2,'aac','48000')
 assert abs(float(info['format']['duration'])-50)<.08
 output=subprocess.run(['ffmpeg','-nostdin','-xerror','-i',src,'-af','volumedetect','-vf','blackdetect=d=0.36:pix_th=0.055','-f','null','-'],capture_output=True,text=True,check=True).stderr
 assert 'black_start:' not in output,output[-1000:]
 peak=float(re.search(r'max_volume: ([-.\d]+) dB',output)[1])
 mean=float(re.search(r'mean_volume: ([-.\d]+) dB',output)[1])
 assert -40<mean<-4 and -24<peak<=0
 print('Verified traces, paired data, 1500 frames, 1080p, 50 s, stereo AAC, mean',mean,'dB, peak',peak,'dB')
if __name__=='__main__':check(sys.argv[1])
