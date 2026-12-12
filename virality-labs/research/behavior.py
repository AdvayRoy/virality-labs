"""Build the self-contained science page and a four-page evidence brief offline."""
from pathlib import Path
import sys, json, hashlib, base64
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from lab.sensitivity import check_pair

def read(path):
    return json.loads((root/path).read_text())

def datasets():
    source,_=read('research/inputs.json')
    saved=read('data/demo/cloud/features.json')
    for name,asset in [('source',source),('cloud',saved)]:
        assert asset['sha256']==hashlib.sha256((root/f'data/demo/{name}.mp4').read_bytes()).hexdigest()
    edited={**source,**saved,'id':'cloud','parent_id':source['id'],'edit':{'simulation_id':'cloud-base'}}
    cloud=check_pair(source,edited,{'id':'cloud-base','population':10000,'seed':42,'status':'complete','asset_id':source['id']})
    report=read('research/cloud-comparison.json')
    assert cloud['cases'][0]['pairs']==report['pairs']
    assert len(read('research/stress/summary.json')['cases'])==17
    return dict(neuro=read('research/neuro/summary.json'),music=read('research/human/summary.json'),
            cloud=cloud,stress=read('research/stress/summary.json'),
            holdout=read('research/live-study.json')['overall'])

def build():
    research=root/'research'
    data=datasets()
    data['regions']=read('research/neuro/regions.json')
    serialized=json.dumps(data,allow_nan=False,ensure_ascii=False,separators=(',',':'))
    (research/'behavior.json').write_text(json.dumps(data,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
    doc=(research/'behavior.template.html').read_text().replace('DATA_HERE',serialized.replace('<','\\u003c'))
    doc=doc.replace('LOGO_HERE',(root/'web/public/mark.svg').read_text())
    for font in ['inter','mono']:
        doc=doc.replace(font.upper()+'_FONT',base64.b64encode((root/f'film/fonts/{font}.woff2').read_bytes()).decode())
    (research/'behavior.html').write_text(doc)
    with sync_playwright() as playwright:
        browser=playwright.chromium.launch(channel='chrome')
        page=browser.new_page()
        errors=[]
        page.on('pageerror',lambda e: errors.append(str(e)))
        page.goto((research/'behavior.html').as_uri())
        page.evaluate('document.fonts.ready')
        assert page.locator('#plot circle').count()==32 and not errors,errors
        page.emulate_media(media='print')
        print('Page content heights',page.locator('.sheet').evaluate_all('(els)=>els.map(e=>e.scrollHeight)'))
        assert page.evaluate("Array.from(document.querySelectorAll('.sheet')).every(el => el.querySelector('.ref').getBoundingClientRect().bottom + 8 < el.querySelector('.folio').getBoundingClientRect().top)"), 'Reference text overlaps print footer'
        page.pdf(path=research/'behavior.pdf',format='A4',prefer_css_page_size=True,print_background=True,tagged=True)
        browser.close()
if __name__=='__main__':
    build()
