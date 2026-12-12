import {useEffect,useMemo,useRef,useState} from 'react'
import {pct,type Asset} from './api'
import {cues} from './postBrief'
import './signals.css'

type Sample={t:number,end?:number,text:string,level?:number}
type Track={label:string,values:Sample[]}

function tracks(a:Asset):Track[]{
  if(a.source_post){
    const c=cues(a.source_post.record)
    return ['Speech','Screen text'].map(label=>({label,values:c.filter(v=>v.kind===label).map(v=>({t:v.at,end:v.end,text:v.text}))}))
  }
  const f=a.features
  return (['motion',f.has_audio?'audio':'brightness'] as const).map(k=>({
    label:k==='motion'?'Frame motion':k==='audio'?'Audio energy':'Brightness',
    values:f.timeline.map(v=>({t:v.time,level:v[k],text:pct(v[k],1)}))
  }))
}

// Every path joins a specific source timestamp to its measured value or excerpt.
// The current playback cursor and the actual sample times share one time scale.
function Lane({track,time,end,side,seek,w,h}:{track:Track,time:number,end:number,side:number,seek:(at:number)=>void,w:number,h:number}){
  const {label,values}=track
  if(!values.length)return null
  const sampled=values[0].level!=null
  const active=values.findLastIndex(v=>v.t<=time+.001)
  const slots=Math.max(1,Math.min(4,Math.floor((h-100)/81)))
  const from=Math.min(Math.max(0,active-1),Math.max(0,values.length-slots))
  const displayed=values.slice(from,from+slots)
  const y=(t:number)=>100*Math.min(1,Math.max(0,t/end))
  const level=values[Math.max(active,0)].level
  const current=values[active]
  const plot=values.map(v=>[100-95*(v.level??0),y(v.t)].join(',')).join(' ')
  const selected=active>=0?active-from:0
  return <div className={'sig-lane sig-'+side} style={{width:w}} data-testid={'signal-'+side}>
    <div className="sig-name">{label} <small>{values.length}</small></div>
    <div className="sig-track">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
        <path stroke="#ffffff38" fill="none" d="M99 0V100"/>
        {sampled?<polyline points={plot} fill="none" stroke="currentColor" strokeOpacity=".7"/>:
          values.map((v,j)=><path key={j} stroke="currentColor" strokeOpacity={j===active?1:.5} d={'M86 '+y(v.t)+'H100'}/>)}
        {!sampled&&displayed.map((v,j)=>{
          const a=100*(j+.5)/displayed.length,b=y(v.t)
          return <path key={j} fill="none" stroke="currentColor" strokeOpacity={j===selected?1:.28} d={'M0 '+a+'C42 '+a+' 61 '+b+' 99 '+b}/>
        })}
        <path d={'M0 '+y(time)+'H100'} stroke="#fff" strokeOpacity=".84" strokeDasharray="3 3"/>
      </svg>
      <button className="sig-seek" aria-label={'Seek by '+label} title="Jump to source time" onClick={e=>{
        const box=e.currentTarget.getBoundingClientRect()
        const to=e.detail?(e.clientY-box.top)*end/box.height:time
        const nearest=values.reduce((best,v)=>Math.abs(v.t-to)<Math.abs(best.t-to)?v:best)
        seek(nearest.t)
      }}/>
      <i style={{top:y(time)+'%'}}/>
      <div className="sig-list">
        {sampled?<div className="sig-value"><b>{level==null?'—':pct(level,1)}</b>
          <small>{current?.t.toFixed(2)}s sample</small>
          <button onClick={()=>seek(values.reduce((a,b)=>(a.level??0)>(b.level??0)?a:b).t)}>Jump to peak ↗</button></div>:
          displayed.map((v,j)=><button key={v.t+'-'+j} data-active={active===j+from} title={v.text} onClick={()=>seek(v.t)}>
            <small>{v.t.toFixed(2)}s {v.end!=null?'– '+v.end.toFixed(2)+'s':''}</small>
            <span dir="auto">{v.text}</span>
          </button>)}
      </div>
    </div>
    <div className="sig-caption">{sampled?'Measured locally':'Oriane · '+(side?'OCR':'Transcript')}</div>
  </div>
}
export function SignalField({asset,time,seek}:{asset:Asset,time:number,seek:(s:number)=>void}){
  const el=useRef<HTMLDivElement>(null)
  const [size,resize]=useState([0,0])
  const rows=useMemo(()=>tracks(asset),[asset])
  useEffect(()=>{
    const obs=new ResizeObserver(([v])=>resize([v.contentRect.width,v.contentRect.height]))
    obs.observe(el.current!);return ()=>obs.disconnect()
  },[])
  const [w,h]=size
  const rail=Math.floor((w-h*(asset.source_post?9/16:asset.features.width/asset.features.height))/2)
  return <div className="signal-field" ref={el}>
    {rail>=151&&h>230&&rows.map((r,i)=><Lane key={r.label} track={r} time={time} side={i} w={rail} h={h} end={asset.features.duration} seek={seek}/>)}
  </div>
}
