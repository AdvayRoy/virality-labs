"""Capture the prepared 8766 studio without sending anything to a provider."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import json
base='http://127.0.0.1:8766/'
d=Path(__file__).resolve().parent/'capture'
d.mkdir(exist_ok=True)
with sync_playwright() as pw:
 b=pw.chromium.launch(channel="chrome",args=['--mute-audio','--enable-unsafe-swiftshader'])
 def visit(path):
  p=b.new_page(viewport={'width':1600,'height':900},device_scale_factor=1.5)
  p.set_default_timeout(18000)
  p.goto(base+path,wait_until='domcontentloaded')
  return p
 def shot(n,loc=None,delay=380):
  p.evaluate('document.fonts.ready');p.mouse.move(2,1);p.wait_for_timeout(delay)
  (loc or p).screenshot(path=d/(n+'.jpg'),type="jpeg",quality=96)
  print(n,flush=True)
 def test(s):return p.get_by_test_id(s)
 p=visit('#home')
 p.locator('.orb-reach b').wait_for()
 shot('home',delay=1050)
 test('atlas').first.click()
 p.locator('.at-bars').wait_for()
 shot('library',test('atlas-dialog'))
 atlas=p.request.get(base+'api/atlas').json()
 assert atlas['points']==sum(len(row['metrics']) for row in atlas['rows'])
 (d/'library.json').write_text(json.dumps({k:atlas[k] for k in ('points','posts','fields')}))
 p.close()
 p=visit('science#regions');p.locator('#resids button').first.wait_for()
 shot('science',delay=850)
 p.locator('#neuro-out button').nth(1).click();shot('frequency')
 p.close()
 p=visit('#devin');test('target-holdout').wait_for()
 shot('compare')
 test('target-holdout').scroll_into_view_if_needed()
 shot('default')
 test('stress-reverse_opening').click();shot('reverse')
 p.close()
 p=visit('#film');test('target-devin').wait_for()
 shot('editor',delay=650)
 p.get_by_role('button',name='Model',exact=True).click();shot('inspector')
 p.get_by_role('button',name='Assistant',exact=True).click()
 test('target-devin').click()
 test('approve-devin').wait_for(timeout=85000)
 shot('propose')
 p.get_by_role('button',name='Apply locally').click()
 shot('recut',delay=550)
 b.close()
