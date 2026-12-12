"""Scrub the local studio's own movie at fixed intervals."""
from pathlib import Path
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
 b=pw.chromium.launch(channel='chrome',args=['--mute-audio'])
 p=b.new_page(viewport=dict(width=1600,height=900))
 p.goto('http://127.0.0.1:8766/#film',wait_until='domcontentloaded')
 p.get_by_test_id('target-devin').wait_for()
 p.wait_for_function("document.querySelector('.cr-stage video')?.readyState>=2")
 for i in range(32):
  p.get_by_role("button",name='Go to sequence time',exact=True).click()
  p.get_by_label('Go to seconds').fill(str(round(1.75+i*.25,3)))
  p.keyboard.press('Enter')
  p.mouse.move(3,2)
  p.wait_for_function("!document.querySelector('.cr-stage video').seeking")
  p.wait_for_timeout(45)
  p.screenshot(path=Path(__file__).parent/'capture'/('scrub-%02d.jpg'%i),type='jpeg',quality=92)
 print("32 editor positions captured")
 b.close()
