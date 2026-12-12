import {Discovery,type SearchResult} from './Discovery'
import {ArrowRight, ArrowUpRight, ChevronDown, Database, Shuffle, Link2, Film, LoaderCircle, Play, Upload, X} from "lucide-react"
import {useEffect, useRef, useState} from "react"
import {type Asset,type Context,type Status,errorText,request} from "./api"
import {Atlas} from './Atlas'
import {Surprise} from './Surprise'
import type {Post} from './postBrief'
import {n} from './api'
import {Orbit,type Examples} from './Orbit'
import {Tour} from './Tour'
import {Dialog} from './Research'

const defaults:Context={platform:'tiktok',category:'',language:'en',region:'',objective:'engagement',creator:''}
const platforms={instagram:'Instagram Reels',tiktok:'TikTok',youtube:'YouTube Shorts'}
const objectives={engagement:'Engagement',shares:'Shares',retention:'Retention'}
const languages={en:'English',ar:'Arabic',es:'Spanish',fr:'French',hi:'Hindi',de:'German',pt:'Portuguese',ja:'Japanese',zh:'Chinese',it:'Italian',ko:'Korean',id:'Indonesian',ur:'Urdu',ru:'Russian',tr:'Turkish'}

function FilePreview({file}:{file:File}){
  const [src,setSrc]=useState(''),[failed,setFailed]=useState(false)
  useEffect(()=>{ const url=URL.createObjectURL(file);setSrc(url);setFailed(false);return ()=>URL.revokeObjectURL(url)},[file])
  return <div className="preview">
    {src&&!failed?<video key={src} src={src} controls playsInline onError={()=>setFailed(true)}/>:<p>Preview unavailable in this browser. You can still try analysis.</p>}
  </div>
}

export function Studio({initial,status,open,fail,progress}:{initial?:{file:File,post:Post},progress:string,status:Status|null,open:(a:Asset,id?:string,editor?:boolean)=>void,fail:(m:string)=>void}){
  const [atlas,setAtlas]=useState(false),[real,setReal]=useState(false),[snapshot,showSnapshot]=useState<Post>()
  const [collections,saveCollections]=useState<SearchResult[]>([])
  const [examples,setExamples]=useState<Examples>(),[clip,chooseClip]=useState(0)
  const [paste,showPaste]=useState(false),[url,setUrl]=useState(''),[err,setErr]=useState('')
  const [discovery,discover]=useState<{result?:SearchResult}>()
  const [review,setReview]=useState(false)
  const [opening,setOpening]=useState(false)
  const deep=useRef(false)
  useEffect(()=>{
    request<{trial?:string}>('/api/launch-review').then(r=>setReview(!!r.trial)).catch(()=>{})
    request<SearchResult[]>('/api/collections').then(saveCollections).catch(()=>{})
    request<Examples>('/api/examples').then(setExamples).catch(e=>fail(errorText(e)))
  },[])
  async function reference(key:string,simulate=false,editor=false){
    if(busy||progress||opening)return
    discover(undefined);setOpening(true);setReal(false);showSnapshot(undefined);fail('')
    try{
      const a=await request<Asset>('/api/reference/'+encodeURIComponent(key),{})
      const run=simulate?await request<{id:string}>('/api/simulations',{asset_id:a.id,seed:42,population:10000}):undefined
      open(a,run?.id,editor)
    }catch(e){fail(errorText(e));setOpening(false)}
  }
  const [preparing,prepare]=useState(false)
  async function film(){
    if(busy||opening||preparing||progress)return
    prepare(true);fail('')
    try{open(await request<Asset>('/api/studio-film',{}),undefined,true)}
    catch(e){fail(errorText(e));prepare(false)}
  }
  async function lookup(){
    if(busy||!url.trim())return
    setBusy(true);setErr('')
    try{
      const post=await request<Post>('/api/lookup',{url:url.trim()})
      showPaste(false)
      showSnapshot(post)
    }catch(e){setErr(errorText(e))}
    finally{setBusy(false)}
  }
  useEffect(()=>{
    function go(){
      if(location.hash==='#film'&&!deep.current){
        deep.current=true;history.replaceState(null,'',location.pathname);void film();return
      }
      if(['#trial','#case','#edit'].includes(location.hash)&&!deep.current){
        const editor=location.hash==='#edit'
        deep.current=true;history.replaceState(null,'',location.pathname)
        void reference('example-0',false,editor)
      }
    }
    go()
    
    window.addEventListener('start-trial',go)
    return ()=>window.removeEventListener('start-trial',go)
  },[])
  useEffect(()=>{
    const dest=location.hash.slice(1)
    if(examples&&collections.length&&['product','workflow','pricing','faq','use-cases'].includes(dest))requestAnimationFrame(()=>document.getElementById(dest)?.scrollIntoView())
  },[examples,collections])
  const picker=useRef<HTMLInputElement>(null)
  const [origin,carry]=useState(initial?.post),[useLive,setLive]=useState(true)
  const [file,setFile]=useState<File|undefined>(initial?.file),[drag,setDrag]=useState(false),[busy,setBusy]=useState(false)
  const [ctx,setCtx]=useState({...defaults,category:origin?.record.topic||''})
  function choose(f?:File){
    if(busy||!f)return
    if(!/\.(mp4|mov)$/i.test(f.name))return fail('Choose an MP4 or MOV file.')
    if(f.size>100*1024*1024)return fail('Choose a video under 100 MB.')
    window.scrollTo(0,0)
    setFile(f);fail('')
  }
  async function upload(){
    if(progress||busy||!file)return
    setBusy(true);fail('')
    try{
      const form=new FormData()
      if(file){form.set('use_live',String(useLive&&!!status?.oriane));if(origin)form.set('reference',origin.trial_id);form.set('file',file); form.set('context',JSON.stringify({...ctx,category:ctx.category.trim()||'General'}))}
      open(await request<Asset>('/api/assets',form))
    }catch(e){fail(errorText(e));setBusy(false)}
  }
  function select(label:string,key:keyof Context,options:Record<string,string>){
    return <label>{label}<span className="select">
      <select value={ctx[key]} onChange={e=>setCtx({...ctx,[key]:e.target.value})}>
        {Object.entries(options).map(([v,txt])=><option key={v} value={v}>{txt}</option>)}
      </select><ChevronDown size={14}/>
    </span></label>
  }
  const pick=()=>picker.current?.click()
  const tryVideo=()=>reference('example-'+clip)
  const locked=!!progress||opening||busy||preparing
  return <main className={'studio '+(file?'has-file':'')} onDrop={e=>{e.preventDefault();setDrag(false);choose(e.dataTransfer.files[0])}} onDragOver={e=>{e.preventDefault();if(!busy)setDrag(true)}} onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget as Node|null))setDrag(false)}}>
    <input ref={picker} data-testid="picker" type="file" hidden accept="video/mp4,video/quicktime,.mp4,.mov" onChange={e=>{choose(e.target.files?.[0]);e.target.value=''}}/>
    {drag&&<div className="drop"><Upload size={30}/> Drop your video here</div>}
    {!file?<><section className="cover">
      <div className="intro">
        <div className="eyebrow"><span className="spark"/>Video editing · Audience simulation</div>
        <h1>Optimise for the<br/><em>human brain.</em></h1>
        <p>Test your video with 10,000 simulated viewers. With your approval, Devin uses Oriane post data and our model of attention and memory to recut the opening for your audience.</p>
        <div className="buttons">
          <button className="primary big" disabled={locked} onClick={pick}><Upload size={17}/>Upload video</button>
          <button className="secondary big" data-testid="demo" disabled={locked} onClick={tryVideo}>{opening?<LoaderCircle className="spin" size={16}/>:<Play size={14} fill="currentColor"/>}{opening?'Opening…':'Try a real video'}</button>
        </div>
        <div className="smallprint">Free studio · Drop an MP4 or MOV up to 100 MB</div>
        {review&&<a className="devin-proof" data-testid="devin-proof" href="/#devin" onClick={e=>{e.preventDefault();location.hash='devin';window.dispatchEvent(new Event('launch-review'))}}><Film size={16}/>See the cut Devin made <ArrowUpRight size={14}/></a>}
        {status?.oriane&&<div className="launch-alt">
          <button onClick={()=>showPaste(true)} disabled={locked}><Link2 size={15}/>Paste TikTok link</button>
          <button data-testid="random-post" onClick={()=>setReal(true)} disabled={locked}><Shuffle size={14}/>Random TikTok <small>≤48 credits</small></button>
        </div>}
        {!status?.oriane&&<button data-testid="random-post" className="launch-local" onClick={()=>examples&&showSnapshot(examples.clips[clip])}>View Oriane snapshot <ArrowUpRight size={14}/></button>}
      </div>
      {examples?.clips.length?<Orbit clips={examples.clips} index={clip} choose={chooseClip} open={tryVideo}/>:<div className="orbit"/>}
    </section>
    <div className="access-strip">
      <a href="#product"><ChevronDown size={16}/> Explore the studio</a>
      <button onClick={()=>setAtlas(true)} data-testid="atlas"><Database size={15}/>{examples?n(examples.points)+' data points across '+n(examples.posts)+' Oriane posts':'Explore Oriane data'} <ArrowUpRight size={15}/></button>
    </div>
    <Tour index={clip} setIndex={chooseClip} collections={collections} film={film} edit={()=>reference('example-'+clip,false,true)} examples={examples} live={!!status?.oriane} browse={result=>discover({result})} choose={i=>reference('example-'+i)} atlas={()=>setAtlas(true)} upload={pick}/>
    {preparing&&<div role="status" className="toast"><LoaderCircle size={16} className="spin"/>Measuring our launch film locally…</div>}
    <button hidden style={{display:'none'}} data-testid="discovery" onClick={()=>discover({})}>Research a topic</button>
    {discovery&&<Discovery live={!!status?.oriane} initial={discovery.result} close={()=>discover(undefined)} open={showSnapshot}/>}
    {atlas&&<Atlas close={()=>setAtlas(false)}/>}
    {paste&&<Dialog title="Open a TikTok video" close={()=>showPaste(false)}>
      <form className="lookup-form" onSubmit={e=>{e.preventDefault();void lookup()}}>
        <p>Use the full public link copied from TikTok in a browser. Oriane checks the video ID and public creator handle.</p>
        <input autoFocus type="url" aria-label="Public TikTok link" required maxLength={1024} value={url} onChange={e=>setUrl(e.target.value)} placeholder="https://www.tiktok.com/@creator/video/…"/>
        <p className="note">Search uses up to 48 Oriane credits. Availability depends on indexing. The video plays on TikTok.</p>
        {err&&<p role="alert">{err}</p>}
        <button className="primary big stretch" disabled={busy||!url.trim()}>{busy?<LoaderCircle size={15} className="spin"/>:<ArrowRight size={16}/>}Search Oriane</button>
      </form>
    </Dialog>}
    {(real||snapshot)&&<Surprise close={()=>{setReal(false);showSnapshot(undefined)}} initial={snapshot} allowLive={!!status?.oriane}
       onTrial={p=>reference(p.trial_id,true)}
       onUse={(topic,post)=>{discover(undefined);carry(post);setCtx(prev=>({...prev,platform:'tiktok',category:topic}));pick()}}/>}
    </>:<section className="configure">
      <div className="file">
        <FilePreview file={file}/>
        <div className="file-name"><Film size={16}/><strong>{file.name}</strong><span>{(file.size/1e6).toFixed(1)} MB</span>
          <button aria-label="Remove file" disabled={busy||!!progress} className="icon" onClick={()=>{setFile(undefined);carry(undefined)}}><X size={17}/></button>
        </div>
      </div>
      <form onSubmit={e=>{e.preventDefault();upload()}}>
        <div className="eyebrow"><span className="spark"/>Studio</div><h2>Set the context.</h2>
        <fieldset disabled={busy||!!progress}>
          {origin&&<div className="source-attach">Linked brief · @{origin.record.creator}<button type="button" className="link" onClick={()=>carry(undefined)}>Detach</button></div>}
          <div className="form-grid">
            {select('Platform','platform',platforms)}{select('Objective','objective',objectives)}
            <label className="full">Category or topic<input placeholder="Describe the product or subject" maxLength={64} value={ctx.category} onChange={e=>setCtx({...ctx,category:e.target.value})}/></label>
            {select('Language','language',languages)}
            <label>Market code<input value={ctx.region} placeholder="Global or e.g. AE" pattern="[A-Z]{2}" maxLength={2} title="Use a two-letter country code" onChange={e=>setCtx({...ctx,region:e.target.value.toUpperCase()})}/></label>
            <label className="full">Creator <span className="muted">(optional)</span><input value={ctx.creator} maxLength={60} onChange={e=>setCtx({...ctx,creator:e.target.value})} placeholder="Account handle"/></label>
          </div>
          {status?.oriane&&<label className="live-consent"><input type="checkbox" checked={useLive} onChange={e=>setLive(e.target.checked)}/>Search Oriane for comparable posts</label>}
          <p className="note">{status?.oriane&&useLive?('Oriane searches your topic and creator settings'+(status.oriane_text?' and text from the video':'')+' using up to '+status.oriane_max+' credits. The video stays local.'):'Local analysis with saved reports. No live search.'} Devin requires separate approval.</p>
          <button data-testid="analyze" type="submit" className="primary big stretch">{busy?<><LoaderCircle className="spin" size={16}/>Analyzing video…</>:<>Analyze video<ArrowRight size={17}/></>}</button>
        </fieldset>
      </form>
    </section>}
    {!file&&<footer><span><span className="microdot"/> NEURASCOPE</span><a href="/agency" target="_blank" rel="noopener">Pricing · Free <ArrowUpRight size={13}/></a></footer>}
  </main>
}
