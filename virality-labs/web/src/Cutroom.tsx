import {ModelInspector,Waveform,ClockEntry} from './EditTools'
import {BrainCircuit,StepBack,StepForward,Keyboard,Repeat2,Focus} from 'lucide-react'
import {SignalField} from './SignalField'
import {useEffect,useRef,useState} from 'react'
import {Activity,ArrowRight,ArrowUpRight,AudioLines,Check,ChevronLeft,ChevronRight,Clapperboard,Copy,Download,Film,Folder,History,LoaderCircle,Maximize2,Orbit,Pause,Play,Redo2,RotateCcw,Scissors,SkipBack,SkipForward,SlidersHorizontal,Sparkles,Trash2,Undo2,Upload,Volume2,VolumeX,ZoomIn,ZoomOut} from 'lucide-react'
import {errorText,n,pad,pct,request,type Asset} from './api'
import {cues,thumbnail,handle} from './postBrief'
import {key,loadClips,total,duration,round,exportClipPlan,cuePlan,type Advice,type Clip} from './sequence'
import {useTransport} from './useTransport'
import './cutroom.css'

type Props={initial?:Clip[],clearInitial:()=>void,devin:()=>void,connected:boolean,detail?:string,link?:string,asset:Asset,busy:boolean,phase:string,render:(items:Clip[])=>void,simulate:()=>void,upload:()=>void,hasRun:boolean}
const tc=(t:number)=>pad(Math.floor(t/60))+':'+pad(Math.floor(t)%60)+'.'+pad(Math.floor(t*100+1e-5)%100)
const stamp=(t:number)=>t.toFixed(2)+'s'
function Value({name,value,save}:{name:string,value:number,save:(v:number)=>void}){
  const [v,set]=useState(String(round(value)))
  useEffect(()=>set(String(round(value))),[value])
  return <label>{name}<input aria-label={name} type="number" step=".01" min="0" value={v} onChange={e=>set(e.target.value)}
    onBlur={()=>{set(String(round(value)));if(v!==''&&Number(v)!==value)save(Number(v))}}
    onKeyDown={e=>{if(e.key==='Enter')e.currentTarget.blur()}}/></label>
}

export function Cutroom({initial,clearInitial,devin,connected,detail,link,asset:a,busy,phase,render,simulate,upload,hasRun}:Props){
  const [items,change]=useState(()=>loadClips(a)),[past,stash]=useState<{items:Clip[],i:number}[]>([]),[future,redo]=useState<{items:Clip[],i:number}[]>([])
  const [field,display]=useState(true),[panel,inspect]=useState('Assistant')
  const [shortcuts,help]=useState(false),[loop,repeat]=useState(false)
  const [focusMode,isolate]=useState(false)
  const panelTop=useRef<HTMLDivElement>(null)
  useEffect(()=>{panelTop.current?.scrollTo(0,0)},[panel])
  const [zoom,scale]=useState(1),[muted,mute]=useState(false),[warn,alert]=useState('')
  const [advice,offer]=useState<Advice>(),[working,work]=useState(false),[mode,choose]=useState('')
  const [tab,select]=useState('Media'),[saved,mark]=useState(false)
  const stage=useRef<HTMLDivElement>(null),drag=useRef(-1),scroll=useRef<HTMLDivElement>(null)
  const r=a.source_post?.record,remote=!!a.reference_only,f=a.features
  const end=remote?f.duration:Math.min(120,f.duration)
  const lines=r?cues(r):[],frames=f.keyframes,len=total(items)
  const {video,frame,mounted,play,message,i,time,pos,toggle,cue,seek}=useTransport(items,remote,loop)
  const item=items[i],tip=lines.filter(c=>c.at<=time).at(-1)
  const title=r?handle(r):a.name
  const source=[{start:0,end,speed:1}]
  const cover=r?thumbnail(r.thumbnail):undefined
  const startAt=(idx:number)=>cue(idx,items[idx].start)
  const wave=f.timeline
  const step=(sign:number)=>seek(Math.min(len,Math.max(0,pos+sign*(remote?.25:1/Math.max(1,f.fps)))))
  const clipAt=(edge:'start'|'end')=>modify({[edge]:round(time)})
  const tickStep=[.01,.02,.05,.1,.2,.25,.5,1,2,5,10,15,20,30,60,120,300].find(x=>x>=len/(10*zoom))??300
  const tickCount=Math.ceil(len/tickStep)
  const rulerSeek=(e:React.PointerEvent<HTMLDivElement>)=>{
    const b=e.currentTarget.getBoundingClientRect()
    seek(Math.max(0,Math.min(len,len*(e.clientX-b.left)/b.width)))
  }
  const canSplit=items.length<32&&time-item.start>=.1&&item.end-time>=.1
  const changed=items.length>1||item.start!==0||item.end!==end||item.speed!==1
  const usable=remote||(len>=.999999&&len<=120.000001)
  const choices=[['tighten',remote?'Start on a later cue':'Tighten the opening'],['highlight',remote?'Lead with a later cue':'Lead with motion'],['fast',remote?'Build a speech montage':'Speed up a quiet section']]
  useEffect(()=>{try{localStorage.setItem(key(a),JSON.stringify(items));mark(true)}catch{mark(false)}},[items])
  useEffect(()=>{
    const el=scroll.current
    if(!el||zoom===1)return
    const x=el.scrollWidth*pos/len
    if(x<el.scrollLeft||x>el.scrollLeft+el.clientWidth)el.scrollLeft=x-el.clientWidth*.2
  },[i,Math.floor(pos*4),zoom])
  function apply(next:Clip[],idx=0,record=true){
    if(!next.length||next.length>32)return alert('A sequence holds 1 to 32 clips.')
    if(next.some(c=>!Number.isFinite(c.start+c.end)||c.start<0||c.end>end+.000001||c.end-c.start<.09999999))
      return alert('Keep each clip within the source and at least 0.10 seconds long.')
    alert('');offer(undefined)
    if(record){stash([...past.slice(-39),{items,i}]);redo([])}
    change(next);cue(idx,next[idx].start,false,next)
  }
  useEffect(()=>{if(initial){apply(initial);clearInitial()}},[initial])
  function undo(){if(past.length){redo([{items,i},...future]);stash(past.slice(0,-1));const prev=past.at(-1)!;apply(prev.items,prev.i,false)}}
  function forward(){if(future.length){stash([...past,{items,i}]);redo(future.slice(1));apply(future[0].items,future[0].i,false)}}
  function modify(c:Partial<Clip>){apply(items.map((v,j)=>j===i?{...v,...c}:v),i)}
  function split(){
    if(!canSplit)return
    const t=round(time)
    apply([...items.slice(0,i),{...item,end:t},{...item,start:t},...items.slice(i+1)],i+1)
  }
  function move(from:number,to:number){
    if(from<0||from===to||to<0||to>=items.length)return
    const copy=[...items];copy.splice(to,0,...copy.splice(from,1));apply(copy,to)
  }
  function focus(at:number){
    const idx=items.findIndex(c=>at>=c.start&&at<c.end)
    if(idx>=0)cue(idx,at,remote)
    else alert('This moment is outside the sequence. Restore the original or adjust the clip bounds.')
  }
  async function propose(kind:string){
    work(true);alert('');choose(kind);offer(undefined)
    try{offer(remote?cuePlan(a,kind):await request<Advice>('/api/proposal/'+a.id+'?mode='+kind))}
    catch(e){alert(errorText(e))}finally{work(false)}
  }
  useEffect(()=>{
    function keys(e:KeyboardEvent){
      if((e.target as HTMLElement)?.closest('input,select,textarea,[contenteditable]')||document.querySelector('[role=dialog],dialog[open]')||busy)return
      if(e.code==='Space'&&!(e.target as HTMLElement)?.closest('button')){e.preventDefault();toggle()}
      if(!e.metaKey&&!e.ctrlKey&&!e.altKey){
        if(e.code==='ArrowLeft'||e.code==='ArrowRight'){e.preventDefault();step(e.code==='ArrowLeft'?-1:1)}
        if(e.code==='KeyI')clipAt('start')
        if(e.code==='KeyO')clipAt('end')
        if(e.code==='KeyL')repeat(!loop)
        if(e.key==='?')help(!shortcuts)
        if(e.key==='Escape'){help(false);isolate(false)}
      }
      if((e.metaKey||e.ctrlKey)&&e.code==='KeyZ'){e.preventDefault();if(e.shiftKey)forward();else undo()}
      if(e.code==='KeyS'&&!e.metaKey&&!e.ctrlKey)split()
    }
    window.addEventListener('keydown',keys)
    return ()=>window.removeEventListener('keydown',keys)
  })
  const action=(label:string,icon:React.ReactNode,fn:()=>void,disabled=false)=><button title={label} aria-label={label} disabled={disabled} onClick={fn}>{icon}</button>
  const segments=items.map((c,j)=>({c,j,style:{width:pct(duration(c)/len,5)},samples:wave.filter(p=>p.time>=c.start&&p.time<c.end)}))
  const jump=(e:React.MouseEvent<HTMLDivElement>)=>{const b=e.currentTarget.getBoundingClientRect();seek(len*(e.clientX-b.left)/b.width)}
  return <main className={'cr'+(focusMode?' cr-focus':'')} data-testid="cutroom">
    <section className="cr-bin">
      <div className="cr-head"><Folder size={15}/>{['Media','Markers'].map(t=><button aria-pressed={tab===t} onClick={()=>select(t)} key={t}>{t}</button>)}</div>
      <div className="cr-scroll">
        {tab==='Media'?<>
          <div className="cr-source"><b>{title}</b><small>{remote?'Oriane · TikTok':f.width+' × '+f.height+' · '+round(f.fps)+' fps'} · {stamp(end)}</small></div>
          {r?<><div className="cr-asset">{cover&&<img src={cover} alt=""/>}<div><span>{n(r.views)} views</span><span>{n(r.shares)} shares</span><a href={a.reference_trial!.url} target="_blank" rel="noreferrer">Source <ArrowUpRight size={13}/></a></div></div>
            <div className="cr-sub">Indexed moments · {lines.length}</div>
            {lines.map((c,j)=><button className="cr-marker" key={j} aria-pressed={c===tip} onClick={()=>focus(c.at)}><small>{tc(c.at)} · {c.kind}</small><span dir="auto">{c.text}</span></button>)}</>:
            <><div className="cr-sub">Source frames · {frames.length}</div><div className="cr-stills">{frames.map((v,j)=>
              <button key={j} onClick={()=>focus(v.time)} aria-pressed={j===frames.findLastIndex(x=>x.time<=time)} title={'Go to '+stamp(v.time)}><img src={v.url} alt=""/><small>{tc(v.time)}</small></button>)}</div></>}
        </>:<>
          <div className="cr-sub">{remote?'Speech & screen text':'Scene boundaries'}</div>
          {remote?lines.map((l,j)=><button className="cr-marker" key={j} onClick={()=>focus(l.at)}><small>{tc(l.at)} · {l.kind}</small>{l.text}</button>):
            [0,...f.scenes.filter(v=>v>0&&v<end)].map((t,j)=><button className="cr-marker" key={j} onClick={()=>focus(t)}><small>{tc(t)}</small>{j?'Scene '+pad(j+1):'Source start'}</button>)}
          <div className="cr-sub">Sequence · {items.length} clips</div>
          {items.map((c,j)=><button className="cr-marker" key={j} aria-pressed={j===i} onClick={()=>startAt(j)}><small>{pad(j+1)} · {stamp(duration(c))}</small>{tc(c.start)} → {tc(c.end)}</button>)}
        </>}
      </div>
      <button className="cr-foot" onClick={simulate} disabled={busy}><Orbit size={15}/>{hasRun?'View':'Simulate'} original <ArrowRight size={14}/></button>
    </section>
    <section className="cr-program">
      <div className="cr-head"><Clapperboard size={15}/>Monitor <span>{remote?'Oriane':'Sequence 01'}</span>
        <button className="cr-field-toggle" title="Show measured source signals" aria-label="Source signals" aria-pressed={field} onClick={()=>display(!field)}><Activity size={14}/><span>Signals</span></button><button className="cr-focus-btn" aria-label="Focus monitor" title="Focus monitor" aria-pressed={focusMode} onClick={()=>isolate(!focusMode)}><Focus size={15}/></button></div>
      <div className="cr-stage" ref={stage}>
        {field&&<SignalField asset={a} time={time} seek={focus}/>}
        {remote?mounted?<iframe title="Reference preview" ref={frame} src={a.reference_trial!.embed_url+'?autoplay=1&rel=0&description=0&music_info=0'} allow="autoplay; encrypted-media; fullscreen; picture-in-picture" allowFullScreen/>:
          <button onClick={toggle} aria-label="Load TikTok">{cover&&<img src={cover} alt=""/>}<i><Play size={20} fill="currentColor"/></i></button>:
          <video ref={video} src={a.url} playsInline preload="auto" muted={muted} onClick={toggle} onLoadedMetadata={()=>{if(!play)cue(i,time)}}/>}
        <span>V1 · {pad(i+1)}</span>
      </div>
      <div className="cr-transport">
        <ClockEntry pos={pos} len={len} seek={seek} format={tc}/>
        <div className="cr-playgroup">
        {action('Previous clip',<SkipBack size={15}/>,()=>startAt(Math.max(0,i-1)))}
        {!remote&&action('Previous frame',<StepBack size={14}/>,()=>step(-1),pos===0)}
        {action(play?'Pause sequence':'Play sequence',play?<Pause size={18} fill="currentColor"/>:<Play size={17} fill="currentColor"/>,toggle)}
        {!remote&&action('Next frame',<StepForward size={14}/>,()=>step(1),pos>=len)}
        {action('Next clip',<SkipForward size={15}/>,()=>startAt(i+1),i===items.length-1)}
        </div><div className="cr-audiogroup">
        <button title="Loop sequence · L" aria-pressed={loop} aria-label="Loop sequence" onClick={()=>repeat(!loop)}><Repeat2 size={15}/></button>
        {!remote&&action(muted?'Unmute':'Mute',muted?<VolumeX size={16}/>:<Volume2 size={16}/>,()=>mute(!muted))}
        {action('Full screen',<Maximize2 size={15}/>,()=>{void stage.current?.requestFullscreen().catch(()=>alert('Full screen unavailable in this browser.'))})}
      </div>
      </div>
      {message&&<div className="cr-alert">{message}</div>}
    </section>
    <section className="cr-agent">
      <div className="cr-head cr-tabs">{['Assistant','Clip','Model'].map((label,j)=><button key={label} aria-pressed={panel===label} onClick={()=>inspect(label)}>{[<Sparkles size={14}/>,<SlidersHorizontal size={14}/>,<BrainCircuit size={15}/>][j]}{label}</button>)}</div>
      <div className="cr-scroll" ref={panelTop}>
        {panel==='Model'?<ModelInspector asset={a}/>:panel==='Assistant'?<>
        <div className="cr-sub">Audience optimisation</div>
        <h3>{remote?'Use this reference':'Find a stronger opening'}</h3>
        <p className="cr-description">{remote?'Use the indexed cues to plan a cut. Bring the original file to test and render it.':'Choose a viewing style and goal. Test two-second openings before sending a cut to Devin.'}</p>
        <button className="cr-devin" data-testid="target-devin" onClick={()=>{cue(i,time);devin()}} disabled={busy}><Sparkles size={15}/>{busy?phase||'Preparing…':remote?'Edit my video with Devin':connected?'Optimise with Devin':'Test audience openings'}</button>
        <div className="cr-agent-info">{detail||<button onClick={()=>inspect('Model')}><BrainCircuit size={14}/>{n(a.prior?.reference_count??a.reference_trial?.reference_count??0)} references · Inspect model <ArrowRight size={13}/></button>}{link&&<a href={link} target="_blank" rel="noreferrer">Devin session <ArrowUpRight size={13}/></a>}</div>
        <div className="cr-sub">Quick edits · Original</div>
        <div className="cr-choices">{choices.map(([k,s])=><button data-testid={'plan-'+k} key={k} disabled={busy||working} aria-pressed={!!advice&&mode===k} onClick={()=>propose(k)}>{s}{working&&mode===k?<LoaderCircle size={14} className="spin"/>:<ArrowRight size={14}/>}</button>)}</div>
        {advice&&<div className="cr-plan"><strong>{stamp(end)} → {stamp(total(advice.segments))} · {advice.segments.length} clips</strong>
          <p>{advice.rationale}</p>
          <div><button data-testid="apply-sequence" onClick={()=>apply(advice.segments)}><Check size={14}/>Apply to timeline</button><button onClick={()=>offer(undefined)}>Dismiss</button></div>
        </div>}
        <button className="cr-switch" onClick={()=>inspect('Clip')}><SlidersHorizontal size={14}/>Adjust clip {pad(i+1)} <small>{stamp(duration(item))}</small><ChevronRight size={14}/></button>
        </>:<div className="cr-inspector"><b><SlidersHorizontal size={14}/> Clip {pad(i+1)} <small>{stamp(duration(item))}</small></b>
          <div><Value name="In (s)" value={item.start} save={start=>modify({start})}/><Value name="Out (s)" value={item.end} save={end=>modify({end})}/>
            <label>Speed<select aria-label="Speed" disabled={remote} value={item.speed} onChange={e=>modify({speed:+e.target.value})}>{[.5,1,1.25,1.5,2].map(v=><option value={v} key={v}>{v}×</option>)}</select></label></div>
          <div className="cr-trims">
            <button onClick={()=>clipAt('start')} disabled={time<=item.start||item.end-time<.1}>Set in <kbd>I</kbd></button>
            <button onClick={()=>clipAt('end')} disabled={time>=item.end||time-item.start<.1}>Set out <kbd>O</kbd></button>
          </div>
          <div className="cr-stats"><span>Source time</span><strong>{tc(time)}</strong><span>Sequence time</span><strong>{tc(pos)}</strong><span>Clip duration</span><strong>{stamp(duration(item))}</strong><span>Sequence length</span><strong>{stamp(len)}</strong></div>
          <button className="cr-cut" onClick={split} disabled={!canSplit}><Scissors size={14}/>Split here <kbd>S</kbd></button>
          <p>{remote?'Preview only. TikTok seeks are approximate. Upload your own file to render.':'Local render preserves pitch. Test both cuts with the same viewers and seed.'}</p>
        </div>}
        {warn&&<div className="cr-alert" role="alert">{warn}</div>}
      </div>
      <div className="cr-export">{remote?<button className="primary" onClick={upload}><Upload size={15}/>Use my footage</button>:
        <button className="primary" data-testid="render-sequence" disabled={busy||!usable||!changed} onClick={()=>{cue(i,time);render(items)}}>{busy?<LoaderCircle className="spin" size={15}/>:<Film size={15}/>}{phase||(!usable?'Choose a 1–120s cut':'Render & compare')}</button>}</div>
    </section>
    <section className="cr-timeline">
      <div className="cr-tools">
        <b><Film size={14}/> Sequence 01</b>
        {action('Undo',<Undo2 size={15}/>,undo,!past.length)}
        {action('Redo',<Redo2 size={15}/>,forward,!future.length)}
        {action('Split at playhead',<Scissors size={15}/>,split,!canSplit)}
        {action('Duplicate clip',<Copy size={15}/>,()=>apply([...items.slice(0,i+1),item,...items.slice(i+1)],i+1),items.length>=32)}
        {action('Delete clip',<Trash2 size={15}/>,()=>apply(items.filter((_,j)=>j!==i),Math.max(0,i-1)),items.length===1)}
        {action('Move clip left',<ChevronLeft size={16}/>,()=>move(i,i-1),!i)}
        {action('Move clip right',<ChevronRight size={16}/>,()=>move(i,i+1),i===items.length-1)}
        {action('Restore original',<RotateCcw size={14}/>,()=>apply(source))}
        <small><History size={13}/>{saved?'Saved locally':'Session only'}</small>
        <button aria-label="Keyboard shortcuts" title="Keyboard shortcuts · ?" aria-pressed={shortcuts} onClick={()=>help(!shortcuts)}><Keyboard size={15}/></button>
        {action('Zoom out',<ZoomOut size={15}/>,()=>scale(zoom/2),zoom===1)}
        <button className="cr-zoom" onClick={()=>scale(1)} title="Fit to sequence" aria-label="Fit to sequence">{zoom}×</button>
        {action('Zoom in',<ZoomIn size={15}/>,()=>scale(zoom*2),zoom===8)}
        <button className="cr-json" aria-label="Export plan" title="Export plan" onClick={()=>exportClipPlan(a,items)}><Download size={14}/>Export plan</button>
      </div>
      {shortcuts&&<div className="cr-shortcuts" role="region" aria-label="Editing keys"><b>Keyboard shortcuts</b><button aria-label="Close shortcuts" onClick={()=>help(false)}>×</button>
        {[[remote?'Step 0.25s':'Step one frame','← →'],['Play / pause','Space'],['Split clip','S'],['Set in / out','I / O'],['Loop sequence','L'],['Undo / redo','⌘ Z / ⇧ ⌘ Z']].map(([title,key])=><div key={title}>{title}<kbd>{key}</kbd></div>)}
      </div>}
      <div className="cr-rails">
        <div className="cr-legend"><span>{n(items.length)} {items.length===1?'clip':'clips'}</span><b><Film size={13}/> V1</b><b><AudioLines size={13}/>{r?'Speech':f.has_audio?'Audio':'Motion'}</b><b>{r?'OCR':'Light'}</b></div>
        <div className="cr-strip" ref={scroll}>
          <div className="cr-grid" style={{width:100*zoom+'%'}} onClick={jump}>
            <div className="cr-ruler" title="Drag to scrub" onClick={e=>e.stopPropagation()} onPointerDown={e=>{if(e.button!==0)return;e.currentTarget.setPointerCapture(e.pointerId);rulerSeek(e)}} onPointerMove={e=>{if(e.currentTarget.hasPointerCapture(e.pointerId))rulerSeek(e)}} style={{backgroundSize:pct(tickStep/len/5,5)+' 5px'}}>
              {Array.from({length:tickCount},(_,j)=><span key={j} style={{left:pct(j*tickStep/len,5)}}>{round(j*tickStep)}s</span>)}</div>
            <div className="cr-video">{segments.map(({j,c,style})=>{
              const stills=frames.filter(t=>t.time>=c.start&&t.time<c.end)
              return <button key={j} aria-label={'Clip '+(j+1)} aria-pressed={i===j} style={style} draggable onDragStart={()=>drag.current=j} onDragOver={e=>e.preventDefault()} onDrop={e=>{e.preventDefault();move(drag.current,j)}} onDragEnd={()=>drag.current=-1} onKeyDown={e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();startAt(j)}}}>
                <span>{pad(j+1)} · {title} · {stamp(c.start)} – {stamp(c.end)}{c.speed!==1?' · '+c.speed+'×':''}</span>
                {cover?<img src={cover} alt="" draggable={false}/>:<div>{stills.length?stills.map((t,k)=><img key={k} src={t.url} alt="" draggable={false}/>):frames.length>0&&<img src={frames.reduce((p,q)=>Math.abs(q.time-c.start)<Math.abs(p.time-c.start)?q:p).url} alt="" draggable={false}/>}</div>}
              </button>})}</div>
            {[0,1].map(k=><div className={'cr-wave row'+k} key={k}>{segments.map(({j,c,style,samples})=><div key={j} style={style}>
              {r?lines.filter(l=>l.kind===(k?'Screen text':'Speech')&&l.at<c.end&&(l.end??l.at+.15)>c.start).map((l,index)=><i title={l.text} key={index} style={{left:pct((Math.max(c.start,l.at)-c.start)/(c.end-c.start),4),width:pct((Math.min(c.end,l.end??l.at+.15)-Math.max(c.start,l.at))/(c.end-c.start),4)}}>{l.text}</i>):
              <Waveform values={samples.map(v=>k?v.brightness:f.has_audio?v.audio:v.motion)} mirror={!k&&f.has_audio}/>}
            </div>)}</div>)}
            <div className="cr-cursor" style={{left:pct(pos/len,5)}}/>
          </div>
        </div>
      </div>
      <input aria-label="Sequence playhead" type="range" min="0" step=".01" max={len} value={pos} onChange={e=>seek(+e.target.value)}/>
    </section>
  </main>
}
