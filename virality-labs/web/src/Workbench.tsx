import {useEffect,useRef,useState} from 'react'
import {Activity,ArrowUpRight,LoaderCircle,RefreshCw,Search} from 'lucide-react'
import {errorText,n,pad,pct,request,type Counts,type EventRow} from './api'
import type {Examples} from './Orbit'
import type {SearchResult} from './Discovery'
import {Pin} from './Boards'
import './workbench.css'

type Props={examples:Examples,index:number,live:boolean,open:(index:number)=>void,browse:(result?:SearchResult)=>void,atlas:()=>void}
type Step={tick:number,test:Counts,base:Counts,skip?:EventRow,mode:string}
const modes={off:'No peers',standard:'Standard',double:'2× delivery'} as const
const labels={caption:'Caption',transcript:'Speech',onScreenText:'On screen'} as const

function SearchBench({examples,live,browse,atlas,open}:Props){
  const [term,type]=useState('skincare'),[field,set]=useState<keyof typeof labels>('caption')
  const [result,save]=useState<SearchResult>(),[error,warn]=useState(''),[busy,wait]=useState(false)
  const items=result?.records??examples.clips.map(p=>p.record)
  async function run(){
    if(!live||busy||term.trim().length<2)return
    wait(true);warn('')
    try{save(await request<SearchResult>('/api/discovery',{field,term:term.trim()}))}
    catch(e){warn(errorText(e))}
    finally{wait(false)}
  }
  return <article className="tour-grid-card tour-data">
    <div className="eyebrow"><Search size={15}/>01 · Oriane search</div>
    <h3>Find a reference.</h3>
    <p>Search inside real TikToks. Save a post to a board and use its opening to brief your editor.</p>
    <div className="bench-window">
      {live&&<form onSubmit={e=>{e.preventDefault();void run()}}>
        <div className="bench-select">{Object.entries(labels).map(([key,v])=><button key={key} type="button" disabled={busy} onClick={()=>set(key as keyof typeof labels)} aria-pressed={field===key}>{v}</button>)}</div>
        <div className="bench-find"><Search size={16}/><input aria-label="Search TikTok" maxLength={80} minLength={2} value={term} disabled={busy} onChange={e=>type(e.target.value)} required/>
          <button disabled={busy||term.trim().length<2} className="secondary" data-testid="inline-search">{busy?<LoaderCircle className="spin" size={14}/>:'Search'}</button></div>
        <small>Up to 40 Oriane credits per search</small>
      </form>}
      {error&&<p role="alert">{error}</p>}
      <div className="bench-meta">{result?(result.cached?'Cached':'Live')+' · '+result.records.length+' posts · '+result.analysis.eligible+' eligible · '+result.credits_consumed+' credits':'Saved Oriane posts'}</div>
      <div className="bench-results">
        {items.map((r,i)=><div key={r.id}>
          <button onClick={()=>result?browse(result):open(i)}>{r.thumbnail&&<img alt="" loading="lazy" src={r.thumbnail}/>}<span>@{r.creator}<small>{n(r.views)} views · {r.duration??'—'}s</small></span></button>
          <Pin reference={r}/>
        </div>)}
        {!items.length&&<p>No matches. Change the words or search field.</p>}
      </div>
      <div className="bench-bottom"><button onClick={()=>browse(result)}>Open research <ArrowUpRight size={14}/></button><button onClick={atlas}>Data explorer</button></div>
    </div>
  </article>
}

function Experiment({index,examples,open}:Props){
  const host=useRef<HTMLDivElement>(null)
  const [visible,enable]=useState(false),[steps,add]=useState<Step[]>([])
  const [mode,change]=useState<keyof typeof modes>('off'),[seed,setSeed]=useState(42),[run,retry]=useState(0)
  const [fail,setFail]=useState(false)
  useEffect(()=>{
    const o=new IntersectionObserver(([e])=>{if(e.isIntersecting){enable(true);o.disconnect()}},{threshold:.15})
    o.observe(host.current!)
    return ()=>o.disconnect()
  },[])
  useEffect(()=>{
    if(!visible)return
    add([]);setFail(false)
    const feed=new EventSource('/api/experiment/'+index+'?seed='+seed+'&mode='+mode)
    feed.onmessage=e=>{
      const v=JSON.parse(e.data)
      if(v.error){feed.close();setFail(true);return}
      if(v.tick===24)feed.close()
      add(a=>a.concat(v))
    }
    feed.onerror=()=>{feed.close();setFail(true)}
    return ()=>feed.close()
  },[visible,index,mode,seed,run])
  const now=steps.at(-1),done=now?.tick===24
  const delta=now?now.test.reached-now.base.reached:0
  const points=(key:'test'|'base')=>['0,119',...steps.map(x=>(x.tick*16)+','+(119-x[key].reached*.0116))].join(' ')
  return <article className="tour-grid-card tour-model" ref={host}>
    <div className="eyebrow"><Activity size={15}/>02 · Neurascope</div>
    <h3>Change the feed.</h3>
    <p>Run two feeds for the same 10,000 simulated viewers. Change how often a share reaches a friend.</p>
    <div className="bench-window experiment">
      <div className="bench-select">{Object.entries(modes).map(([k,name])=><button key={k} data-testid={'feed-'+k} aria-pressed={mode===k} onClick={()=>{change(k as keyof typeof modes);retry(x=>x+1)}}>{name}</button>)}</div>
      <div className="bench-meta"><i className={done||fail?'':'blip'}/>{fail?'Interrupted':done?'Complete':'Simulating'} · T{pad(now?.tick??0)} / 24 · Seed {seed}
        <button title="Run another matched seed" aria-label="Run another seed" onClick={()=>setSeed(x=>x+1)}><RefreshCw size={14}/></button></div>
      <div className="bench-read" data-testid="experiment-results">
        <div><b>{n(now?.test.reached)}</b>Reached</div><div><b>{n(now?.test.social)}</b>Via shares</div>
        <div><b>{now?(delta>0?'+':'')+n(delta):'—'}</b>Reach change</div>
      </div>
      <svg className="bench-chart" viewBox="0 0 384 120" preserveAspectRatio="none" role="img" aria-label="Simulated unique reach by tick">
        {[1,30,60,90,119].map(y=><path key={y} d={'M0 '+y+'H384'} stroke="#ffffff18" strokeDasharray="3 4"/>)}
        <polyline fill="none" points={points('base')} stroke="#66eaa4" strokeWidth="2.2"/>
        <polyline fill="none" points={points('test')} stroke="#ffda38" strokeWidth="2.2"/>
      </svg>
      <div className="bench-key"><span>Standard · {n(now?.base.reached)}</span><span>{modes[mode]} · {n(now?.test.reached)}</span></div>
      <div className="live-row">{fail?<button onClick={()=>retry(x=>x+1)}>Retry local simulation</button>:
        now?.skip?<><b>#{now.skip.agent_id} skipped</b><span>{pct(now.skip.p_watch)} watch chance</span></>:'Waiting for an event…'}</div>
      <div className="bench-bottom"><button onClick={()=>open(index)}>Inspect @{examples.clips[index].record.creator} <ArrowUpRight size={14}/></button>
        <small>Local trial</small></div>
    </div>
  </article>
}

export function Workbench(props:Props){
  return <div className="tour-pair"><SearchBench {...props}/><Experiment {...props}/></div>
}
