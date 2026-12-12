import { ArrowRight, ArrowUpRight,ChevronRight, Download, LoaderCircle, Pause, Play, RotateCcw, Scissors, WandSparkles } from 'lucide-react'
import {useEffect,useMemo,useState} from 'react'
import {Openings} from './Openings'
import {AddCut} from './AddCut'
import {Recommendations} from './Analysis'
import {Legend,Network} from './Network'
import {n,pad,pct,ratio,safeUrl,type Asset,type Job,type Provider,type Run,type Segment,type Status,type Tick} from './api'

function Segments({groups,focus,onFocus}:{groups:Segment[],focus:number,onFocus:(s:number)=>void}){
  return <div className="segment-list">
    <div className="line space"><h3>Watch rate</h3><div className="fine">By viewing style</div></div>
    {groups.map((s,i)=><button key={s.name} className={'meter '+(i===focus?'active':'')} onClick={()=>onFocus(focus===i?-1:i)}>
      <span>{s.name}</span><i><b style={{width:s.exposures?pct(s.watches/s.exposures):'0%'}}/></i>
      <small>{ratio(s.watches,s.exposures)}</small>
    </button>)}
  </div>
}

function Trace({ticks,select,selected,run}:{ticks:Tick[],select:(id:number)=>void,selected:number,run:Run}){
  const events=ticks.flatMap(t=>t.events).reverse()
  return <div className="trace">
    <div className="line space"><h3>Sampled events</h3>
      {run.result&&<a className="link" download href={'/api/simulations/'+run.id+'/trace'}>Full trace <Download size={14}/></a>}</div>
    <div className="note">Select a viewer to inspect their history. Each tick spans 30 simulated minutes. The map shows every viewer and a sample of connections.</div>
    <div className="event row-label"><span>Tick</span><span>Viewer</span><span>Action</span><span>Source</span></div>
    {events.map((event,i)=><button key={event.tick+'-'+event.agent_id+'-'+i} className={'event '+(event.agent_id===selected?'active':'')} onClick={()=>select(event.agent_id)}>
      <small>{pad(event.tick)}</small><span>#{event.agent_id}</span><strong className={event.action}>{event.action}</strong>
      <small>{event.source<0?'Feed':'#'+event.source}</small>
    </button>)}
  </div>
}

export function JobProgress({job}:{job:Job}){
  return <div className="job" role="status">
    <div className="line">{job.status!=='complete'&&job.status!=='failed'&&<LoaderCircle className="spin" size={14}/>}
      <strong>{job.provider==='manual'?'Uploaded revision':job.provider==='local'?'Local edit':job.provider==='replay'?'Previous Devin Cloud session':'Devin'} · {job.status}</strong>
      {safeUrl(job.session_url)&&<a className="link" target="_blank" rel="noopener noreferrer" href={safeUrl(job.session_url)}>Session <ArrowUpRight size={14}/></a>}
    </div>
    <p>{job.detail}</p>
    {job.session_id&&<small>{job.session_id}</small>}
  </div>
}

export function Simulation({asset,source,run,status,job,edit,busy,reconnect,compare,consent,attach,revision=false}:{
  source?:()=>void,asset:Asset,run:Run,status:Status|null,job?:Job,edit:(p:Provider,start?:number)=>void,busy:boolean,reconnect:()=>void,compare:()=>void,consent:()=>void,attach?:(f:File)=>void,revision?:boolean
}){
  const [viewer,lookup]=useState('')
  const [trace,setTrace]=useState(false),[selected,setSelected]=useState(-1),[focus,setFocus]=useState(-1)
  const [cursor,setCursor]=useState<number|null>(null),[playing,setPlaying]=useState(false)
  const {init,result,ticks}=run
  const end=ticks.length
  const pos=cursor??end
  const history=useMemo(()=>ticks.slice(0,pos),[ticks,pos]),tick=history.at(-1)
  const stats=tick?.stats,complete=!!result&&pos===end
  useEffect(()=>{
    if(!playing)return
    if(pos>=end){setPlaying(false);setCursor(null);return}
    const timer=setTimeout(()=>setCursor(pos+1),320)
    return ()=>clearTimeout(timer)
  },[playing,pos,end])
  if(run.error)return <main className="center"><p>{run.error}</p><button className="primary" onClick={reconnect}>Reopen stream</button></main>
  if(!init)return <main className="center"><LoaderCircle className="spin"/><p>Setting up viewers…</p></main>
  function choose(id:number){setSelected(id);setFocus(-1)}
  function inspectStyle(i:number){setFocus(i===focus?-1:i);setSelected(-1)}
  const events=history.flatMap(t=>t.updates)
  // The inspector selects the most recent exposure. Follow viewers whose
  // latest event matches the chosen explanation, even after repeat delivery.
  const latest=new Map(events.map(([id,action])=>[id,action]))
  const shown=events.find(([id])=>latest.get(id)==='share')?.[0]
  const missed=events.find(([id])=>latest.get(id)==='skip')?.[0]
  const active=job&&['running','queued'].includes(job.status)
  return <main className="workspace simulation">
    <section className="world">
      <div className="metrics">
        <div><small>{asset.reference_only?'Simulated':revision?'Revised':'Original'} · Reach</small><strong>{n(stats?.reached??0)}<span> / {n(init.population)}</span></strong></div>
        <div><small>Watches</small><strong>{n(stats?.watches??0)}</strong></div>
        <div><small>Shares</small><strong>{n(stats?.shares??0)}</strong></div>
        <div><small>Via shares</small><strong>{n(stats?.social??0)}</strong></div>
      </div>
      <div className="lab-tools">
        <div className="lab-mode"><span/>Audience map</div>
        {complete&&<><button onClick={()=>choose(missed!)} disabled={missed===undefined}>Explain a skip</button>
        <button disabled={shown===undefined} onClick={()=>choose(shown!)}>Trace a share</button></>}
        <form onSubmit={e=>{e.preventDefault();if(viewer!==''&&+viewer<init.population){choose(+viewer);lookup('')}}}>
          <span>#</span><input inputMode="numeric" aria-label="Viewer ID" placeholder="Viewer ID" value={viewer} onChange={e=>lookup(e.target.value.replace(/[^0-9]/g,'').slice(0,6))}/>
          <button disabled={!viewer||+viewer>=init.population} aria-label="Inspect viewer" title={'Enter 0 to '+(init.population-1)}><ArrowRight size={14}/></button>
        </form>
      </div>
      <Network runId={run.id} complete={complete} init={init} history={history} picture={asset.features.keyframes[0]?.url} selected={selected} select={choose}
        focus={focus} setFocus={setFocus} live={!result||playing}/>
      <div className="map-base">
        <Legend/>
        <div className="line transport">
          <button className="icon" aria-label={playing?'Pause replay':'Replay simulation'} disabled={!result}
            onClick={()=>{if(!playing&&pos===end)setCursor(0);setPlaying(!playing)}}>
            {playing?<Pause fill="currentColor"/>:complete?<RotateCcw/>:<Play fill="currentColor"/>}
          </button>
          <span className={'state '+(!result?'live':'')}><i/>{!result?'Live':complete?'Complete':'Replay'}</span>
          <input aria-label="Simulation tick" className="tick-scrub" type="range" disabled={!result} min={0} max={init.ticks} value={pos} onChange={e=>{setPlaying(false);setCursor(+e.target.value)}}/>
          <span>T{pad(pos)} <b>/ {init.ticks}</b></span>
        </div>
      </div>
    </section>
    <aside className="panel">
      <div className="tabs">
        <button className={!trace?'active':''} onClick={()=>setTrace(false)}>Audience</button>
        <button className={trace?'active':''} data-testid="trace" onClick={()=>setTrace(true)}>Event trace</button>
      </div>
      <div className="scroll" key={+trace}>
        {trace?<Trace run={run} ticks={history} selected={selected} select={choose}/>:<>
          {asset.reference_trial?<section className="ref-basis">
            <div className="eyebrow"><span className="spark"/>Oriane · Reference trial</div>
            <h2>@{asset.reference_trial.creator}</h2>
            <p>{asset.reference_trial.reference_count} earlier posts by {asset.reference_trial.creator_count} other creators set the baseline. This post’s actual results stay out of the simulation.</p>
            <details><summary>See model inputs</summary>
              <p>{asset.reference_trial.inputs.join(' · ')}. Starting rate {pct(asset.reference_trial.prior_rate,2)}.</p>
              <p>Neutral inputs · {asset.reference_trial.neutral.join(', ')}. Use a source file to measure the video itself.</p>
            </details></section>:complete&&result&&!revision?<Openings key={run.id} asset={asset} result={result} runId={run.id} busy={busy} existing={!!job?.asset} inspect={inspectStyle} render={t=>edit('local',t)}/>:<div className="line space"><div className="eyebrow"><span className="spark"/>Neurascope</div><small>Seed {init.seed}</small></div>}
          {complete&&!revision&&<Segments groups={tick?.segments??[]} focus={focus} onFocus={i=>{setFocus(i);setSelected(-1)}}/>}
          {stats&&<div className="figures large">
            <span><strong>{n(stats.exposures)}</strong>Exposures</span>
            <span><strong>{ratio(stats.watches,stats.exposures)}</strong>Watch rate</span>
            <span><strong>{ratio(stats.shares,stats.exposures)}</strong>Share rate</span>
          </div>}
          {(!complete||revision)&&<Segments groups={tick?.segments??[]} focus={focus} onFocus={i=>{setFocus(i);setSelected(-1)}}/>}
          {stats&&<div className="figures breakdown">
            <span><strong>{n(stats.skips)}</strong>Skips</span><span><strong>{n(stats.likes)}</strong>Likes</span>
            <span><strong>{n(stats.saves)}</strong>Saves</span><span><strong>{n(stats.comments)}</strong>Comments</span>
          </div>}
          {complete?<div data-testid="results">
            <div className="note basis">{result.model.basis}{result.model.reference_count>0&&' · '+result.model.reference_count+' posts'}<br/>One simulated trial. Rates use all exposures, including repeats. Actual audience behavior may differ.</div>
            {!!asset.recommendations.length&&<><h3>Edits to test</h3><Recommendations asset={asset}/></>}
            <div className="fine">Compute time {result.runtime_ms.toFixed(1)} ms · {n(init.population)} agents · {result.max_hops} hops</div>
          </div>:<div className="note">Select a cluster or a viewer to inspect their state. Each tick spans 30 simulated minutes. The map shows all agents, sampled links and the latest action for each viewer.</div>}
        </>}
      </div>
      <div className="actions">
        {job&&job.status!=='complete'&&<JobProgress job={job}/>}
        {asset.reference_only?<button className="primary big stretch" onClick={source}>Watch video &amp; build brief <ArrowRight size={17}/></button>:revision||job?.asset?<button className="primary big stretch" onClick={compare}>Compare cuts <ArrowRight size={17}/></button>
        :!active&&<>
          <button className={'big stretch '+(status?.devin?'primary':'secondary')} data-testid="devin"
            disabled={!status?.devin||busy||!result} onClick={consent}><WandSparkles size={17}/>Optimize with Devin</button>
          {asset.sample&&status?.replay&&<button title="Load previous Devin Cloud edit" className="secondary stretch" data-testid="replay" disabled={busy||!result} onClick={()=>edit('replay')}><RotateCcw size={15}/>Replay Devin’s edit</button>}
          {!status?.devin&&<div className="note centered">Devin unavailable. Local edits use FFmpeg.</div>}
          <div className="other-edits">
          {attach&&<AddCut attach={attach} busy={busy||!result}/>}
          <button className={'stretch '+(status?.devin?'ghost':'primary')} data-testid="local" disabled={busy||!result} onClick={()=>edit('local')}>
            {busy?<LoaderCircle size={15} className="spin"/>:<Scissors size={15}/>}Local edit <ChevronRight size={15}/>
          </button></div>
        </>}
      </div>
    </aside>
  </main>
}
