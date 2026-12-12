import {useState} from 'react'
import {ArrowUpRight, BrainCircuit, Crosshair} from 'lucide-react'
import {n,pct,type Asset} from './api'
import {cues} from './postBrief'

export function ModelInspector({asset:a}:{asset:Asset}){
 const f=a.features,r=a.source_post?.record,prior=a.prior
 const rows=r?cues(r):[]
 const evidence=prior?.reference_count??a.reference_trial?.reference_count??0
 const entries=r?[['Speech cues',rows.filter(v=>v.kind==='Speech').length],['Text cues',rows.filter(v=>v.kind==='Screen text').length],['Word count',a.reference_trial?.word_count??'—']]:
   [['Opening activity',f.hook.toFixed(3)],['Mean motion',pct(f.motion)],['Mean light',pct(f.brightness)],['Sound energy',f.has_audio?pct(f.audio_energy):'No audio'],['Scene changes',f.cut_rate.toFixed(2)+'/s']]
 return <section className="cr-model" data-testid="model-inspector">
  <div className="cr-sub"><BrainCircuit size={14}/>NEURASCOPE · Original</div>
  <h3>Optimise for the human brain.</h3>
  <p>We model the choice to keep watching. A viewer’s preferences, memory, prior exposures and the source of a recommendation all affect that choice.</p>
  <dl>{[...entries,['Oriane references',n(evidence)]].map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>
  <p>{r?'This trial uses post metadata. Audio, light, motion and opening activity are unknown. Upload your own video to measure them.':'Opening activity combines motion (55%), scaled contrast (25%) and audio energy (20%) over the first two seconds. These are model assumptions.'}</p>
  <p>{evidence?'Comparable posts inform the engagement baseline.':'This run has no eligible post baseline and uses assumed rates.'} We do not measure your viewers’ brain activity.</p>
  <a href="/science#regions" target="_blank" rel="noreferrer">Explore the fMRI experiment <ArrowUpRight size={13}/></a>
 </section>
}

export function Waveform({values,mirror=false}:{values:number[],mirror?:boolean}){
 if(!values.length)return null
 const path=values.map((v,i)=>[100*(i+.5)/values.length,Math.max(0,Math.min(1,v))])
 const top=path.map(([x,v])=>x+','+(mirror?50-47*v:98-95*v)).join(' ')
 const base=mirror?'100,50 '+path.slice().reverse().map(([x,v])=>x+','+(50+47*v)).join(' ')+' 0,50':'100,100 0,100'
 return <svg className="cr-envelope" viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">
  <polygon points={(mirror?'0,50 ':'0,100 ')+top+' '+base} fill="currentColor" opacity={mirror?.62:.22}/>
  <polyline points={top} fill="none" stroke="currentColor" strokeWidth="1" vectorEffect="non-scaling-stroke"/>
  {mirror&&<path d="M0 50H100" stroke="currentColor" strokeWidth="1" vectorEffect="non-scaling-stroke"/>}
 </svg>
}

export function ClockEntry({pos,len,seek,format}:{pos:number,len:number,seek:(s:number)=>void,format:(s:number)=>string}){
 const [value,set]=useState<string|null>(null)
 if(value===null)return <button className="cr-time" aria-label="Go to sequence time" title="Go to time in seconds" onClick={()=>set(pos.toFixed(3))}><Crosshair size={12}/>{format(pos)} <span>/ {format(len)}</span></button>
 return <input className="cr-time-entry" aria-label="Go to seconds" type="number" autoFocus min="0" step=".001" max={len} value={value} onFocus={e=>e.target.select()} onChange={e=>set(e.currentTarget.value)} onBlur={()=>set(null)}
   onKeyDown={e=>{if(e.key==='Enter'&&value.trim()&&Number.isFinite(+value)){seek(Math.max(0,Math.min(len,+value)));set(null)}else if(e.key==='Escape')set(null)}}/>
}
