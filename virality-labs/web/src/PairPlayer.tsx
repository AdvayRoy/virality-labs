import { AlignStartVertical, Maximize2, Minimize2, Pause, Play, RotateCcw, Volume2, VolumeX } from 'lucide-react'
import { useEffect, useRef, useState, type KeyboardEvent } from 'react'
import type {Note} from './Review'
import { pad, type Asset } from './api'
import './pair.css'

type Cut = 0 | 1
type View = 'both' | Cut
type Props = { jump?:Note, original: Asset, after: Asset, fail: (s:string)=>void }
const cuts = [0,1] as const
const names = ['A','B']

function timecode(seconds:number){
  const ms=Math.max(0,Math.round(seconds*1000))
  return pad(Math.floor(ms/60000))+':'+pad(Math.floor(ms/1000)%60)+'.'+pad(ms%1000,3)
}

// A constant offset is meaningful only for a single, unit-speed retained span.
// Allow a frame of encoder rounding. Never infer an edit from duration alone.
function retainedSpan(a:Asset,b:Asset){
  const segments=b.edit?.segments
  if(b.parent_id!==a.id||segments?.length!==1)return
  const {start,end,speed=1}=segments[0]
  const tolerance=1/Math.max(1,Math.min(a.features.fps,b.features.fps))+.002
  if(speed!==1||!Number.isFinite(start)||!Number.isFinite(end)||start<=0||start>=end||
    end>a.features.duration+tolerance||Math.abs(end-start-b.features.duration)>tolerance)return
  return {start,end}
}

export function PairPlayer({original,after,fail,jump}:Props){
  const assets=[original,after]
  const span=retainedSpan(original,after)
  const media=useRef<(HTMLVideoElement|null)[]>([])
  const [view,setView]=useState<View>('both')
  const [aligned,setAligned]=useState(false)
  const [playing,setPlaying]=useState(false)
  const [time,setTime]=useState(0)
  const [audio,setAudio]=useState<Cut>(original.features.has_audio?0:1)
  const [muted,setMuted]=useState(false)
  const head=useRef(0), generation=useRef(0), resumeDrag=useRef(false)
  const [lengths,setLengths]=useState(()=>assets.map(a=>a.features.duration))
  const together=view==='both'
  const audible=together?audio:view
  const hasSound=assets[audible].features.has_audio

  function layout(mode:View,match:boolean){
    const offset=mode==='both'&&match&&span?span.start:0
    const common=Math.min(lengths[1],Math.min(lengths[0],span?.end??lengths[0])-offset)
    const lengthsHere=offset?[common,common]:lengths
    // Drive the opening comparison from the longer cut. The shorter one holds
    // its own last frame. Aligned mode ends at the end of the shared material.
    const master=mode==='both'?(lengthsHere[0]>=lengthsHere[1]?0:1):mode
    return {mode,offset,master,duration:lengthsHere[master],spans:lengthsHere}
  }
  const track=layout(view,aligned)
  function show(t:number){head.current=t;setTime(t)}
  function seek(t:number,g=track){
    t=Math.min(g.duration,Math.max(0,t))
    for(const i of cuts){
      const v=media.current[i]
      if(!v||(g.mode!=='both'&&g.mode!==i))continue
      const target=Math.min(g.spans[i],t)+(i===0?g.offset:0)
      if(Math.abs(v.currentTime-target)>.0005)v.currentTime=target
    }
    show(t)
  }
  function stop(){
    generation.current++
    media.current.forEach(v=>v?.pause())
    setPlaying(false)
  }
  function play(g=track){
    const token=++generation.current
    seek(head.current>=g.duration-.0005?0:head.current,g)
    const pending:Promise<void>[]=[]
    for(const i of cuts){
      const v=media.current[i]
      if(!v||(g.mode!=='both'&&g.mode!==i)||head.current>=g.spans[i])continue
      pending.push(v.play())
    }
    setPlaying(true)
    Promise.all(pending).catch(()=>{
      if(token!==generation.current)return
      stop()
      fail('Playback was interrupted. Try again, or expand one cut to review it separately.')
    })
  }
  function toggle(){
    if(!playing){play();return}
    const leader=media.current[track.master]
    const t=leader?leader.currentTime-(track.master===0?track.offset:0):head.current
    stop();seek(t)
  }
  function chooseAlignment(match:boolean){
    if(match===aligned)return
    const g=layout('both',match)
    stop();setAligned(match);seek(0,g)
    if(playing)play(g)
  }
  function chooseView(i:Cut){
    const next=together?i:'both'
    const absolute=media.current[i]?.currentTime??0
    const g=layout(next,aligned)
    stop();setView(next);seek(absolute-(i===0?g.offset:0),g)
  }
  useEffect(()=>{
    if(!jump)return
    stop();setView(jump.cut);setAligned(false);setAudio(jump.cut)
    seek(jump.at,layout(jump.cut,false))
    const v=media.current[jump.cut]
    if(v&&matchMedia('(max-width: 780px)').matches)v.scrollIntoView({block:'center'})
  },[jump])
  function key(e:KeyboardEvent<HTMLElement>){
    if(e.target instanceof Element&&e.target.closest('button'))return
    if(e.ctrlKey||e.altKey||e.metaKey)return
    if(e.key===' '){e.preventDefault();toggle();return}
    if(!['ArrowLeft','ArrowRight','Home','End'].includes(e.key))return
    e.preventDefault();stop()
    const step=e.shiftKey?1:1/Math.max(1,assets[track.master].features.fps)
    seek(e.key==='Home'?0:e.key==='End'?track.duration:head.current+(e.key==='ArrowLeft'?-step:step))
  }

  useEffect(()=>{
    if(!playing)return
    const token=generation.current
    const {master,offset,duration,spans}=track
    const leader=media.current[master]!
    const follower=together?media.current[1-master]:null
    let frame=0
    const update=()=>{
      if(generation.current!==token)return
      const t=Math.max(0,leader.currentTime-(master===0?offset:0))
      if(leader.ended||t>=duration){stop();seek(duration);return}
      if(leader.paused){stop();seek(t);return}
      if(follower){
        const last=spans[1-master]
        if(t>=last){
          if(!follower.paused)follower.pause()
          if(!follower.seeking&&Math.abs(follower.currentTime-last)>.001)follower.currentTime=last
        }else if(!leader.seeking&&!follower.seeking&&Math.abs(follower.currentTime-t)>.075){
          follower.currentTime=t
        }
      }
      show(t)
      frame=requestAnimationFrame(update)
    }
    frame=requestAnimationFrame(update)
    return ()=>cancelAnimationFrame(frame)
    // Time updates do not change the playback geometry.
  },[playing,view,aligned,lengths])
  useEffect(()=>()=>{generation.current++},[])

  const percent=(t:number)=>100*t/track.duration+'%'
  const label=(playing?'Pause ':'Play ')+(together?'both':names[view])
  return <section className="pair pair-review" aria-label="Video comparison" onKeyDown={key}>
    <div className={'films review-films'+(together?'':' solo')}>
      {cuts.map(i=>{
        const a=assets[i]
        const stamp=Math.min(time,track.spans[i])+(i===0?track.offset:0)
        const ended=time>=track.spans[i]&&track.spans[i]<track.duration
        return <div key={a.id} className="review-cut" hidden={!together&&view!==i}>
          <div className="review-caption">
            <span className="eyebrow">{i?'B · Revised':'A · Original'}</span>
            <small>{timecode(stamp)} <span>/ {timecode(lengths[i])}</span></small>
            <button className="icon" aria-label={together?'View '+names[i]+' alone':'Back to both cuts'}
              title={together?'View this cut alone':'Show both cuts'} onClick={()=>chooseView(i)}>
              {together?<Maximize2/>:<Minimize2/>}
            </button>
          </div>
          <div className="review-screen">
            <video ref={el=>{media.current[i]=el}} aria-label={i?'Revised cut':'Original cut'}
              src={a.url} playsInline muted={muted||i!==audible} preload="auto"
              poster={a.features.keyframes[0]?.url} onLoadedData={e=>e.currentTarget.removeAttribute('poster')}
              onLoadedMetadata={e=>{
                const end=e.currentTarget.duration
                if(end>0&&Number.isFinite(end)&&end<lengths[i])setLengths(prev=>prev.map((v,j)=>j===i?Math.min(v,end):v))
              }} onError={()=>fail('Cut '+names[i]+' could not be played. Try the other cut or download the video.')}/>
            <button aria-label={(playing?'Pause':'Play')+' from cut '+names[i]} onClick={toggle}>
              {ended&&<span>End of {names[i]}</span>}
            </button>
          </div>
        </div>
      })}
    </div>
    <div className="review-controls">
      <div className="review-timeline">
        {cuts.map(i=>(together||view===i)&&<div key={i} className={'rail rail-'+i} style={{width:percent(track.spans[i])}}>
          <div style={{width:100*Math.min(1,time/track.spans[i])+'%'}}/>
        </div>)}
        <i style={{left:percent(time)}}/>
        <input type="range" aria-label="Review timeline" min={0} max={track.duration} step="any"
          value={time} aria-valuetext={timecode(time)+' of '+timecode(track.duration)}
          title="Left and right step one frame. Hold Shift for one second."
          onPointerDown={e=>{resumeDrag.current=playing;e.currentTarget.setPointerCapture(e.pointerId);stop()}}
          onChange={e=>{if(playing)stop();seek(e.target.valueAsNumber)}}
          onPointerUp={()=>{if(resumeDrag.current&&head.current<track.duration)play();resumeDrag.current=false}}
          onPointerCancel={()=>{resumeDrag.current=false}}/>
      </div>
      <div className="review-bar">
        <div className="review-buttons">
          <button className="secondary review-toggle" onClick={toggle}>
            {playing?<Pause size={14} fill="currentColor"/>:<Play size={13} fill="currentColor"/>}{label}
          </button>
          <button className="icon" aria-label="Reset playback" title="Reset playback" onClick={()=>{stop();seek(0)}}><RotateCcw/></button>
        </div>
        {together&&span&&<div className="review-modes" role="group" aria-label="Playback alignment">
          <button aria-label="Compare openings" aria-pressed={!aligned} onClick={()=>chooseAlignment(false)}>Openings</button>
          <button aria-label="Align frames" aria-pressed={aligned} onClick={()=>chooseAlignment(true)}
            title={'Align retained footage. A starts at '+span.start.toFixed(3)+'s.'}>
            <AlignStartVertical size={14}/>Align frames <small>+{span.start.toFixed(3)}s</small>
          </button>
        </div>}
        <div className="review-audio" role="group" aria-label="Audio source">
          <button className="icon" disabled={!hasSound} aria-label={muted?'Unmute audio':'Mute audio'}
            title={!hasSound?'No audio':muted?'Unmute audio':'Mute audio'} onClick={()=>setMuted(!muted)}>
            {muted||!hasSound?<VolumeX/>:<Volume2/>}
          </button>
          {together&&cuts.map(i=><button key={i} className="audio-channel" disabled={!assets[i].features.has_audio}
            aria-label={'Listen to '+names[i]} aria-pressed={!muted&&audible===i} title={'Listen to '+names[i]}
            onClick={()=>{setAudio(i);setMuted(false)}}>{names[i]}</button>)}
        </div>
      </div>
    </div>
  </section>
}
