import {SignalField} from './SignalField'
import {Surprise} from './Surprise'
import {Pin} from './Boards'
import {ArrowUpRight,AudioLines,ChevronDown,Download,Expand,LoaderCircle,Orbit,Pause,Play,ScanLine,Volume2,VolumeX} from 'lucide-react'
import {useEffect,useRef,useState,type RefObject} from 'react'
import {Oriane,SourceLink,type SearchControls} from './Oriane'
import {clock,n,pct,safeUrl,request,type Asset,type Reference} from './api'

export function Recommendations({asset,seek}:{asset:Asset,seek?:(s:number)=>void}){
  return <div className="recommendations">{asset.recommendations.map((rec,i)=>{
    const refs=asset.evidence.records.filter(r=>rec.evidence_ids.includes(r.id)&&safeUrl(r.url))
    return <article key={i}>
      <div className="line">
        {seek?<button className="time" onClick={()=>seek(rec.time)}><Play size={10} fill="currentColor"/>{rec.time.toFixed(2)}s</button>:<span className="time">{rec.time.toFixed(2)}s</span>}
        <strong>{rec.title}</strong>
      </div>
      <p>{rec.detail}</p>
      {!!refs.length&&<div className="links">{rec.title==="Tighten the opening"?"Compare openings on Oriane":"Oriane"}{refs.slice(0,4).map((r,j)=><a key={r.id} target="_blank" rel="noopener noreferrer" href={safeUrl(r.url)} title={r.creator||r.caption}>[{j+1}] <ArrowUpRight size={12}/></a>)}</div>}
    </article>
  })}</div>
}

export function ReferenceRow({r,seek}:{r:Reference,seek?:(s:number)=>void}){
  const [hidden,hide]=useState(false)
  return <article className="record">
    {safeUrl(r.thumbnail)&&!hidden&&<img src={r.thumbnail!} loading="lazy" alt="" referrerPolicy="no-referrer" onError={()=>hide(true)}/>}
    <div className="record-copy">
      <div className="line space">
        <a href={safeUrl(r.url)} target="_blank" rel="noopener noreferrer">{r.creator||r.platform||'View post'} <ArrowUpRight size={13}/></a>
        <small>{r.published_at?.substring(0,10)||"Date unavailable"}</small>
      </div>
      <div className="fine">{r.platform}{r.followers!=null&&' · '+n(r.followers)+' followers'}{r.duration!=null&&' · '+r.duration.toFixed(1)+'s'}</div>
      <p>{r.caption||r.topic}</p>
      <div className="figures">
        {([['Views',r.views],['Likes',r.likes],['Comments',r.comments],['Shares',r.shares]] as const).map(([label,val])=>val!=null&&<span key={label}><strong>{r.rounded_counts?'≈':''}{n(val)}</strong>{label}</span>)}
      </div>
      {r.engagement_rate!=null&&<div className="fine">Reported engagement {pct(r.engagement_rate,2)}</div>}
      {!!r.reasons?.length&&<div className="fine">{r.reasons.filter(reason=>!reason.startsWith('Closest palette')||!seek).join(' · ')}</div>}
      {r.appearance&&seek&&<button className="time frame-link" onClick={()=>seek(r.appearance!.time)}><Play fill="currentColor" size={10}/>Closest palette · {clock(r.appearance.time)}</button>}
      <Pin reference={r}/>
      {safeUrl(r.source)&&<a className="fine" href={safeUrl(r.source)} target="_blank" rel="noopener noreferrer">{r.source?.includes("/rest/docs")?"API schema":"Source"} <ArrowUpRight size={11}/></a>}
    </div>
  </article>
}

type Cohort = {n:number,creators:number,lower:number,upper:number,quartiles?:number[],histogram?:number[],median_views:number}

function Benchmarks({asset}:{asset:Asset}){
  const [topic,select]=useState(asset.context.category.match(/skin|beauty|cosmetic/i)?'Skincare':'Beverages')
  const [slice,period]=useState('both'),[stats,set]=useState<Cohort>(),[failed,fail]=useState(false)
  const seconds=Math.min(120,Math.max(1,Math.round(asset.features.duration)))
  useEffect(()=>{
    let active=true
    set(undefined);fail(false)
    request<Cohort>('/api/benchmarks?topic='+topic+'&seconds='+seconds+'&window='+slice)
      .then(r=>{if(active)set(r)}).catch(()=>{if(active)fail(true)})
    return ()=>{active=false}
  },[topic,seconds,slice])
  const bars=stats?.histogram??[],top=Math.max(1,...bars)
  return <section className="comparison-set" data-testid="context-rates">
    <div className="line space"><h3>Similar lengths</h3><small>TikTok · Oriane</small></div>
    <div className="line space">
      <label className="select"><select aria-label="Comparison topic" value={topic} onChange={e=>select(e.target.value)}><option>Beverages</option><option>Skincare</option></select><ChevronDown size={14}/></label>
      <label className="select"><select aria-label="Search window" value={slice} onChange={e=>period(e.target.value)}>
        <option value="both">Aug + Oct</option><option value="2026-08">Aug 30–31</option><option value="2026-10">Oct 30–31</option>
      </select><ChevronDown size={14}/></label>
    </div>
    {failed?<p>Study unavailable.</p>:!stats?<LoaderCircle className="spin" size={14}/>:<>
      <div className="fine">{stats.n} posts · {stats.creators} handles · {stats.lower}–{stats.upper}s</div>
      {stats.quartiles?<>
        <div className="figures large"><span><strong>{pct(stats.quartiles[1],2)}</strong>Median interactions / view</span><span><strong>{n(stats.median_views)}</strong>Median views</span></div>
        <div className="histogram" aria-label="Post counts by interactions per view">
          {bars.map((count,i)=><button type="button" key={i} aria-label={count+' posts, '+(i===10?'10% or more':i+' to under '+(i+1)+'%')} style={{height:Math.max(3,45*count/top)}}><span>{count} · {i===10?'≥10%':i+'–'+(i+1)+'%'}</span></button>)}
        </div>
        <div className="line space fine"><span>0%</span><span>5%</span><span>≥10%</span></div>
        <p>Middle half · {pct(stats.quartiles[0])} to {pct(stats.quartiles[2])}. Likes, comments and shares per view.</p>
      </>:<p>Fewer than 10 examples. Rates withheld.</p>}
      <div className="note">Explore two topic searches from 2026. At least 100 views, within 3s of the rounded duration. These snapshots stay separate from the simulation.</div>
    </>}
  </section>
}

function Evidence({asset,seek,controls}:{asset:Asset,seek:(s:number)=>void,controls:SearchControls}){
  const {evidence:e}=asset,b=e.benchmark,d=e.duration_reference
  return <div className="evidence">
    <Oriane asset={asset} controls={controls} seek={seek}/>
    {asset.context.platform==='tiktok'&&<Benchmarks asset={asset}/>}
    {!['live','saved'].includes(e.status)&&<>
    <div className="eyebrow">{e.status==='reports'?'Oriane reports':'Oriane'}</div>
    <p>{e.detail}{d&&' '+d.scope}</p>
    {b&&b.count>0&&<div className="figures large">
      <span><strong>{n(b.median_views)}</strong>Median views</span>
      {b.median_engagement!=null&&<span><strong>{pct(b.median_engagement)}</strong>Median engagement</span>}
    </div>}
    {d&&<details className="bands"><summary>Duration benchmark · {d.band}<ChevronDown size={14}/></summary>
      <p>Reported interactions per view for this duration band were {pct(d.red_bull)} for Red Bull and {pct(d.monster)} for Monster.</p>
      <a href={safeUrl(d.source)} className="link" rel="noopener noreferrer" target="_blank">Oriane report <ArrowUpRight size={12}/></a></details>}
    {e.records.map(r=><ReferenceRow key={r.id} r={r} seek={seek}/>)}
    </>}
  </div>
}

function Signals({asset,seek}:{asset:Asset,seek:(s:number)=>void}){
  const {features:f,context:c}=asset
  return <>
    <div className="signal">
      <div className="line space"><h3>Video signals</h3><div className="fine">{[c.platform,c.language,c.region].filter(Boolean).join(' · ')}</div></div>
      {asset.cached_features&&<p className="cache-note">Saved measurements for this exact file.</p>}
      <div className="figures large">
        <span><strong>{f.duration.toFixed(1)}s</strong>Duration</span>
        <span><strong>{f.scenes.length}</strong>Scenes</span>
        <span><strong>{f.cut_rate.toFixed(2)}</strong>Cuts / sec</span>
      </div>
      {([['Opening hook',f.hook],['Motion',f.motion],['Brightness',f.brightness],['Audio energy',f.has_audio?f.audio_energy:null]] as const).map(([label,value])=>
        <div className="meter" key={label}><span>{label}</span><i><b style={{width:pct(value??0)}}/></i><small>{value==null?'N/A':value.toFixed(2)}</small></div>)}
      <div className="note">The first two seconds combine motion, contrast and audio energy. Higher activity can still lose viewers. <a className="link" target="_blank" rel="noopener" href="/science">See the research ↗</a></div>
    </div>
    {f.extractors&&<div className="fine engines">Speech · {f.extractors.speech} &nbsp; / &nbsp; OCR · {f.extractors.ocr}</div>}
    {(f.transcript||f.ocr)&&<div className="detected">
      {f.transcript&&<details><summary><AudioLines size={15}/> Transcript <ChevronDown size={15}/></summary><p>{f.transcript}</p></details>}
      {f.ocr&&<details><summary><ScanLine size={15}/> On-screen text <ChevronDown size={15}/></summary><p>{f.ocr}</p></details>}
    </div>}
    {!!asset.recommendations.length&&<><h3>Edits to test</h3><Recommendations asset={asset} seek={seek}/></>}
  </>
}

function Timeline({asset,video}:{asset:Asset,video:RefObject<HTMLVideoElement|null>}){
  const f=asset.features
  const [time,setTime]=useState(0),[playing,setPlaying]=useState(false),[muted,setMuted]=useState(true),[error,setError]=useState('')
  function toggle(){
    const v=video.current
    if(v?.paused)v.play().catch(()=>setError('Playback unavailable. Download the file to preview it.'))
    else v?.pause()
  }
  function seek(s:number){
    if(video.current)video.current.currentTime=s
    setTime(s)
  }
  return <div className="editor">
    <div className="stage">
      <SignalField asset={asset} time={time} seek={seek}/><div className="source-tag">Source</div>
      <div className="quality">{f.width} × {f.height} &nbsp; / &nbsp; {f.fps.toFixed(1)} FPS</div>
      <video ref={video} src={asset.url} playsInline muted={muted} preload="auto" poster={f.keyframes[0]?.url} onLoadedData={e=>e.currentTarget.removeAttribute('poster')}
        onTimeUpdate={e=>setTime(e.currentTarget.currentTime)} onPlay={()=>setPlaying(true)} onPause={()=>setPlaying(false)}
        onClick={toggle} onError={()=>setError('This browser cannot play the preview.')}/>
      {error&&<div className="toast">{error}</div>}
    </div>
    <div className="timeline">
      <div className="transport">
        <button className="icon" aria-label={playing?'Pause':'Play'} onClick={toggle}>{playing?<Pause fill="currentColor"/>:<Play fill="currentColor"/>}</button>
        <span>{clock(time)} <b>/ {clock(f.duration)}</b></span>
        <div className="spacer"/>
        {f.has_audio&&<button className="icon" aria-label={muted?'Unmute':'Mute'} onClick={()=>setMuted(!muted)}>{muted?<VolumeX/>:<Volume2/>}</button>}
        <a href={'/api/assets/'+asset.id+'/download'} download aria-label="Download original" className="icon"><Download/></a>
        <button className="icon" aria-label="Full screen" onClick={()=>{const v=video.current;if(v?.requestFullscreen){v.controls=true;v.onfullscreenchange=()=>v.controls=!!document.fullscreenElement;v.requestFullscreen().catch(()=>v.controls=false)}else if(v)v.controls=true}}><Expand/></button>
      </div>
      <div className="frames">
        {f.keyframes.map((k,i)=><button key={i} title={'Jump to '+clock(k.time)} onClick={()=>seek(k.time)}>
          <img src={k.url} alt={'Frame at '+clock(k.time)}/><small>{clock(k.time)}</small></button>)}
      </div>
      <div className="scrub">
        <div className="bars">{f.timeline.map((s,i)=><i key={i} style={{height:pct(Math.max(.08,s.motion)),background:s.time<=time?'var(--accent)':''}}/>)}</div>
        <div className="cursor" style={{left:pct(time/f.duration)}}/>
        {f.scenes.slice(1).map((s,i)=><i key={i} className="cut" style={{left:pct(s/f.duration)}}/>)}
        <input aria-label="Video position" type="range" min="0" max={f.duration} step="0.01" value={time} onChange={e=>seek(+e.target.value)}/>
      </div>
      <div className="line fine space"><span>Motion by time</span><span>{f.keyframes.length} sampled frames · {Math.max(0,f.scenes.length-1)} cuts</span></div>
    </div>
  </div>
}

export function Analysis({asset,start,running,controls,editor}:{editor:()=>void,asset:Asset,start:(size:number,seed:number)=>void,running:boolean,controls:SearchControls}){
  const [brief,setBrief]=useState(false)
  const {existing}=controls
  const [evidence,showEvidence]=useState(false),[size,setSize]=useState(10000),[seed,setSeed]=useState('42')
  const video=useRef<HTMLVideoElement>(null)
  return <main className="workspace analysis">
    <Timeline asset={asset} video={video}/>
    <aside className="panel">
      <div className="tabs">
        <button className={!evidence?'active':''} onClick={()=>showEvidence(false)}>Overview</button>
        <button className={evidence?'active':''} data-testid="evidence" onClick={()=>showEvidence(true)}>Oriane evidence <small>{(asset.evidence.discovery??asset.evidence).records.length}</small></button>
      </div>
      <div className="scroll" key={asset.id+evidence}>
        {asset.inspiration&&!evidence&&<div className="attached-brief">
          <button className="secondary stretch" data-testid="linked-brief" onClick={()=>setBrief(true)}>Open brief · @{asset.inspiration.record.creator}</button>
          <p className="note">Creative reference only. The post is separate from the simulation inputs.</p>
          {brief&&<Surprise initial={asset.inspiration} initialBrief allowLive={false} close={()=>setBrief(false)}/>}
        </div>}
        {evidence?<Evidence asset={asset} controls={controls} seek={s=>{if(video.current)video.current.currentTime=s}}/>:<><SourceLink asset={asset} open={()=>showEvidence(true)}/><Signals asset={asset} seek={s=>{if(video.current)video.current.currentTime=s}}/></>}
      </div>
      <form className="actions" onSubmit={e=>{e.preventDefault();start(size,+seed)}}>
        {!existing&&<div className="line space config">
          <label>Viewers<select value={size} onChange={e=>setSize(+e.target.value)}>{[100,1000,10000,100000].map(v=><option key={v} value={v}>{n(v)}</option>)}</select></label>
          <label>Seed<input type="number" required min={1} max={9999999} value={seed} onChange={e=>setSeed(e.target.value)}/></label>
        </div>}
        <button className="primary big stretch" data-testid="simulate" disabled={running}>
          {running?<LoaderCircle className="spin" size={17}/>:<Orbit size={18}/>}{controls.searching?'Updating references…':existing?'View simulation':'Run simulation'}
        </button>
        <button type="button" disabled={running} className="secondary stretch" onClick={editor}><AudioLines size={15}/>Edit timeline</button>
      </form>
    </aside>
  </main>
}
