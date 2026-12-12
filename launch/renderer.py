"""Seek a deterministic HTML composition, stream frames directly into FFmpeg."""
import base64
import contextlib
import functools
import http.server
from pathlib import Path
import subprocess
import threading

from playwright.sync_api import sync_playwright

HERE=Path(__file__).resolve().parent


class CaptureServer(http.server.ThreadingHTTPServer):
    request_queue_size=128

class Silent(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args):
        pass


@contextlib.contextmanager
def stage(html,w,h):
    handler=functools.partial(Silent,directory=str(HERE))
    with CaptureServer(('127.0.0.1',0),handler) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        browser=pw.chromium.launch(channel='chrome',headless=True,args=['--enable-unsafe-swiftshader','--disable-background-timer-throttling'])
        page=browser.new_page(viewport={'width':w,'height':h})
        page.on("requestfailed",lambda r:print("Request failed",r.url,r.failure,flush=True))
        page.on('pageerror',lambda error:print('ERROR',error,flush=True))
        page.goto(f'http://127.0.0.1:{server.server_port}/{html}',timeout=120000)
        page.wait_for_function('typeof window.draw === "function"',timeout=12500)
        page.evaluate('document.fonts.ready')
        try:
            yield page
        finally:
            browser.close()
            server.shutdown()


def frame(page,t):
    encoded=page.evaluate('''async (t)=>{const c=await window.draw(t); return c.toDataURL('image/jpeg',.948).split(',')[1]}''',t)
    return base64.b64decode(encoded)


def render(html,w,h,seconds,fps,audio,target):
    with stage(html,w,h) as page:
        proc=subprocess.Popen(['ffmpeg','-v','error','-y','-filter_threads','1','-threads','1','-framerate',str(fps),'-f','image2pipe','-vcodec','mjpeg',
            '-i','-','-i',str(audio),'-vf','scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p',
            '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
            '-c:v','libx264','-preset','veryfast','-threads','2','-crf','15','-c:a','aac','-b:a','224k',
            '-movflags','+faststart','-shortest',str(target)],stdin=subprocess.PIPE)
        try:
            for i in range(round(seconds*fps)):
                proc.stdin.write(frame(page,i/fps))
                if i%60==0: print(i,round(seconds*fps),flush=True)
        finally:
            proc.stdin.close()
            if proc.wait(): raise RuntimeError('FFmpeg render failed')
