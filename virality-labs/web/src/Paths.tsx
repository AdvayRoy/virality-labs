import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,ArrowUpRight,ChevronsRight,ChevronLeft,ChevronRight,Download,LoaderCircle,Workflow,X} from 'lucide-react'
import {request,n,pct,errorText} from './api'
import './paths.css'

type Event={tick:number,agent_id:number,segment:string,source:number,hop:number,action:string,p_watch:number}
type Example={id:number,a:Event[],b:Event[]}
type PathData={agents:[number,number,number][],labels:string[],examples:Example[]}
const labels=['Unseen','Skipped','Watched','Engaged']
const palette=['#81899a','#c0cbe8','#dcb1f4','#dcb1f4']
const outcomes=[0,1,2,3]
const names=['Not reached','Skipped only','Watched without action','Liked, saved, shared or commented']
const color=(a:number,b:number)=>a*b===0?'#8791a4':b>a?'#d0fc38':'#aec4fc'
function ribbon(y:number,Y:number,h:number){
  return 'M110 '+y+' C260 '+y+' 266 '+Y+' 416 '+Y+' v'+h+' C266 '+(Y+h)+' 260 '+(y+h)+' 110 '+(y+h)+'Z'
}
function exposures(rows:Event[],title:string){
  return <div className="flow-events">
    <div className="eyebrow">{title}</div>
    {!rows.length&&<p>Not reached</p>}
    {rows.map(e=><div key={e.tick}>
      <small>T{String(e.tick).padStart(2,'0')}</small>
      <span><b>{e.action}</b> <small>{e.source<0?'Feed':'Via #'+e.source}</small></span>
      <span>{pct(e.p_watch,1)} <small>Watch prob.</small></span>
    </div>)}
  </div>
}

function Flow({data}:{data:PathData}){
  const [segment,setSegment]=useState(-1),[pick,select]=useState(6),[index,next]=useState(0)
  const bins=Array(16).fill(0) as number[],a=[0,0,0,0],b=[0,0,0,0]
  let total=0,changed=0,reach=0,up=0
  for(const [s,x,y] of data.agents){
    if(segment!==-1&&s!==segment)continue
    total++
    if(x===y)continue
    changed++;bins[4*x+y]++;a[x]++;b[y]++
    if(!x||!y)reach++
    else if(y>x)up++
  }
  function choose(i:number){select(i);next(0)}
  const options=bins.map((count,i)=>({count,i,x:Math.floor(i/4),y:i%4})).filter(v=>v.count).sort((a,b)=>b.count-a.count)
  const current=bins[pick]?pick:options[0]?.i
  const active=options.find(o=>o.i===current)
  const sample=data.examples.filter(e=>{
    const [s,x,y]=data.agents[e.id]
    return x*4+y===current&&(segment===-1||segment===s)
  })
  const example=sample[index%sample.length]
  const scale=210/Math.max(changed,1)
  const positions=(counts:number[])=>counts.map((_,i)=>21+counts.slice(0,i).reduce((n,k)=>n+k*scale,0)+i*39)
  const start=positions(a),end=positions(b)
  const left=start.slice(),right=end.slice()
  const paths=bins.map((count,i)=>{
    if(!count)return null
    const x=Math.floor(i/4),y=i%4,h=count*scale
    const d=ribbon(left[x],right[y],h);left[x]+=h;right[y]+=h
    return <path key={i} d={d} fill={color(x,y)} opacity={current===i?.91:.24}
      onClick={()=>choose(i)} onPointerEnter={e=>{if(e.pointerType==='mouse')choose(i)}}><title>{labels[x]} to {labels[y]} · {n(count)} simulated viewers</title></path>
  })
  return <>
    <div className="flow-top">
      <div><h2>Who changed course?</h2><p>{n(changed)} of {n(total)} simulated viewers ended in a different category.</p></div>
      <select aria-label="Viewing style" value={segment} onChange={e=>{setSegment(+e.target.value);choose(6)}}>
        <option value={-1}>All viewing styles</option>{data.labels.map((l,i)=><option value={i} key={l}>{l}</option>)}
      </select>
    </div>
    <div className="flow-summary">
      {[[up,'Moved up','#d0fc38'],[changed-up-reach,'Moved down','#b6c9fa'],[reach,'One cut only','#aab3c5'],[total-changed,'Unchanged','#f1f2f4']].map(([count,label,ink])=>
        <span key={label}><strong style={{color:String(ink)}}>{n(+count)}</strong>{label}</span>)}
    </div>
    {!active?<p>Every viewer kept the same category for this filter. Try another viewing style.</p>:
    <div className="flow-body">
      <div className="flow-viz">
        <div className="line space"><div className="eyebrow">A · Original</div><ArrowRight size={15}/><div className="eyebrow">B · Revised</div></div>
        <svg viewBox="0 0 526 370" aria-label="Matched simulated viewers whose strongest action differed between cuts. Use the path selector to inspect any group.">
          {paths.map((p,i)=>i!==current?p:null)}{paths[current]}
          {[a,b].map((counts,k)=>outcomes.map(i=>{
            const y=(k?end:start)[i],h=scale*counts[i],X=k?435:91
            return <g key={k+'-'+i} opacity={counts[i]?1:.4}>
              <title>{names[i]}</title>
              <rect x={k?416:104} y={y} height={Math.max(h,1)} width="6" fill={palette[i]} rx="1"/>
              <text x={X} textAnchor={k?'start':'end'} y={y+h/2-3}>{labels[i]}</text>
              <text x={X} className="flow-count" textAnchor={k?'start':'end'} y={y+h/2+16}>{n(counts[i])}</text>
            </g>
          }))}
        </svg>
        <p className="note">Only changed viewers are shown. Band width counts viewers. Each cut uses the strongest recorded response across all exposures. Engagement means like, save, comment or share.</p>
      </div>
      <div className="flow-inspector">
        <div className="line space"><div className="eyebrow">Trace a change</div><ChevronsRight size={17}/></div>
        <select aria-label="Change in response" value={current} onChange={e=>choose(+e.target.value)}>
          {options.map(o=><option value={o.i} key={o.i}>{labels[o.x]} → {labels[o.y]} · {n(o.count)}</option>)}
        </select>
        {example&&<div key={example.id} className="flow-detail">
          <div className="line space">
            <div><h3>Viewer #{example.id}</h3><small>{data.labels[data.agents[example.id][0]]}</small></div>
            <span className="line">
              <button className="icon" aria-label="Previous example" disabled={sample.length<=1} onClick={()=>next((index+sample.length-1)%sample.length)}><ChevronLeft/></button>
              <small>{index%sample.length+1}/{sample.length}</small>
              <button className="icon" aria-label="Next example" disabled={sample.length<=1} onClick={()=>next((index+1)%sample.length)}><ChevronRight/></button>
            </span>
          </div>
          {exposures(example.a,'A · Original')}
          {exposures(example.b,'B · Revised')}
          <p className="note">One matched simulation. Watch probabilities come from the model at that exposure. Previews sample up to three viewers per transition and viewing style.</p>
        </div>}
      </div>
    </div>}
  </>
}

export function Paths({trial,seed,population}:{trial:string,seed:number,population:number}){
  const [open,show]=useState(false),[data,set]=useState<PathData>(),[error,fail]=useState('')
  const dialog=useRef<HTMLDialogElement>(null)
  const url='/api/paths/'+encodeURIComponent(trial)
  useEffect(()=>{
    if(!open)return
    const d=dialog.current!
    d.showModal()
    document.querySelectorAll('.pair video').forEach(v=>(v as HTMLVideoElement).pause())
    let live=true
    if(!data)request<PathData>(url).then(value=>{if(live)set(value)}).catch(e=>{if(live)fail(errorText(e))})
    return ()=>{live=false;d.close()}
  },[open])
  return <><button className="flow-trigger" data-testid="paths" onClick={()=>{fail('');show(true)}}>
    <Workflow size={15}/>Trace {n(population)} simulated viewers<ArrowUpRight size={14}/>
  </button>
  {open&&createPortal(<dialog className="flow-modal" aria-label="Audience paths" ref={dialog} onCancel={()=>show(false)} onClick={e=>{if(e.target===e.currentTarget)show(false)}}>
    <div className="flow-inner">
      <div className="line space"><div className="eyebrow"><span className="spark"/>Audience paths · Default model · Seed {seed}</div><button className="icon" aria-label="Close audience paths" onClick={()=>show(false)}><X/></button></div>
      {error?<p role="alert">{error}</p>:!data?<div className="flow-loading"><LoaderCircle className="spin" size={20}/> Matching the two event traces…</div>:<>
        <Flow data={data}/>
        <div className="flow-foot"><span>Identical starting population · Synthetic behavior</span><a className="link" href={url} download="audience-paths.json">Export data <Download size={14}/></a></div>
      </>}
    </div>
  </dialog>,document.body)}</>
}
