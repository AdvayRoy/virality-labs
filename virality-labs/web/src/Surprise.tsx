import {PostSignals} from './PostSignals'
import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowUpRight,BadgeCheck,ChevronDown,Download,FilePenLine,Image,LoaderCircle,Orbit,Play,Shuffle,Upload,X} from 'lucide-react'
import {Pin} from './Boards'
import {errorText,n,pct,request} from './api'
import {readDraft,storeDraft,brief,cohort,date,downloadBrief,fields,excerpts,gap,handle,measurement,position,rate,stamp,thumbnail,tiktok,when,
  type Baseline,type Cue,type Draft,type Post} from './postBrief'
import './surprise.css'

export type {Post} from './postBrief'
type UseTopic=(topic:string,post:Post)=>void
type Props={close:()=>void,initial?:Post,initialBrief?:boolean,allowLive?:boolean,onUse?:UseTopic,onTrial?:(post:Post)=>void}

function Comparison({baseline:b}:{baseline:Baseline}) {
  const median=b.quartiles?.[1]
  if(median==null || b.observed_rate==null || b.delta_pp==null) return null
  const max=Math.max(median,b.observed_rate,0.000001)
  return <section className="sp-comparison">
    <div><strong>Interactions per view</strong><span>{gap(b)}</span></div>
    {[b.observed_rate,median].map((v,i)=><div className="sp-track" key={i}>
      <span>{i?'Past median':'This post'}</span>
      <i aria-hidden="true"><b style={{width:pct(v/max,4)}}/></i>
      <span>{rate(v)}</span>
    </div>)}
    {b.empirical_rank&&<p className="sp-rank">{position(b)}.</p>}
    <p>{cohort(b)}</p>
  </section>
}

function Timeline({moments}:{moments:Cue[]}) {
  return <div className="sp-timeline">
    {moments.map((cue,i)=><div key={i}>
      <small>{cue.kind} · {when(cue)}</small>
      <p dir="auto">{cue.text}</p>
    </div>)}
    <p>Speech times mark whole segments. Automatic transcripts and on-screen text can contain errors.</p>
  </div>
}

function Media({post,moments,initialCover}:{post:Post,moments:Cue[],initialCover:boolean}) {
  const r=post.record
  const raw=tiktok(post.embed_url,true)
  const src=raw&&(!r.platform_id||raw.endsWith('/'+r.platform_id))?raw:undefined
  const url=tiktok(r.url)
  const poster=thumbnail(r.thumbnail)
  const frame=useRef<HTMLIFrameElement>(null)
  const [cover,setCover]=useState(initialCover||!src)
  const [missing,setMissing]=useState(false)
  const [failed,setFailed]=useState(false)
  const [slow,setSlow]=useState(false)
  const fallback=()=>{setFailed(true);setCover(true)}
  useEffect(()=>{
    if(cover||!src) return
    setSlow(false)
    const timer=window.setTimeout(()=>setSlow(true),6500)
    const origin=new URL(src).origin
    // https://developers.tiktok.com/doc/embed-player/
    const receive=(e:MessageEvent)=>{
      if(e.origin!==origin || e.source!==frame.current?.contentWindow || e.data?.['x-tiktok-player']!==true) return
      if(['onPlayerReady','onStateChange','onCurrentTime'].includes(e.data.type)) {
        clearTimeout(timer)
        setSlow(false)
      }
      if(e.data.type==='onPlayerError'||e.data.type==='onError') fallback()
    }
    window.addEventListener('message',receive)
    return ()=>{clearTimeout(timer);window.removeEventListener('message',receive)}
  },[src,cover])
  const showPoster=poster&&!missing
  return <section className="sp-film" aria-label="Original post">
    <div className="sp-player">
      {src&&!cover?<iframe title={'TikTok player · '+handle(r)} src={src} ref={frame} onError={fallback}
        allow="fullscreen; encrypted-media; picture-in-picture" allowFullScreen referrerPolicy="strict-origin-when-cross-origin"/>:
        showPoster?<><img src={poster} referrerPolicy="no-referrer" alt={'Oriane cover for '+handle(r)} onError={()=>setMissing(true)}/>
          <small className="sp-still">Oriane · Still image</small></>:
          <div className="sp-no-cover">
            <small>Original preview unavailable</small>
            {moments.length>0?<Timeline moments={excerpts(moments).slice(0,2)}/>:<p>Open the original on TikTok.</p>}
          </div>}
    </div>
    <div className="sp-player-tools">
      {src&&<button onClick={()=>{setFailed(false);setCover(!cover)}}>
        {cover?<><Play size={14}/>Show video</>:<><Image size={14}/>{showPoster?'View cover':'View cues'}</>}
      </button>}
      {url&&<a className="sp-open" href={url} rel="noreferrer" target="_blank">Open on TikTok <ArrowUpRight size={15}/></a>}
    </div>
    {failed&&<p role="status">TikTok couldn’t play this video here. The original link and reference cues are still available.</p>}
    {!cover&&slow&&<p>If playback is blocked, use the original link or switch to the {showPoster?'cover':'cues'}.</p>}
  </section>
}

function Evidence({post,onUse,busy,startWriting}:{post:Post,onUse?:UseTopic,busy:boolean,startWriting:boolean}) {
  const {record:r,baseline:b}=post
  const {moments,hook,caption,reason,draft:base}=brief(r)
  const [draft,edit]=useState<Draft>(()=>readDraft(post,base))
  const [savedHere,local]=useState<boolean>()
  const [writing,setWriting]=useState(startWriting)
  const [exported,setExported]=useState(false)
  const measured=b?.observed_rate!=null && b.quartiles?.[1]!=null && b.delta_pp!=null
  const metrics=[['Views',r.views],['Likes',r.likes],['Comments',r.comments],['Shares',r.shares]] as const
  const topic=r.topic||b?.topic
  const valid=fields.every(([key])=>draft[key].trim().length)
  const transfer=onUse&&<button className="secondary" disabled={busy} data-testid="use-reference-topic" onClick={()=>onUse(topic&&topic!=='Other'?topic:'',post)}>
    <Upload size={15}/>Use my footage
  </button>
  return <div className="sp-body">
    <Media post={post} moments={moments} initialCover={startWriting}/>
    <section className="sp-info">
      <div className="sp-by">
        <div>
          <h2>{handle(r)}{r.verified&&<BadgeCheck aria-label="Verified creator" size={17}/>}</h2>
          <small>{[topic||'TikTok',date(r.published_at),r.duration!=null?stamp(r.duration):''].filter(Boolean).join(' · ')}</small>
        </div>
        <Pin reference={r}/>
      </div>
      <div className="sp-tabs" role="group" aria-label="Post tools">
        <button aria-pressed={!writing} onClick={()=>setWriting(false)}>Reference</button>
        <button aria-pressed={writing} data-testid="edit-reference-brief" onClick={()=>setWriting(true)}><FilePenLine size={14}/>Edit brief</button>
      </div>
      {!writing?<div>
        <div className="sp-hook">
          <small>{hook?hook.kind+' · '+when(hook):caption?'Post caption':'Opening'}</small>
          {hook||caption?<blockquote dir="auto">{hook?.text||caption}</blockquote>:<p>No opening text was returned. Watch the original for context.</p>}
        </div>
        <div className="sp-metrics">
          {metrics.map(([key,value])=><div key={key}><strong>{value!=null&&r.rounded_counts?'≈':''}{n(value)}</strong><small>{key}</small></div>)}
        </div>
        {measured&&b?<Comparison baseline={b}/>:<p>{post.trial_reason||'Incomplete counts prevent comparison with past posts.'}</p>}
        <div className="sp-test"><small>One edit to test</small><p>{reason}</p></div>
      </div>:<div className="sp-editor">
        <p>Draft for your own footage. Change the opening shot and keep the line fixed.</p>
        {fields.map(([key,label])=><label key={key}>{label}
          <textarea value={draft[key]} rows={key==='line'?1:2} maxLength={500} dir="auto"
            onChange={e=>{const next={...draft,[key]:e.target.value};edit(next);local(storeDraft(post,next));setExported(false)}}/>
        </label>)}
        <p>{measurement}</p>
      </div>}
      {moments.length>0&&<details className="sp-cues">
        <summary>Timed speech and screen text <ChevronDown size={15}/></summary>
        <Timeline moments={moments}/>
      </details>}
      {!writing&&<details><summary>Creator, sound and audience signals <ChevronDown size={15}/></summary><PostSignals post={post}/></details>}
      {!writing&&<details>
        <summary>Source and context <ChevronDown size={15}/></summary>
        <p>{post.detail}</p>
        {measured&&b&&<p>Likes, comments and shares divided by views. The difference uses percentage points (pp). The historical group covers {n(b.creators)} creators with posts of at least 100 views, matched by caption topic{b.scope==='duration'?' and duration within three seconds of this clip’s rounded length':''}. Different posting dates and audiences limit comparison.</p>}
        {b?.empirical_rank&&<p>Post rates below this one count in full and ties count half toward a percentile of {Number(b.empirical_rank.percentile.toFixed(1))} within this group of {b.n}. A small group gives a coarse comparison.</p>}
        <p>One post cannot establish what caused its results. Automatic speech and screen text can contain errors.</p>
        {hook&&caption&&<p dir="auto"><strong>Caption</strong> · {caption}</p>}
        {r.followers!=null&&<p>{n(r.followers)} followers at retrieval</p>}
        <p>Oriane · {date(post.retrieved_at,true)}{post.partial?' · Partial search response':''}</p>
      </details>}
      <div className="sp-actions">
        <button className="secondary" disabled={!valid} data-testid="download-reference-brief" onClick={()=>{downloadBrief(post,draft);setExported(true)}}>
          <Download size={15}/>Download brief
        </button>
        {transfer}
      </div>
      {writing&&<small className="sp-reminder" role="status">{!valid?'Fill every field to download.':exported?'Brief prepared for download.':savedHere===false?'Storage unavailable. Download to keep edits.':savedHere?'Saved in this browser.':'Edits save in this browser.'} {transfer?'The brief stays linked to your draft.':''}</small>}
    </section>
  </div>
}

// Mounted by an explicit launch. Replaying a StrictMode effect must never
// trigger a second paid search. A saved post bypasses the first search.
export function Surprise({close,initial,initialBrief=false,allowLive=true,onUse,onTrial}:Props) {
  const dialog=useRef<HTMLDialogElement>(null)
  const first=useRef(true),running=useRef(false),mounted=useRef(false)
  const [post,setPost]=useState<Post|undefined>(initial)
  const [saved,setSaved]=useState(!!initial && (initial.source!=='lookup'||initial.cached===true))
  const [busy,wait]=useState(!initial&&allowLive)
  const [error,warn]=useState('')
  async function load() {
    if(!allowLive||running.current||!mounted.current) return
    running.current=true
    warn('')
    wait(true)
    try {
      const result=await request<Post>('/api/surprise',{})
      if(!mounted.current) return
      if(result.status!=='live'||result.cached!==false||!result.record||!tiktok(result.record.url))
        throw Error('Oriane returned no usable live post.')
      setPost(result)
      setSaved(false)
      dialog.current?.scrollTo(0,0)
    } catch(e) {
      if(mounted.current) warn(errorText(e))
    } finally {
      running.current=false
      if(mounted.current) wait(false)
    }
  }
  useEffect(()=>{
    const d=dialog.current!
    mounted.current=true
    d.showModal()
    if(first.current) {
      first.current=false
      if(!initial && allowLive) void load()
    }
    return ()=>{mounted.current=false;d.close()}
  },[])
  function useTopic(topic:string,source:Post) {
    dialog.current?.close()
    close()
    onUse?.(topic,source)
  }
  return createPortal(<dialog className="surprise" ref={dialog} data-testid="surprise-dialog" aria-label={saved?'Saved Oriane post':'Live Oriane post'}
    onCancel={e=>{e.preventDefault();close()}} onKeyDown={e=>e.stopPropagation()}>
    <div className="sp-top">
      <span className="eyebrow"><span className="spark"/>{saved?'Saved Oriane post':post?'Oriane · Live snapshot':'Oriane · Live discovery'}</span>
      {post&&post.trial_eligible!==false&&onTrial&&<button className="primary sp-trial" data-testid="simulate-reference" disabled={busy} onClick={()=>onTrial(post)}>
        <Orbit size={16}/>Simulate 10,000 viewers
      </button>}
      <button className="icon" aria-label="Close post" onClick={close}><X size={18}/></button>
    </div>
    {post?<Evidence key={post.record.id+post.retrieved_at} post={post} startWriting={initialBrief&&post===initial} busy={busy} onUse={onUse?useTopic:undefined}/>:busy?
      <div className="sp-state" role="status"><LoaderCircle className="spin" size={24}/><h2>Finding a real post…</h2><p>Checking TikTok references through Oriane.</p></div>:
      <div className="sp-state"><h2>{allowLive?'Couldn’t load a post':'No saved post available'}</h2></div>}
    {!!error&&<p className="sp-error" role="alert">{error}{post?' The previous post is still visible.':''}</p>}
    {allowLive&&(post||!busy)&&<div className="sp-bottom">
      <small>{saved?'Saved · No new credits':post?n(post.credits_consumed)+' credits for this post':'Live Oriane search'}<span>Up to 48 credits per request</span></small>
      <button className="secondary" disabled={busy} onClick={()=>void load()}>
        {busy?<><LoaderCircle size={15} className="spin"/>Finding…</>:<><Shuffle size={16}/>{post?'Try another':'Try again'}</>}
      </button>
    </div>}
  </dialog>,document.body)
}
