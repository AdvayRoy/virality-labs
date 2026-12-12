import {Matchup} from './Matchup'
import {OpeningPlayer} from './OpeningPlayer'
import {Workbench} from './Workbench'
import type {SearchResult} from './Discovery'
import {Database,Zap,ScanText,ArrowRight,ArrowUpRight,ChevronDown,Play,Plus,Upload,Check} from 'lucide-react'
import {useState} from 'react'
import {n,pct} from './api'
import type {Examples} from './Orbit'
import {cues,cohort,date} from './postBrief'

const questions=[
 ['What does “optimise for the human brain” mean?', 'We model decisions to watch, skip and share using video features, prior exposure and simulated memory. The anatomical model shows a reference cortex. It does not display activity from your viewers. In Science you can test how well four real fMRI signals predict viewing in a published experiment.'], 
 ['What can I test before launch?', 'Try a different start, compare a second edit from your team, or ask Devin to render a revision. Run both files on the same synthetic profiles and inspect how skips, shares and other actions changed.'],
 ['What does a simulation tell me?', 'It shows how two cuts behave under a specific set of assumptions. Open a viewer to see the actual probability and random draw. Challenge the opening assumption before committing to a real audience test. A simulation cannot guarantee reach or sales.'],
 ['Can I edit a public TikTok?', 'Public posts open in TikTok’s player. Oriane supplies indexed text, timestamps and post counts. Use those cues to prepare a brief. To render and export an MP4, bring a source file you have permission to edit.'],
 ['Which videos can I upload?', 'Drop an MP4 or MOV between one second and two minutes, up to 100 MB. Select TikTok, Instagram Reels or YouTube Shorts, then choose whether you care most about engagement, retention or shares.'],
 ['Can I send this to a client?', 'Yes. Export a self-contained review with both cuts. Your client can choose a version before seeing the simulation, add timecoded notes and return a feedback file. You control how the files are shared.'],
 ['What leaves my computer?', 'Drafts, projects and simulations stay on the local studio. Live searches send search terms or a public post ID to Oriane. Optional text and frame searches use the configured sharing settings. A confirmed Devin Cloud edit sends a working copy and brief to Devin. Opening an embedded post connects to TikTok.'],
 ['What is free?', 'The studio is free. Saved examples, local simulations, local rendering and exports need no provider credits. Fresh Oriane searches and Devin Cloud edits use the connected accounts.']
]
type Props={index:number,setIndex:(i:number)=>void,collections:SearchResult[],film:()=>void,edit:()=>void,live:boolean,browse:(result?:SearchResult)=>void,examples?:Examples,choose:(i:number)=>void,atlas:()=>void,upload:()=>void}

export function Tour({index,setIndex,collections,film,edit,live,browse,examples,choose,atlas,upload}:Props){
  const [industry,setIndustry]=useState(0)
  const collection=collections[industry]
  const p=examples?.clips[index],r=p?.record,b=p?.baseline
  const line=r&&cues(r).find(c=>c.kind==='Speech')
  return <div className="tour">
    <section id="product" className="tour-section">
      <div className="eyebrow"><span className="spark"/>Inside the studio</div>
      <h2>What made you stop<br/>scrolling?</h2>
      <p>Pick a real post. Watch its opening, inspect the transcript and see where it stands against earlier videos in the same category.</p>
      {examples&&r&&<div className="proof-line">
        <button onClick={atlas}><Database size={24}/><b>{n(examples.points)}</b><span>Post metrics from {n(examples.posts)} Oriane records</span></button>
        <button onClick={edit}><ScanText size={24}/><b>{cues(r).length} cues</b><span>Speech and screen text from @{r.creator}</span></button>
        <button onClick={()=>document.getElementById('workflow')?.scrollIntoView()}><Zap size={24}/><b>10,000 viewers</b><span>Simulate two feeds side by side</span></button>
      </div>}
      {examples&&p&&r&&<div className="tour-studio">
        <div className="tour-clips">
          {examples.clips.map((clip,i)=><button key={clip.record.id} aria-label={'Select @'+clip.record.creator} aria-pressed={index===i} onClick={()=>index===i?choose(i):setIndex(i)}>
            {clip.record.thumbnail&&<img alt="" loading="lazy" src={clip.record.thumbnail}/>}
            {index===i&&<span><Play fill="white" size={16}/></span>}
          </button>)}
        </div>
        <div className="tour-evidence">
          <div className="eyebrow">Oriane · TikTok · {date(r.published_at)}</div>
          <h3>@{r.creator}</h3>
          {line&&<blockquote dir="auto">“{line.text}”</blockquote>}
          <div className="tour-stats">
            <div><b>{n(r.views)}</b>Views</div>
            <div><b>{n(r.shares)}</b>Shares</div>
            <div><b>{b?.observed_rate!=null?pct(b.observed_rate,2):'—'}</b>Interactions / view</div>
          </div>
          {b&&<p>Historical median {pct(b.quartiles[1],2)} · {cohort(b)}</p>}
          <div className="tour-open">
            <button className="secondary big" onClick={()=>choose(index)}>Open this video <ArrowRight size={16}/></button>
            <button onClick={edit}>Edit timeline <ArrowUpRight size={15}/></button>
          </div>
        </div>
      </div>}
    </section>
    <section id="workflow" className="tour-section">
      <div className="eyebrow"><span className="spark"/>From draft to decision</div>
      <h2>Which cut earns<br/>your next test?</h2>
      {examples&&<Workbench examples={examples} index={index} live={live} open={choose} browse={browse} atlas={atlas}/>}
      {p&&<OpeningPlayer post={p} open={edit} upload={upload}/>}
      <div className="tour-launch">
        <div><strong>Give Devin a specific audience.</strong><p>Choose a viewing style and a goal. We measure movement, contrast and sound to find openings worth testing. Approve one and Devin Cloud receives the video, available transcript and screen text, up to eight Oriane references and your audience results. We measure the returned MP4 again.</p></div>
        <button className="secondary big" data-testid="launch-film" onClick={film}>Edit our film <ArrowUpRight size={16}/></button>
      </div>
    </section>
    <section className="tour-section" id="use-cases">
      <div className="eyebrow"><span className="spark"/>Campaign research</div>
      <h2>What would you<br/>test next?</h2>
      <p>Pick a campaign and a goal. Compare two posts, save a reference, then give your editor one change to test.</p>
      {collection&&<>
        <div className="mt-tabs">{collections.map((c,i)=><button key={c.term} aria-pressed={industry===i} onClick={()=>setIndustry(i)}>{c.term==='Dubai'?'Dubai':c.term[0].toUpperCase()+c.term.slice(1)}</button>)}</div>
        <Matchup key={collection.term} data={collection} open={()=>browse(collection)}/>
        <div className="mt-labels">Saved Oriane results · Includes posts with 100+ views and complete counts. Select a bar to change B. Each pair starts with the highest rate or count and a middle example from the remaining posts.</div>
      </>}
    </section>
    <section className="tour-section tour-research">
      <div>
        <div className="eyebrow"><span className="spark"/>Science &amp; limitations</div>
        <h2>Test the model, too.</h2>
      </div>
      <div>
        <p>How long will people stay? In our reanalysis of 32 videos, lab viewing behavior predicted watch duration better than brain scans alone. We test edits with simulated viewing behavior, then give you a blind test for real viewers.</p><p>On 394 held-out posts, the model’s average error was 3.33 percentage points. A simple topic median scored 3.24. That’s why we use simulations to design a test and ask real viewers to settle it.</p>
        <a href="/science" target="_blank" rel="noopener">Explore the studies and stress tests <ArrowUpRight size={15}/></a>
      </div>
    </section>
    <section id="pricing" className="tour-section">
      <div className="tour-price">
        <div><div className="eyebrow">Pricing</div><h2>Free.</h2>
          <p>Start with a real post or your own footage.</p>
          <button className="primary big" onClick={upload}><Upload size={16}/>Upload video</button>
        </div>
        <div>
          {['Projects and reference boards','Audience simulations and local edits','Client reviews, memos and MP4 exports'].map(s=><div key={s}><Check size={16}/>{s}</div>)}
          <p>Live Oriane searches and Devin Cloud edits use separate provider credits.</p>
          <a href="/agency">What’s included <ArrowUpRight size={15}/></a>
        </div>
      </div>
    </section>
    <section id="faq" className="tour-section tour-faq">
      <h2>Questions<br/>and answers.</h2>
      <div>{questions.map(([q,a])=><details key={q}><summary>{q}<Plus size={21}/></summary><p>{a}</p></details>)}
        <button onClick={()=>window.scrollTo({top:0,behavior:'smooth'})}>Back to top <ChevronDown size={15} style={{transform:'rotate(180deg)'}}/></button>
      </div>
    </section>
  </div>
}
