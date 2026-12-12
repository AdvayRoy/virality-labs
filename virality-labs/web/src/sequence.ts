import {type Asset} from './api'
import {cues} from './postBrief'

export type Clip={start:number,end:number,speed:number}
export type Advice={segments:Clip[],rationale:string}
export const duration=(c:Clip)=>(c.end-c.start)/c.speed
export const total=(items:Clip[])=>items.reduce((sum,c)=>sum+duration(c),0)
export const key=(a:Asset)=>'virality.sequence.v1.'+a.id
export const round=(n:number)=>Number(n.toFixed(3))
export function loadClips(a:Asset){
  try{
    const clips=JSON.parse(localStorage.getItem(key(a))||'null')
    if(Array.isArray(clips)&&clips.length&&clips.length<=32&&clips.every(c=>
      c&&Number.isFinite(c.start)&&Number.isFinite(c.end)&&c.start>=0&&c.end<=a.features.duration&&c.end-c.start>.09999&&
      [0.5,1,1.25,1.5,2].includes(c.speed)&&(!a.reference_only||c.speed===1)
    ))return clips as Clip[]
  }catch{/* Use the source when local storage is unavailable. */}
  return [{start:0,end:a.reference_only?a.features.duration:Math.min(120,a.features.duration),speed:1}]
}

export function cuePlan(a:Asset,mode:string):Advice{
  const post=a.source_post!,full=a.features.duration
  const markers=cues(post.record).filter(c=>c.at>=.3&&c.at<full-1&&c.text.length>=5)
  const talk=markers.filter(c=>c.kind==='Speech')
  if(mode==='tighten'){
    const c=talk[0]??markers[0]
    if(!c)throw Error('No later cue was returned. Select your own start in the timeline.')
    return {segments:[{start:c.at,end:full,speed:1}],rationale:'Begin at '+c.at.toFixed(2)+'s, the next indexed '+c.kind.toLowerCase()+' cue. Listen for a clipped sentence before keeping this start.'}
  }
  if(mode==='fast'){
    const starts=talk.filter(c=>c.at<full-.75).slice(0,3)
    if(starts.length<2)throw Error('Two later speech cues are needed for this sequence.')
    const segments=starts.map(c=>({start:c.at,end:Math.min(c.end??c.at+3,c.at+3,full),speed:1})).filter(c=>duration(c)>=.5)
    if(segments.length<2)throw Error('The supplied excerpts are too short to combine.')
    return {segments,rationale:'Preview up to three seconds of each of the next spoken passages. Check whether the shortened sequence still makes sense.'}
  }
  const candidates=markers.filter(c=>c.at>=3&&c.at<full-3.1)
  const c=candidates.find(v=>v.kind==='Screen text'&&talk.some(t=>Math.abs(t.at-v.at)<1.5))??candidates[0]
  if(!c)throw Error('No indexed cue with three seconds of footage remaining.')
  return {segments:[{start:c.at,end:c.at+3,speed:1},{start:0,end:c.at,speed:1},{start:c.at+3,end:full,speed:1}],
    rationale:'Move the three seconds at '+c.at.toFixed(2)+'s to the front. Oriane found '+c.kind.toLowerCase()+' there. The rest of the sequence keeps its order.'}
}

export function exportClipPlan(a:Asset,items:Clip[]){
  const data={source:a.name,sha256:a.sha256||undefined,source_post:a.source_post?.record.url,source_duration:a.features.duration,
    time_unit:'seconds',duration:round(total(items)),segments:items,format:'Virality Labs timeline 1',reference_only:!!a.reference_only}
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  const node=document.createElement('a')
  node.href=url;node.download='Virality-Labs-timeline.json';node.click();setTimeout(()=>URL.revokeObjectURL(url),15000)
}
