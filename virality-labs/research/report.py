"""Build research links, original charts and a print-ready paper from measured runs."""
import csv,json,html,hashlib
from pathlib import Path
from playwright.sync_api import sync_playwright
R=Path(__file__).resolve().parent
def read(f):return json.loads((R/f).read_text())
def save(f,v):(R/f).write_text(json.dumps(v,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
e=read('empirical.json')
p=read('paired.json')
live=read('live-study.json')
for path,digest in live['settings']['sha256'].items():
    assert hashlib.sha256((R.parent/path).read_bytes()).hexdigest()==digest, path
(R/'study-manifest.json').write_bytes((R.parent/'data/oriane_study_manifest.json').read_bytes())
hold=live['overall']
err=hold['mae_pp']
gap=hold['simulation_vs_prior']
assert hold['n']==394 and hold['creators']==377 and live['audit']['train']==371
a,b=read('inputs.json')
m=read('manifest.json')
assert e['predictions_sha256']==hashlib.sha256((R/'predictions.csv').read_bytes()).hexdigest()
assert e['audit']['panel_sha256']==hashlib.sha256((R.parent/'data/oriane.json').read_bytes()).hexdigest()
assert e['primary']=='Energy drinks' and e['creator'][e['primary']]['n']==18
small,large=p['replay']
w=p['paired']['watch_rate']
sh=p['paired']['shares']
mae=e['creator']['Energy drinks']['mae_pp']
sensitivity=p['sensitivity']
data=e['experiments']+[
dict(id='E06',title='Reproducibility',status='Measured',detail=f"Both trace hashes repeated exactly. At seed 42, 10,000 agents generated {small[0]['exposures']:,} exposures and 100,000 generated {large[0]['exposures']:,}."),
dict(id='E07',title='Sensitivity',status='Simulated',detail=f"Changing the sharing multiplier from 0.5 to 1.5 moved average shares from {sensitivity[3]['means']['shares']:.1f} to {sensitivity[5]['means']['shares']:.1f}. These assumptions materially change the result."),
dict(id='E08',title='Matched edit',status='Simulated',detail=f"Across 30 matched seeds the watch rate moved from {w['original']:.1%} to {w['edited']:.1%}. The unit is a simulated impression. No audience was observed."),
dict(id='E09',title='Publishing test',status='Proposed',detail="Randomize cuts across non-overlapping viewer groups, fix delivery budgets and measure seven-day shares per 1,000 impressions. No videos were published.")]
data[0]['detail']+=' A separate REST panel retained 794 unique posts by 738 handles.'
data[2]['detail']+=' A second test trained on 371 August posts, excluding every handle in the 394-post October test.'
data[3]['detail']+=' In the second test, duration reduced ridge error by 0.15 points. Extra caption statistics did not clearly improve it.'
data[4]['detail']+=f" On October posts, simulation increased error versus the prior by {gap['delta_pp']:.3f} points (95% paired interval +{gap['ci95_pp'][0]:.3f} to +{gap['ci95_pp'][1]:.3f})."
save('results.json',dict(summary=f"Two Oriane studies. On 394 later posts, a topic median had lower average error ({err['topic_median']:.2f} points) than simulation ({err['simulation']:.2f}). Use the trials to select an edit for a real test.",experiments=data,empirical=e,paired=p,follow_up={k:live[k] for k in ('settings','audit','overall','by_topic')}))
save('config.json',dict(follow_up=live['settings'],held_out=e['config'],paired_seeds=p['seeds'],paired_size=p['population'],replay_sizes=[10000,100000],perturbations=[(s['knob'],s['scale']) for s in sensitivity],perturbation_seeds=p['seeds'][:10],edit=p['session']))
def bars(labels,values,hi):
    content=''
    for i,(label,x) in enumerate(zip(labels,values)):
        y=30+51*i
        content+=f'<text x="0" y="{y}" font-size="16">{label}</text><rect x="175" y="{y-15}" width="390" height="15" fill="#e7e6de"/><rect x="175" y="{y-15}" width="{390*x/hi:.2f}" height="15" fill="{["#888b86","#141617","#888b86","#ff6033"][i]}"/><text x="648" y="{y}" font-size="17" text-anchor="end">{x:.2f}</text>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 650 {len(labels)*51}" font-family="Arial" fill="#171717">{content}</svg>'
fig1=bars(['Report median','Platform median','Contextual prior','Simulation'],[mae[k] for k in ('report_median','platform_median','prior','simulation')],8)
(R/'holdout.svg').write_text(fig1)
pairs=list(csv.DictReader((R/'paired.csv').open()))
xs=[float(r['watch_rate'])*100 for r in pairs]
changes=[xs[i+1]-xs[i] for i in range(0,60,2)]
assert max(changes)<5 and min(changes)>0
grid=''.join(f'<path d="M40 {y}H650" stroke="#d5d7d2"/><text x="3" y="{y+5}">{v}</text>' for v,y in [(0,195),(2,125),(4,55)])
stems=''.join(f'<rect x="{44+20*i}" y="{195-x*35}" width="13" height="{x*35}" fill="#ff6033"/>' for i,x in enumerate(changes))
fig2=f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 660 230" font-size="14" font-family="Arial" fill="#171717">{grid}{stems}<text x="42" y="220">Seed 42</text><text x="640" text-anchor="end" y="220">Seed 71</text></svg>'
(R/'paired.svg').write_text(fig2)
def table(headers,rows):
    def row(xs,t):return '<tr>'+''.join(f'<{t}>{x}</{t}>' for x in xs)+'</tr>'
    return '<table>'+row(headers,'th')+''.join(row(r,'td') for r in rows)+'</table>'
def para(title,text):return f'<h3>{title}</h3><p>{text}</p>'
def page(tag,title,lead,body):
    i=len(pages)+1
    pages.append(f'''<section><header><b><img src="../web/public/mark.svg"> VIRALITY LABS</b><span>RESEARCH &nbsp; / &nbsp; {tag}</span></header>
    <h1>{title}</h1><p class="lead">{lead}</p>{body}
    <footer><span>NEURASCOPE &nbsp; / &nbsp; 01 &nbsp; · &nbsp; DECEMBER 2026</span><span>{i:02d} &nbsp; / &nbsp; 07</span></footer></section>''')
pages=[]
page('ABSTRACT','NEURASCOPE','Behavioral modeling and agent-based simulation for short-form video editing.',
    '<div class="statement">Can a simulated audience tell a creator where to cut?</div>'+
    para('Abstract','We evaluated a contextual estimator and a diffusion model on selected Oriane reports, then compared two cuts of an original product video. For 18 beverage posts, a simple same-platform median gave the lowest average error. In a second test on 394 later posts from unseen handles, a topic median also beat simulation. No predictive advantage was demonstrated.')+
    para('Introduction','An editor can change a first frame, a pause or a reveal. A platform changes who receives the video. To separate those influences inside a model, we replayed two cuts against identical agents, graph edges and random draws. The resulting differences describe the model under intervention. Real viewers may respond differently.')+
    f'<div class="call">Across 30 seeds, the shorter cut changed the simulated watch rate by <b>{w["delta"]*100:+.2f} percentage points</b>. This is one creative pair. There was no publishing test.</div>'+
    '<p class="caption">Virality Labs &nbsp; / &nbsp; Technical report 01 &nbsp; / &nbsp; 12 December 2026</p>')
rows=[(k,v['n'],v['creators'],v['empirical_n']) for k,v in e['creator'].items()]
page('DATA &amp; METHOD','From reports to a test','E01 · 137 distinct posts from 104 handles across five public Oriane reports.',
     para('Acquisition and integrity','We extracted 151 references, collapsed 12 redundant rows and excluded two conflicting IDs. Only 118 posts have a reported engagement rate. The 19 fragrance examples lack this label. Exact publication dates are available for 63 beauty posts. This first panel uses published examples. Page 6 tests a separate authenticated search sample.')+
     table(['Labeled report','Posts','Handles','Empirical fits¹'],rows)+
     '<p class="caption">¹ Test posts with enough training references for the empirical prior. Each report is evaluated separately.</p>'+
     para('Target and selection','The primary beverage outcome is (likes + comments + shares) / views. Reports favor standout examples. Views may be rounded and measured over different intervals. No fixed horizon or historical catalog supports a creator-relative breakout label. Other topics have less certain definitions and serve as stress tests.')+
     para('Related work','Retrieval can contextualize a video before publication [1]. Social influence can amplify uncertainty in cultural markets [2]. We use network diffusion [3] and two OASIS ranking functions [4]. Prior work on synthetic respondents motivates validation against real participants [5]. These references do not validate this implementation.')+
     para('Exclusions','Each fold withholds connected groups of handles and identical text or thumbnail hashes. Alternate accounts, edited cross-posts and semantically similar clips may still overlap. Neither target outcomes nor aggregate duration bands enter the held-out test.'))
page('HELD-OUT RESULTS','A simple baseline wins','E02–E05 · Mean absolute error in percentage points on 18 beverage posts. Lower is better.',
     f'<figure>{fig1}</figure>'+
     '<p class="caption">Fig. 1 &nbsp; / &nbsp; One held-out creator group at a time. Each post counts equally.</p>'+
     para('Test design','For each post, use up to 16 same-platform training references. The prior fits a median of creator medians with shrinkage toward 6%. Five sparse folds used the 6% assumption alone. With source footage unavailable, creative inputs stayed neutral. Simulation uses interactions per watch averaged over three seeds with 10,000 agents per seed.')+
     para('Does simulation help?','The simulation reduced error by 0.29 points against the prior. A paired 5,000-draw creator bootstrap gave a 95% interval from −0.60 to +0.04 points. It includes zero and excludes neither a small gain nor a small loss. The platform median did better than both. Simulated watches and reported views are different denominators.')+
     para('Later posts','After removing overlapping creators, 19 March beauty posts informed a test on 29 later posts. Errors were 3.66 for the platform median, 4.44 for the prior and 4.63 for simulation. Engagement could have accrued after the split.')+
     para('Ablation','Adding thumbnail brightness, contrast and chroma to ridge regression changed error by −0.60 points on 18 beverage posts (95% interval −1.86 to +0.73). Adding caption statistics changed beauty error by +0.03 points. These small tests leave the value of full motion and audio features unresolved.'))
page('SIMULATION','How a share travels','E06–E07 · Every viewer has state. Most behavioral parameters are assumptions.',
     para('Architecture','FFmpeg samples six frames per second. The first two seconds combine motion, contrast and energy with weights 0.55, 0.25 and 0.20. Other channels describe pace, light, sound, word density and brevity. Apple Vision and Whisper tiny supply local text where available. Thumbnail histograms supply appearance matches, without implying semantic similarity.')+
     para('Response and propagation','Five synthetic viewing styles weight the channels differently. Interest, memory, history and social exposure affect a watch decision and at most one engagement action per encounter. Each agent has ten directed ties. A share can trigger exposure one tick later. Two OASIS functions adjust interest and popularity. The surrounding graph and policy are local implementations. No platform algorithm was recovered.')+
     table(['Population','Reached','Exposures','Run 1','Run 2'],[(f"{v[0]['population']:,}",f"{v[0]['reached']:,}",f"{v[0]['exposures']:,}",f"{v[0]['runtime_ms']:.0f} ms",f"{v[1]['runtime_ms']:.0f} ms") for v in p['replay']])+
     '<p class="caption">Seed 42, 24 ticks. Includes trace hashing. Excludes UI pacing, uploads and video analysis. The two event hashes agreed for each size.</p>'+
     table(['Assumption','Low / high','Mean reach','Mean shares'],[(label,f"{sensitivity[k]['scale']} / {sensitivity[k+2]['scale']}",f"{sensitivity[k]['means']['reached']:,.0f} → {sensitivity[k+2]['means']['reached']:,.0f}",f"{sensitivity[k]['means']['shares']:.1f} → {sensitivity[k+2]['means']['shares']:.1f}") for k,label in [(0,'Feed intensity'),(3,'Sharing'),(6,'Peer delivery')]])+
     '<p class="caption">One multiplier changes at a time. Means use ten seeds per condition. Small behavioral changes can alter distribution throughout the graph.</p>')
page('PAIRED TRIAL','Removing 1.67 seconds','E08 · The same audience saw each version in separate simulated worlds.',
     f'<figure>{fig2}</figure><p class="caption">Fig. 2 &nbsp; / &nbsp; Change in simulated watch rate, percentage points. Each bar is a matched seed.</p>'+
     para('Intervention',f'The opening of SOL moved less than the remaining footage. Devin CLI session {p["session"]} removed the first 1.667 seconds. The revised MP4 ran for 10.33 seconds. We held the contextual evidence, graph, feed parameters and population of 10,000 fixed within each pair.')+
     table(['Mean over seeds','Original','Edited','Difference'],[(label,f"{z['original']*scale:.2f}",f"{z['edited']*scale:.2f}",f"{z['delta']*scale:+.2f}") for label,k,scale in [('Watch rate (%)','watch_rate',100),('Share rate (%)','share_rate',100),('Shares','shares',1),('Reach','reached',1)] for z in [p['paired'][k]]])+
     para('Interpretation',f"The share count rose in {sh['positive']} of 30 runs. The middle 90% of seed-level differences ranged from {sh['q05_q95'][0]:+.1f} to {sh['q05_q95'][1]:+.1f} shares. A watch means accepting a simulated exposure. It provides no measurement of completion or watch time.")+
     '<div class="call">The edit was selected using related rules. Repeated seeds measure model variability for this clip, without establishing a causal effect on people.</div>')
def comparison(label,g):
    return [label,g['n']]+[f"{g['mae_pp'][k]:.2f}" for k in ('topic_median','local_median','prior','simulation')]
page('INDEPENDENT TEST','Do the results travel?','E01–E05 · A second test on later TikTok posts from unseen handles.',
     para('Acquisition','Authenticated Oriane search returned 800 beverage and skincare posts. Removing all copies of three repeated IDs left 794 posts from 738 handles. We dropped six repeated captions and 23 earlier posts by handles in the later sample. Date sorting concentrated the sample on August 30–31 and October 30–31 UTC.')+
     para('Protocol','Fit on 371 August posts. Hold out 394 October posts from 377 handles. Match up to 16 earlier posts by topic and duration. For each target, average three runs of 10,000 agents. Missing creative channels stay neutral. Compare reported likes, comments and shares per view with simulated actions of those types per watch.')+
     table(['October','Posts','Topic median','Local median','Prior','Simulation'],[comparison('All posts',hold)]+[comparison(k,v) for k,v in live['by_topic'].items()])+
     '<div class="caption">Mean absolute error in percentage points. Lower is better. Local medians use the matched references.</div>'+
     f'<div class="call">Simulation increased error by <b>{gap["delta_pp"]:+.3f} points</b> against the prior. A 5,000-draw paired bootstrap over test handles gave a 95% interval of {gap["ci95_pp"][0]:+.3f} to {gap["ci95_pp"][1]:+.3f}. The topic median had the lowest overall error.</div>'+
     para('Exploratory ridge models','Adding log duration to a topic indicator reduced error from 3.49 to 3.34 points. Including word count, hashtag count and a question indicator changed it to 3.38. This association gives no causal estimate of trimming a clip.')+
     para('Scope','Outcomes were sampled in December. August views can accrue after October. This retrospective split leaves observation age, selection, topic and training uncertainty unresolved. Full video features and individual decisions were unavailable.'))
refs=[('T. Zhong et al. (2024). Predicting Micro-video Popularity via Multi-modal Retrieval Augmentation. SIGIR.','https://doi.org/10.1145/3626772.3657929'),
('M. Salganik, P. Dodds & D. Watts (2006). Experimental study of inequality and unpredictability in an artificial cultural market. Science.','https://pubmed.ncbi.nlm.nih.gov/16469928/'),
('D. Kempe, J. Kleinberg & É. Tardos (2003). Maximizing the Spread of Influence through a Social Network. KDD.','https://www.cs.cornell.edu/home/kleinber/kdd03-inf.pdf'),
('Z. Yang et al. (2025). OASIS. Open Agent Social Interaction Simulations with One Million Agents. arXiv v5.','https://arxiv.org/abs/2411.11581'),
('J. Hoover et al. (2026). AI cannot replace human participants in behavioral research. PNAS.','https://doi.org/10.1073/pnas.2611363123')]
page('DISCUSSION','The next test is human','E09 · Prospective design only. No ads ran and no post was published.',
    para('Randomized publishing test','Recruit consenting creators across niches. Within each creative pair, randomly allocate disjoint eligible audiences to the original or the proposed cut. Hold budget, placement, targeting and delivery windows constant. Check overlap, interference, moderation and delivery failures. Estimate intent-to-treat effects with uncertainty clustered by creator and creative.')+
    para('Before launch','Preregister seven-day shares per 1,000 delivered impressions as the primary rate. Also measure total shares per allocated audience, negative feedback and brand-message comprehension. Use a separate pilot to estimate variance and set sample size, minimum meaningful effect and a fixed stopping rule. Reserve future creators for external validation.')+
    para('Reproduction','From the project folder run the four commands below. The analysis uses locked data, measured clip features and preserved MP4 checksums. The manifest, per-post predictions, seed rows, sensitivity results and trace accompany this paper. Wall time depends on the host.')+
    '<pre>python research/evaluate.py\npython research/live_evaluate.py\npython research/paired.py\npython research/report.py</pre>'+
    '<h3>References and sources</h3><ol>'+''.join(f'<li><a href="{url}">{html.escape(label)}</a></li>' for label,url in refs)+'</ol>'+
    '<div class="caption">Oriane reports &nbsp; / &nbsp; '+ ' &nbsp; · &nbsp; '.join(f'<a href="{s["url"]}">{s["topic"]}</a>' for s in m['sources'])+'</div>')
css='''@font-face{font-family:Inter;src:url(../film/fonts/inter.woff2)}
@page{size:210mm 297mm;margin:0}
*{box-sizing:border-box}body{margin:0;color:#17191b;background:white;font:15px/1.5 Inter,Arial,sans-serif}
section{width:210mm;height:296.8mm;position:relative;padding:52px 66px 80px;break-after:page}
header,footer{font:12px monospace;letter-spacing:.05em;display:flex;align-items:center;justify-content:space-between}
header{border-bottom:1px solid #ccc;padding-bottom:15px;margin-bottom:35px}
header b{display:flex;align-items:center;gap:9px;font:750 15px Inter;letter-spacing:-.025em}
header img{width:27px}
footer{position:absolute;bottom:34px;left:66px;right:66px;padding-top:12px;border-top:1px solid #ccc;color:#5c6063}
h1{font-size:48px;line-height:1;letter-spacing:-.065em;margin:0 0 15px;font-weight:620}
.lead{font-size:21px;line-height:1.32;letter-spacing:-.028em;color:#5e6162;margin-bottom:26px}
h3{font-size:17px;letter-spacing:-.025em;margin:19px 0 4px}p{margin:0;color:#34373b}
table{border-collapse:collapse;width:100%;font-size:14px;margin:18px auto 10px;font-variant-numeric:tabular-nums}
td,th{text-align:right;padding:8px;border-bottom:1px solid #ddd}td:first-child,th:first-child{text-align:left}th{background:#f2f1ed}
.caption,li{font-size:12px;line-height:1.42;color:#54585b}figure{margin:17px 2px 2px}
.call,pre{padding:16px 22px;margin:20px 0;border-left:3px solid #ff6033;background:#f4f3ef}
.statement{background:#101114;color:#fff;padding:36px 100px 36px 34px;font-size:45px;letter-spacing:-.055em;line-height:1.08}
a{color:inherit;text-decoration-color:#f67c4a}ol{padding-left:18px}li{margin-bottom:6px}pre{font:14px/1.35 monospace}
section:last-child{break-after:auto}section:nth-of-type(5) figure{margin:10px auto;width:79%}section:nth-of-type(7) p{line-height:1.36}'''
(R/'report.html').write_text('<!doctype html><meta charset="utf-8"><title>NEURASCOPE — Virality Labs</title><style>'+css+'</style>'+''.join(pages))
with sync_playwright() as pw:
    browser=pw.chromium.launch(channel='chrome',headless=True)
    t=browser.new_page()
    t.goto((R/'report.html').as_uri())
    t.evaluate('document.fonts.ready')
    for section in t.locator('section').all():
        space=section.evaluate('(s)=>s.lastElementChild.getBoundingClientRect().top-s.lastElementChild.previousElementSibling.getBoundingClientRect().bottom')
        print('Footer clearance',round(space))
        if space<5:raise ValueError('Page overflow')
    t.pdf(path=R/'report.pdf',print_background=True,prefer_css_page_size=True)
    browser.close()
