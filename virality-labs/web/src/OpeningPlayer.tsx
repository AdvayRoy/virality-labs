import {useEffect,useRef,useState} from 'react'
import {ArrowRight,ArrowUpRight,ChevronDown,Pause,Play,RotateCcw,Scissors,Upload} from 'lucide-react'
import {cues,excerpt,handle,stamp,thumbnail,tiktok,type Post} from './postBrief'
import './openingPlayer.css'

type Props={post:Post,upload:()=>void,open:()=>void}
type Phase='idle'|'loading'|'starting'|'playing'|'paused'|'done'|'blocked'|'failed'
type WindowCut={start:number,armed:boolean}
const origin='https://www.tiktok.com',span=3
const seconds=(s:number)=>s.toFixed(2)+'s'

export function OpeningPlayer(props:Props){
  return <Preview key={props.post.record.id} {...props}/>
}

function Preview({post,upload,open}:Props){
  const r=post.record,all=cues(r),duration=r.duration??0
  const alternate=all.filter(c=>c.at>=span&&c.at+span<=duration&&c.text.length>=4&&/\p{L}/u.test(c.text))
  const [picked,pick]=useState(Math.max(0,alternate.findIndex(c=>c.kind==='Speech')))
  const [side,change]=useState(0)
  const [phase,setPhase]=useState<Phase>('idle')
  const [elapsed,setElapsed]=useState(0)
  const [broken,setBroken]=useState(false)
  const [manual,hint]=useState(false)
  const player=useRef<HTMLIFrameElement>(null),ready=useRef(false)
  const active=useRef<WindowCut|null>(null)
  const cover=thumbnail(r.thumbnail),link=tiktok(r.url),embed=tiktok(post.embed_url,true)
  const first=all.find(c=>c.at<span),second=alternate[picked],start=side?second.at:0
  const running=phase==='playing',loaded=!['idle','failed'].includes(phase)
  const percent=(x:number)=>100*x/(duration||1)+'%'

  function send(type:string,value?:number){
    player.current?.contentWindow?.postMessage({'x-tiktok-player':true,type,value},origin)
  }
  function play(from:number){
    setPhase('starting')
    send('seekTo',from)
    send('play')
  }
  function audition(i:number,at=i?second.at:0){
    change(i);setElapsed(0);hint(false)
    active.current={start:at,armed:false}
    if(ready.current)play(at)
    else setPhase('loading')
  }
  function stop(){
    send('pause');setPhase('paused')
  }
  function leave(action:()=>void){
    if(loaded){
      active.current=null;ready.current=false;send('pause')
      setElapsed(0);setPhase('idle')
    }
    action()
  }
  useEffect(()=>{
    // TikTok reports time about twice a second. Schedule the stop from its
    // last reading and cancel it whenever playback pauses, stalls or seeks.
    let stopAt=0,playing=false
    function finish(cut:WindowCut){
      if(active.current!==cut)return
      active.current=null;send('pause');setElapsed(span);setPhase('done')
    }
    function receive(e:MessageEvent){
      if(e.origin!==origin||e.source!==player.current?.contentWindow||e.data?.['x-tiktok-player']!==true)return
      const {type,value}=e.data,cut=active.current
      if(type==='onPlayerError'||type==='onError'){
        ready.current=false;active.current=null;setPhase('failed');return
      }
      if(!cut)return
      if(type==='onPlayerReady'&&!ready.current){
        ready.current=true;play(cut.start)
      }
      if(!ready.current)return
      if(type==='onStateChange'){
        playing=value===1
        if(!playing)window.clearTimeout(stopAt)
        if(playing){setPhase('playing');hint(false)}
        else if(value===2&&cut.armed)setPhase('paused')
      }
      if(type==='onCurrentTime'&&Number.isFinite(value?.currentTime)){
        const delta=value.currentTime-cut.start
        // Ignore a late time update from the previous seek until the player reaches this cut.
        if(!cut.armed&&(delta<-.25||delta>=span))return
        cut.armed=true
        window.clearTimeout(stopAt)
        if(delta>=span)finish(cut)
        else{
          setElapsed(Math.max(0,delta))
          if(playing&&delta>span-1)stopAt=window.setTimeout(()=>finish(cut),(span-delta)*1000)
        }
      }
    }
    window.addEventListener('message',receive)
    return ()=>{window.clearTimeout(stopAt);window.removeEventListener('message',receive)}
  },[])
  useEffect(()=>{
    if(phase==='loading'){
      const timeout=setTimeout(()=>setPhase('blocked'),12000)
      return ()=>clearTimeout(timeout)
    }
    if(phase==='starting'){
      const timeout=setTimeout(()=>hint(true),2200)
      return ()=>clearTimeout(timeout)
    }
  },[phase])

  const status=phase==='failed'||phase==='blocked'?'Press play in TikTok or open the original post.':
    phase==='loading'?'If prompted, press play in TikTok.':phase==='starting'?manual?'Press play in TikTok to allow playback.':'Starting preview…':
    phase==='done'?'Preview complete':phase==='playing'?'Playing '+(side?'B':'A'):phase==='paused'?'Paused':'Press play for a 3s preview'
  return <section id="opening-player" className="opx" aria-labelledby="opx-title">
    <div className="opx-head">
      <div className="eyebrow"><Scissors size={15}/>Opening editor · Preview</div>
      <h3 id="opx-title">Where would you start?</h3>
      <p>Play the first three seconds. Then try a different moment from the same TikTok.</p>
    </div>
    <div className="opx-stage">
      <div className="opx-frame">
        {loaded?<iframe title={'TikTok by '+handle(r)} ref={player} src={embed+'?autoplay=1&rel=0&description=0&music_info=0'}
          allow="autoplay; encrypted-media; fullscreen; picture-in-picture" allowFullScreen referrerPolicy="strict-origin-when-cross-origin"/>:
        <button className="opx-poster" disabled={!embed} aria-label="Play opening preview" onClick={()=>audition(side)}>
          {cover&&!broken&&<img src={cover} alt="" loading="lazy" onError={()=>setBroken(true)}/>}
          <span><Play size={25} fill="currentColor"/></span><b>{handle(r)}</b>
        </button>}
      </div>
      {link&&<a href={link} target="_blank" rel="noreferrer">{handle(r)} on TikTok <ArrowUpRight size={14}/></a>}
    </div>
    <div className="opx-tools">
      <div className="opx-cuts">
        {[first,second].map((cue,i)=>i&&!cue?null:<button key={i} disabled={!embed} aria-pressed={i===side} onClick={()=>audition(i)}>
          <span>{i?'B':'A'}</span>
          <div><small>{i?'New start':'Original'} · {seconds(i?cue!.at:0)}</small>
            <strong dir="auto">{cue?excerpt(cue.text,75):'Start of video'}</strong>
          </div>
          <Play size={16} fill="currentColor"/>
        </button>)}
      </div>
      {second&&<label className="opx-choose">
        <span>Change B</span><b>{second.kind} · {stamp(second.at)}</b><ChevronDown size={16}/>
        <select aria-label="Change the start of B" value={picked} onChange={e=>{
          const idx=Number(e.target.value)
          pick(idx);audition(1,alternate[idx].at)
        }}>
          {alternate.map((cue,i)=><option value={i} key={i}>{seconds(cue.at)} · {cue.kind} · {excerpt(cue.text,55)}</option>)}
        </select>
      </label>}
      <div className="opx-edit">
        <div className="opx-bar">
          <button aria-label={running?'Pause preview':'Play selection'} disabled={!embed} onClick={()=>{
            if(running)stop()
            else if(phase==='paused'&&active.current?.armed){setPhase('starting');send('play')}
            else audition(side)
          }}>{running?<Pause size={17} fill="currentColor"/>:<Play size={17} fill="currentColor"/>}</button>
          <button aria-label="Replay selection" disabled={!embed} onClick={()=>audition(side)}><RotateCcw size={16}/></button>
          <div role="status">{status}</div>
          <output aria-live="off">{seconds(elapsed)} / 3s</output>
        </div>
        <div className="opx-track" aria-hidden>
          {all.map((c,i)=><i key={i} style={{left:percent(c.at)}}/>)}
          {[0,second?.at].map((at,i)=>at!=null&&<b key={i} className={side===i?'selected':''} style={{left:percent(at),width:percent(span)}}/>)}
          <em style={{left:percent(start+elapsed)}}/>
        </div>
        <div className="opx-labels"><span>0s</span><span>{side?'B':'A'} · {stamp(start)} – {stamp(start+span)}</span><span>{stamp(duration)}</span></div>
      </div>
      <small className="opx-note">Ticks mark Oriane speech and screen text cues. Unmute in TikTok. The 3s stop is approximate. Upload your own file to render a cut.</small>
      <div className="opx-actions">
        <button className="primary" onClick={()=>leave(open)}>Open editor <ArrowRight size={16}/></button>
        <button className="secondary" onClick={()=>leave(upload)}><Upload size={16}/>Use your footage</button>
      </div>
    </div>
  </section>
}
