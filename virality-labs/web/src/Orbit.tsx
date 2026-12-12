import {createElement,useEffect,useState} from 'react'
import {ArrowUpRight,ChevronLeft,ChevronRight,Pause,Play,Users,Share2} from 'lucide-react'
import {n,request,type Counts} from './api'
import type {Post} from './Surprise'

export type Examples={points:number,posts:number,fields:Record<string,number>,clips:Post[]}
type Preview={stats:Counts[],first:string,population:number}
function Replay({replay,paused,step}:{replay:Preview,paused:boolean,step:React.Dispatch<React.SetStateAction<number>>}){
  useEffect(()=>{
    if(matchMedia('(prefers-reduced-motion: reduce)').matches){step(replay.stats.length);return}
    if(paused)return
    const id=setInterval(()=>step(t=>t>=replay.stats.length+6?1:t+1),250)
    return ()=>clearInterval(id)
  },[paused,replay,step])
  return null
}

export function Orbit({clips,index,choose,open}:{clips:Post[],index:number,choose:(i:number)=>void,open:()=>void}){
  const [replay,set]=useState<Preview>(),[tick,step]=useState(1),[paused,pause]=useState(false)
  const [broken,hide]=useState(false)
  useEffect(()=>{
    let active=true
    set(undefined);hide(false);step(1)
    request<Preview>('/api/preview/'+index).then(p=>{if(active)set(p)}).catch(()=>{})
    return ()=>{active=false}
  },[index])
  const r=clips[index].record,stats=replay?.stats[Math.min(tick,replay.stats.length)-1]
  const adjacent=(i:number)=>(i+clips.length)%clips.length
  const trend=replay?.stats.map(s=>s.reached)??[]
  const line=trend.slice(0,tick).map((v,i)=>[i*4,29-27*v/trend[trend.length-1]].join(',')).join(' ')
  return <div className={'orbit'+(paused?' orbit-still':'')} aria-label="Oriane video and simulated audience replay">
    <div className="orb-stage">
      {replay&&<Replay key={index} replay={replay} paused={paused} step={step}/>}
      {createElement('cortex-view',paused?{paused:''}:{})}
      <a className="brain-label" href="/science#regions">Anatomical model · Explore the fMRI study <ArrowUpRight size={13}/></a>
      <button className="brain-source" onClick={open} aria-label={'Watch @'+r.creator+' and inspect this example'}>
        {r.thumbnail&&!broken&&<img referrerPolicy="no-referrer" src={r.thumbnail} alt="" onError={()=>hide(true)}/>}
        <span><small>Oriane · {r.duration}s</small>@{r.creator}</span><Play size={14} fill="currentColor"/>
      </button>
      {stats&&<>
        <div className="orb-float orb-reach"><span><Users/>Simulated reach</span><b>{n(stats.reached)}</b>
          <svg viewBox="0 0 94 30"><polyline fill="none" stroke="currentColor" strokeWidth="2" points={line}/></svg>
        </div>
        <div className="orb-float orb-share"><span><Share2/> Simulated shares</span><b>{n(stats.shares)}</b>
          <span className="orb-ticks">{trend.map((_,i)=><i key={i} className={i<tick?'on':''}/>)}</span>
        </div>
      </>}
    </div>
    <div className="orb-console">
      <button className="icon" disabled={!replay} aria-label={paused?'Resume preview':'Pause preview'} onClick={()=>pause(!paused)}>{paused?<Play fill="currentColor"/>:<Pause fill="currentColor"/>}</button>
      <button onClick={open}>Oriane trial <ArrowUpRight size={14}/></button>
      <button className="icon" onClick={()=>choose(adjacent(index-1))} aria-label="Previous video"><ChevronLeft/></button>
      <span>0{index+1} / 0{clips.length}</span>
      <button className="icon" onClick={()=>choose(adjacent(index+1))} aria-label="Next video"><ChevronRight/></button>
    </div>
  </div>
}
