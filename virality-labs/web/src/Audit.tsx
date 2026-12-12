import {ChevronDown, LoaderCircle, X} from 'lucide-react'
import {useEffect, useRef, useState} from 'react'
import {pad,pct,type Action,type EventRow,type Population} from './api'
import './audit.css'

type Moment = {
  tick:number, reason:'feed'|'peer'|'cap'|'miss', action:Action|null,source:number|null,
  p_feed:number,feed_draw:number,p_watch:number|null,attention_draw:number,action_draw:number,
  p_like:number|null,p_save:number|null,p_comment:number|null,p_share:number|null,
  previous:number,previous_action:string,memory:number,memory_before:number,hop:number|null
}
type Explanation = {
  agent_id:number,exposures:number,activity:number,interest:number,closest_tick:number|null,summary:string,
  contributions:{label:string,affinity_pp:number,watch_pp:number}[],ticks:Moment[]
}
type Props = {
  runId:string,complete:boolean,init:Population,selected:number,locate:(n:number)=>void,
  close:()=>void,log:{tick:number,src:number,action:Action}[],detail?:EventRow,
  colors:Record<Action,string>,left:boolean,through:number
}

const actionLabel:Record<Action,string>={skip:'Skipped',watch:'Watched',share:'Shared',like:'Liked',comment:'Commented',save:'Saved'}
const points=(v:number)=>Math.abs(v)<.005?'0.00':(v>0?'+':'')+v.toFixed(2)
function label(row:Moment) {
  return row.action?actionLabel[row.action]:row.reason==='cap'?'Exposure limit':'No delivery'
}

function Draw({name,draw,start=0,end,color}:{name:string,draw:number,start?:number,end:number,color:string}) {
  const close=Math.abs(draw-end)<.0001 || Math.abs(draw-start)<.0001
  const precision=close?5:3
  return <div className="au-draw">
    <div><span>{name}</span><span>{start===0?'':pct(start,precision)+' – '}{pct(end,precision)}</span>
      <small>Draw {pct(draw,precision)}</small></div>
    <div className="au-track" aria-hidden="true">
      <i style={{left:pct(start,6),width:pct(end-start,6),background:color}}/>
      <b style={{left:pct(draw,6)}}/>
    </div>
  </div>
}

// The action lottery uses cumulative intervals in the same order as Audience.respond.
function ActionDraw({row,color}:{row:Moment,color:string}) {
  if(!row.action || row.action==='skip' || row.p_like==null || row.p_save==null ||
    row.p_comment==null || row.p_share==null) return null
  const index=['like','save','comment','share','watch'].indexOf(row.action)
  const chances=[row.p_like,row.p_save,row.p_comment,row.p_share]
  const start=chances.slice(0,index).reduce((a,b)=>a+b,0)
  const end=index===4?1:start+chances[index]
  return <Draw name={row.action==='watch'?'Watch only':row.action[0].toUpperCase()+row.action.slice(1)}
    draw={row.action_draw} start={start} end={end} color={color}/>
}

function Decision({data,row,locate,colors,pick,primary}:{
  data:Explanation,row:Moment,primary:boolean,locate:Props['locate'],colors:Props['colors'],pick:(v:number)=>void
}) {
  const missed=row.reason==='miss', capped=row.reason==='cap', peer=row.reason==='peer'
  const first=data.contributions.find(c=>c.label==='Opening')
  return <>
    <div className="au-tick">
      <strong style={{color:row.action && row.action!=='skip'?colors[row.action]:'var(--ink)'}}>{label(row)}</strong>
      <label>
        <span aria-hidden="true">T{pad(row.tick)}</span>
        <select value={row.tick} aria-label="Inspect simulation tick" onChange={e=>pick(+e.target.value)}>
          {data.ticks.map(r=><option key={r.tick} value={r.tick}>T{pad(r.tick)} · {label(r)}</option>)}
        </select>
        <ChevronDown size={13}/>
      </label>
    </div>
    {primary && <p className="au-summary">{data.summary}</p>}
    {capped ? <p>The simulation stops delivering this cut after three exposures. This viewer already had {row.previous}.</p> :
      <>
        {peer && row.source!==null && <p>Viewer <button className="link" onClick={()=>locate(row.source!)}>#{row.source}</button> shared this cut. Peer delivery bypassed the feed draw.</p>}
        {missed && !primary && <p>No peer delivered this cut. The feed draw was outside the delivery range.</p>}
        {!peer && <Draw name="Feed" end={row.p_feed} draw={row.feed_draw} color="#95a9dc"/>}
        {row.p_watch!=null && <Draw name="Watch" end={row.p_watch} draw={row.attention_draw} color="#f4e4c6"/>}
        {row.action && <ActionDraw row={row} color={colors[row.action]}/>}
        {missed && <p>The draw exceeded the feed threshold by {row.feed_draw-row.p_feed<.0001?'less than 0.01':((row.feed_draw-row.p_feed)*100).toFixed(2)} percentage points.</p>}
        {!missed && <p>{row.action==='skip'?'The white marker missed the watch range. No reaction was possible.':
          'Each white marker is a seeded draw. The draw must land inside the colored range.'}</p>}
      </>}
    <details>
      <summary>Watch sensitivity{first && <small>Opening {points(first.watch_pp)} pp</small>}</summary>
      <p>Estimated change in percentage points (pp) versus setting each signal to neutral. Watch assumes a first feed exposure with neutral memory. Read each row separately.</p>
      <div className="au-effects">
        <small>Signal</small><small>Affinity</small><small>Watch</small>
        {data.contributions.map(c=><div key={c.label}>
          <span>{c.label}</span><span>{points(c.affinity_pp)}</span><span>{points(c.watch_pp)}</span>
        </div>)}
      </div>
    </details>
    <details>
      <summary>Tick {pad(row.tick)} calculations</summary>
      <dl>
        {row.hop!==null&&<><dt>Hops</dt><dd>{row.hop}</dd></>}
        <dt>Previous exposures</dt><dd>{row.previous}</dd>
        <dt>Previous action</dt><dd>{row.previous_action}</dd>
        <dt>Memory</dt><dd>{row.memory_before.toFixed(3)} → {row.memory.toFixed(3)}</dd>
        {!capped&&!peer&&<><dt>Feed draw</dt><dd>{row.feed_draw.toFixed(6)}</dd><dt>Feed chance</dt><dd>{row.p_feed.toFixed(6)}</dd></>}
        {row.p_watch!=null&&<><dt>Watch draw</dt><dd>{row.attention_draw.toFixed(6)}</dd><dt>Watch chance</dt><dd>{row.p_watch.toFixed(6)}</dd></>}
        {row.action && row.action!=='skip'&&<><dt>Action draw</dt><dd>{row.action_draw.toFixed(6)}</dd></>}
      </dl>
      {row.p_watch!=null && <>
        <p>Given a watch, one draw selects at most one reaction. The remaining range means watch only.</p>
        <dl>{(['like','save','comment','share'] as const).map(key=><div key={key} className="au-prob">
          <dt>{key}</dt><dd>{pct(row[('p_'+key) as 'p_like'|'p_save'|'p_comment'|'p_share']!,3)}</dd>
        </div>)}</dl>
      </>}
      <p>Feed and watch require a draw below the probability. Displayed values are rounded.</p>
    </details>
  </>
}

export function Audit({init,runId,complete,selected,close,log,detail,locate,colors,left,through}:Props) {
  const agent=init.agents[selected]
  const [data,setData]=useState<Explanation>()
  const [failed,fail]=useState(false)
  const [retry,again]=useState(0)
  const [choice,pick]=useState<number>()
  const panel=useRef<HTMLDivElement>(null)
  useEffect(()=>{
    if(!complete) return
    const controller=new AbortController()
    fail(false)
    fetch('/api/simulations/'+encodeURIComponent(runId)+'/viewer/'+selected,{signal:controller.signal})
      .then(async response=>{
        if(!response.ok) throw Error()
        const result:Explanation=await response.json()
        if(result.agent_id!==selected || result.ticks.length!==through || result.exposures!==log.length ||
          log.some(event=>result.ticks[event.tick-1]?.action!==event.action)) throw Error()
        if(!controller.signal.aborted) setData(result)
      })
      .catch(()=>{if(!controller.signal.aborted) fail(true)})
    return ()=>controller.abort()
  },[runId,selected,complete,retry,through,log.length])
  const primary=log.at(-1)?.tick??data?.closest_tick??through
  const active=choice??primary
  const row=data?.ticks.find(t=>t.tick===active)
  function jump(tick:number) {
    pick(tick)
    panel.current?.scrollTo(0,0)
  }
  return <div ref={panel} className={'inspector au-panel'+(left?' au-left':'')} data-testid="viewer-audit"
    aria-label={'Simulated viewer '+selected} role="region" onKeyDown={e=>{if(e.key==='Escape') close()}}>
    <div className="au-top">
      <div><strong>Viewer #{selected}</strong><small>Simulated</small>
        <p>{init.labels[agent[0]]} · {log.length} {log.length===1?'exposure':'exposures'}</p></div>
      <button className="icon" aria-label="Close inspection" onClick={close}><X size={16}/></button>
    </div>
    {complete && data && row ? <>
      <Decision data={data} primary={active===primary} row={row} locate={locate} colors={colors} pick={jump}/>
    </> : complete ? failed ?
      <p role="status">Detailed replay unavailable. <button className="link" onClick={()=>again(n=>n+1)}>Retry</button></p> :
      <div className="line au-loading" role="status"><LoaderCircle className="spin" size={14}/>Tracing this viewer…</div> :
      <p className="au-summary">{log.length? actionLabel[log.at(-1)!.action]+' at T'+pad(log.at(-1)!.tick)+'.':'No delivery through T'+pad(through)+'.'} Full calculations appear at the end of the run.</p>}
    <details open={!data} key={data?'full':'sample'}>
      <summary>Viewer profile <small>Affinity {agent[1].toFixed(2)}</small></summary>
      <dl>
        <dt>Affinity</dt><dd>{agent[1].toFixed(3)}</dd>
        {data&&<><dt>Topic interest</dt><dd>{data.interest.toFixed(3)}</dd><dt>Activity</dt><dd>{data.activity.toFixed(2)}×</dd></>}
        <dt>Share propensity</dt><dd>{agent[3].toFixed(2)}×</dd>
        <dt>Peer</dt><dd><button className="link" onClick={()=>locate(agent[2])}>#{agent[2]}</button></dd>
        {detail&&<><dt>Latest watch chance</dt><dd>{pct(detail.p_watch)}</dd><dt>Share given watch</dt><dd>{pct(detail.p_share)}</dd><dt>Latest memory</dt><dd>{detail.memory.toFixed(2)}</dd><dt>Hops</dt><dd>{detail.hop}</dd></>}
      </dl>
    </details>
    {log.map(({action,src,tick})=><div className="line space log" key={tick}>
      <button disabled={!data} className="au-log" aria-pressed={active===tick} onClick={()=>jump(tick)}>T{pad(tick)} <span style={{color:action==='skip'?'#aab9dc':colors[action]}}>{action}</span></button>
      {src<0?'Feed':<button className="link" onClick={()=>locate(src)}>via #{src}</button>}
    </div>)}
  </div>
}
