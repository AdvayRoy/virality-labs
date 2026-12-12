import {Pin} from './Boards'
import {useEffect,useState} from 'react'
import {ArrowRight,ArrowUpRight,AudioLines,BadgeCheck,Check,ChevronDown,ChevronRight,Download,ImageOff,LoaderCircle,RefreshCw,Search,SlidersHorizontal,WandSparkles} from 'lucide-react'
import {Dialog} from './Research'
import {clock,errorText,n,pct,request,safeUrl,type Asset,type Evidence,type Reference,type Status} from './api'
import './oriane.css'

type Mode='refresh'|'select'|'saved'
export type SearchControls={
  status:Status|null,searching:boolean,locked:boolean,existing:boolean,
  apply:(mode:Mode,ids?:string[])=>Promise<boolean>
}
const platform=(name:string)=>({tiktok:'TikTok',instagram:'Instagram',youtube:'YouTube'}[name]||name)
const source=(asset:Asset)=>asset.evidence.discovery??asset.evidence
const fresh=(e:Evidence)=>e.status==='live'&&!e.cached
const timestamp=(s?:string)=>s?new Intl.DateTimeFormat('en-GB',{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit',timeZoneName:'short'}).format(new Date(s)):''
const rate=(v:number)=>v>0&&v<.0001?'<0.01%':pct(v,2)
const topic=(r:Reference)=>r.matched_topic!==false
const handle=(s:string)=>'@'+s.replace(/^@/,'')
const searchable=(r:Reference)=>[r.creator,r.caption,r.transcript,r.audio_title,r.audio_author,...(r.hashtags??[]),...(r.mentions??[]),...(r.ocr??[]),...(r.ocr_frames??[]).map(x=>x.text),...(r.transcript_chunks??[]).map(x=>x.text)].join(' ').toLowerCase()

function Thumb({row}:{row:Reference}){
  const [missing,set]=useState(false)
  return <span className="ori-thumb">{safeUrl(row.thumbnail)&&!missing?<img loading="lazy" decoding="async" src={row.thumbnail!} alt="" referrerPolicy="no-referrer" onError={()=>set(true)}/>:<ImageOff size={17}/>}</span>
}

function Numbers({data}:{data:[string,string|number|null|undefined][]}){
  return <div className="ori-numbers">{data.map(([label,value])=>value!=null&&value!==''&&<div key={label}><strong>{typeof value==='number'?n(value):value}</strong><span>{label}</span></div>)}</div>
}

function Post({row:r,close,used}:{row:Reference,close:()=>void,used:boolean}){
  const chunks=r.transcript_chunks??[],frames=r.ocr_frames??[]
  const polarity=(value:number|null|undefined,confidence:number|null|undefined)=>value==null||confidence===0?null:value.toFixed(2)+(confidence!=null?' · '+pct(confidence,0)+' conf.':'')
  const comments=polarity(r.comment_sentiment,r.comment_sentiment_confidence)
  const speech=polarity(r.transcript_sentiment,r.transcript_sentiment_confidence)
  const tags=[...(r.hashtags??[]).map(t=>'#'+t.replace(/^#/,'')),...(r.mentions??[]).map(handle)]
  return <Dialog wide title="Post details" close={close}>
    <section className="scroll ori-detail" data-testid="post-detail">
      <div className="ori-profile">
        <Thumb row={r}/>
        <div>
          <a className="ori-name" href={safeUrl(r.profile_url)} target="_blank" rel="noreferrer">{handle(r.creator)}{r.verified&&<BadgeCheck size={16}/>}<ArrowUpRight size={14}/></a>
          <div className="fine">{[platform(r.platform),r.published_at?.slice(0,10),r.duration!=null?r.duration+'s':'',r.language?.toUpperCase(),r.country].filter(Boolean).join(' · ')}</div>
          {r.caption&&<p dir="auto">{r.caption}</p>}
          <a className="link" target="_blank" rel="noreferrer" href={safeUrl(r.url)}>Open original <ArrowUpRight size={14}/></a>
          <Pin reference={r}/>
        </div>
      </div>
      <Numbers data={[[ 'Views',r.views],['Likes',r.likes],['Comments',r.comments],['Shares',r.shares],
        ['Interactions',r.interactions],['Interactions / view',r.engagement_rate!=null?rate(r.engagement_rate):null],
        ['Shares / view',r.share_rate!=null?rate(r.share_rate):null],['Views / follower',r.views_per_follower!=null?r.views_per_follower.toFixed(2)+'×':null]]}/>
      <div className="note">{used?'Used in the current simulation baseline.':'Outside the current simulation baseline.'} {[...new Set([r.match_reason,...(r.reasons??[])].filter(Boolean))].join(' · ')}</div>
      {!!(chunks.length||r.transcript||frames.length||r.ocr?.length)&&<section className="ori-lines">
        <div className="line space"><h3>Inside the video</h3><small>Oriane · excerpts</small></div>
        {!!(chunks.length||r.transcript)&&<><h4>Spoken</h4>{chunks.length?chunks.map((c,i)=><div key={i}><time>{clock(c.start)}</time><span dir="auto">{c.text}</span></div>):<p dir="auto">{r.transcript}</p>}</>}
        {!!(frames.length||r.ocr?.length)&&<><h4>On screen</h4>{frames.length?frames.map((f,i)=><div key={i}><time>{clock(f.time)}</time><span dir="auto">{f.text}</span></div>):<p dir="auto">{r.ocr?.join(' · ')}</p>}</>}
        <div className="note">Automatic transcription and text recognition can contain errors.</div>
      </section>}
      {r.audio_title&&<div className="ori-audio"><AudioLines size={16}/><span>{[r.audio_title,r.audio_author,r.audio_type].filter(Boolean).join(' · ')}</span></div>}
      <Numbers data={[[ 'Followers',r.followers],['Following',r.following],['Posts',r.posts],['Interactions / follower',r.interactions_per_follower!=null?pct(r.interactions_per_follower,2):null],
        ['Popular comments',r.popular_comment_count],['Comment polarity',comments],['Speech polarity',speech]]}/>
      {(comments||speech)&&<div className="note">Oriane sentiment estimates range from −1 to +1. Zero-confidence estimates are hidden.</div>}
      {!!r.coauthors?.length&&<p>Co-authors · {r.coauthors.map(handle).join('  ')}</p>}
      {!!tags.length&&<p className="note" dir="auto">{tags.join('  ')}</p>}
      <small>Oriane · {r.projection} · {r.id}</small>
    </section>
  </Dialog>
}

function LiveDialog({asset,controls,close,mode,count,confirm}:{asset:Asset,controls:SearchControls,close:()=>void,mode:Mode,count:number,confirm:()=>void}){
  const {status,existing}=controls,live=mode==='refresh'
  return <Dialog title={live?'Search Oriane live?':'Use these references?'} close={close}>
    <div className="ori-summary">
      <strong>{live?platform(asset.context.platform)+' · '+asset.context.category:count+' selected posts'}</strong>
      <span>{live?'Up to '+n(status?.oriane_max)+' credits':'No new credits'}</span>
    </div>
    {live&&<p>{asset.sample?'Oriane will receive the SOL product frame at 7.8s and citrus drink search terms.':'Oriane will receive your search settings, including any creator handle'+(status?.oriane_text?' and extracted text':'')+'. Your video stays local.'} This requests a new search even if a previous result is cached.</p>}
    <p>{existing?'This opens a new project with a separate comparison. ':''}The same reference set will be used for both cuts. {live?'If the search fails, your current results stay in place.':'You can adjust the selection again.'}</p>
    <div className="buttons"><button className="secondary" onClick={close}>Cancel</button><button className="primary" data-testid="confirm-references" onClick={confirm}>{live?'Search now':'Start new test'}<ArrowRight size={15}/></button></div>
  </Dialog>
}

export function SourceLink({asset,open}:{asset:Asset,open:()=>void}){
  const e=source(asset)
  const label=e.status==='reports'?'Report examples':fresh(e)?'Live search':e.selected?'Selected posts':e.status==='saved'?'Saved search':'Cached search'
  return <button className="ori-open" onClick={open}>
    <span className="ori-stack">{e.records.filter(topic).slice(0,3).map(r=><Thumb key={r.id} row={r}/>)}</span>
    <span><strong>Oriane · {label}</strong><span>{asset.prior?.reference_count||0} posts in baseline{asset.evidence.discovery?' · Explore matches':''}</span></span>
    <ChevronRight size={16}/>
  </button>
}

function Match({r,show}:{r:Reference,show:()=>void}){
  const line=r.transcript_chunks?.find(x=>x.start<=3)
  return <button className="ori-match" data-testid="match" onClick={show}>
    <Thumb row={r}/>
    <span className="ori-copy">
      <strong>{handle(r.creator)}{r.verified&&<BadgeCheck size={13}/>}</strong>
      <small>{[platform(r.platform),r.published_at?.slice(0,10),r.duration!=null?r.duration+'s':''].filter(Boolean).join(' · ')}</small>
      <span dir="auto">{line?'“'+line.text+'”':r.caption||r.ocr?.join(' ')||r.audio_title||r.reasons?.join(' · ')}</span>
      <small>{[r.views!=null?n(r.views)+' views':'',r.shares!=null?n(r.shares)+' shares':'',r.share_rate!=null?rate(r.share_rate):''].filter(Boolean).join(' · ')}</small>
    </span>
    <ChevronRight size={15}/>
  </button>
}

function History({e,show}:{e:Evidence,show:(r:Reference)=>void}){
  const c=e.creator_benchmark
  if(!c)return null
  return <details className="ori-history"><summary>{handle(c.creator)} · creator baseline <ChevronDown size={14}/></summary>
    <Numbers data={[[ 'Prior posts',c.count],['Followers',c.followers],['Median views',c.median_views],['Median shares / view',c.median_share_rate!=null?pct(c.median_share_rate,2):null]]}/>
    <p className="note">This account’s recent posts are shown separately from the topic search.</p>
    {c.records.map(r=><Match r={r} key={r.id} show={()=>show(r)}/>)}
  </details>
}

function VisualSearch({asset,show,seek}:{asset:Asset,show:(r:Reference)=>void,seek:(t:number)=>void}){
  const frames=asset.features.keyframes
  const [index,pick]=useState(0),[confirm,ask]=useState(false),[busy,wait]=useState(false),[error,fail]=useState('')
  const [found,set]=useState<Record<number,{records:Reference[],retrieved_at:string,credits_consumed:number,cached:boolean}>>({})
  const match=found[index]
  async function send(){
    ask(false);wait(true);fail('')
    try{
      const results=await request<typeof match>('/api/assets/'+asset.id+'/visual',{index,consent:true})
      set({...found,[index]:results})
    }catch(err){fail(errorText(err))}
    finally{wait(false)}
  }
  if(!frames.length)return null
  return <div className="ori-visual">
    <div className="ori-frames">{frames.map((f,i)=><button key={i} aria-label={'Find frames like '+clock(f.time)} disabled={busy} aria-pressed={index===i} onClick={()=>{pick(i);seek(f.time);fail('')}}>
      <img src={f.url} alt=""/><span>{f.time.toFixed(1)}s</span>
    </button>)}</div>
    <button className="secondary stretch" disabled={busy} data-testid="frame-search" onClick={()=>ask(true)}>{busy?<LoaderCircle className="spin" size={14}/>:<Search size={14}/>}Match frame at {frames[index].time.toFixed(2)}s</button>
    {error&&<p role="alert">{error}</p>}
    {match&&<>
      <p className="note">{match.records.length} visual results · {timestamp(match.retrieved_at)} · {match.credits_consumed} credits used. Topic and image matches stay outside the model.</p>
      {match.records.map(r=><Match key={r.id} r={r} show={()=>show(r)}/>)}
    </>}
    {confirm&&<Dialog title="Match this frame?" close={()=>ask(false)}>
      <div className="ori-plan"><img src={frames[index].url} alt="Selected frame"/><div><strong>{asset.name}</strong><div className="line">{frames[index].time.toFixed(2)}s</div></div></div>
      <p>Send this single JPEG and the current search terms to Oriane for visual search. It can remain in your Oriane workspace. Continue only if you have permission to share the frame.</p>
      <div className="ori-summary"><strong>Up to 6 visual matches</strong><span>Up to 14 credits</span></div>
      <div className="buttons"><button className="secondary" onClick={()=>ask(false)}>Cancel</button><button data-testid="send-frame" className="primary" onClick={send}>Send frame</button></div>
    </Dialog>}
  </div>
}

export function Oriane({asset,controls,seek}:{asset:Asset,controls:SearchControls,seek:(s:number)=>void}){
  const e=source(asset),b=e.benchmark,hasSearch=['live','saved'].includes(e.status)
  const {status,locked,searching,existing,apply}=controls
  const [dialog,setDialog]=useState<Mode>(),[post,show]=useState<Reference>(),[term,setTerm]=useState(''),[tab,setTab]=useState('eligible')
  const [edit,select]=useState(false),[ids,setIds]=useState(()=>e.records.filter(topic).map(r=>r.id))
  const [limit,more]=useState(6)
  const selected=ids.length
  const [sort,order]=useState('relevance')
  const recommended=e.records.filter(topic)
  const [scope,setScope]=useState(false)
  const records=e.records.filter(r=>(edit||tab==='all'||tab==='eligible'&&topic(r)||tab==='openers'&&topic(r)&&r.transcript_chunks?.some(s=>s.start<=3)||tab==='visual'&&r.reasons?.some(s=>s.startsWith('SOL frame')||s==='Visual theme'))&&searchable(r).includes(term.trim().toLowerCase()))
  if(sort==='share')records.sort((a,b)=>(b.share_rate??-1)-(a.share_rate??-1))
  if(sort==='views')records.sort((a,b)=>(b.views??-1)-(a.views??-1))
  if(sort==='close')records.sort((a,b)=>Math.abs((a.duration??1e6)-asset.features.duration)-Math.abs((b.duration??1e6)-asset.features.duration))
  const toggled=(id:string)=>setIds(prev=>prev.includes(id)?prev.filter(i=>i!==id):[...prev,id])
  const mode=asset.evidence.discovery?'saved':'select'
  const title=fresh(e)?'Live search':e.selected?'Your selection':e.status==='saved'?'Saved search':hasSearch?'Cached search':'Oriane reports'
  const filters=[['eligible',e.selected?'Selected':'Matches'],['openers','Openers'],['visual','Visual'],['all','All']]
  function change(m:Mode){
    setDialog(undefined)
    void apply(m,m==='select'?ids:undefined)
  }
  function choose(m:Mode){if(existing||m==='refresh')setDialog(m);else change(m)}
  return <section className="ori" data-testid="saved-search">
    <div className="line space">
      <div>
        <h3><i className={fresh(e)?'pulse':''}/>{title}</h3>
        {e.retrieved_at&&<small>{timestamp(e.retrieved_at)}</small>}
      </div>
      {status?.oriane&&<button className="secondary" data-testid="fresh" disabled={locked||searching} onClick={()=>choose('refresh')}><RefreshCw size={14} className={searching?'spin':''}/>{searching?'Searching':'Search live'}</button>}
    </div>
    {searching&&<div className="ori-progress" role="status">Checking posts, creator data and video excerpts…</div>}
    {hasSearch&&<>
      <div className="ori-stats">
        <div className="line space"><span>{b?.count??recommended.length} of {e.records.length} posts · {b?.creators??new Set(recommended.map(r=>r.creator)).size} creators</span>
          <a className="link" data-testid="sources" href={'/api/assets/'+asset.id+'/sources.json'} download>JSON <Download size={13}/></a>
        </div>
        {!!b?.count&&<Numbers data={[[ 'Median views',b.median_views],['Shares / view',b.median_share_rate!=null?pct(b.median_share_rate,2):null],['Median length',b.median_duration!=null?b.median_duration.toFixed(1)+'s':null]]}/>}
        <details data-testid="provenance"><summary>How these posts were found <ChevronDown size={14}/></summary>
          <p>{e.selected?'You selected these posts manually. The list includes the original search results.':e.detail}</p>
          {!!e.query_terms?.length&&<p>Search terms · {[...new Set([...(e.query_terms??[]),...(e.caption_terms??[])])].join(', ')}</p>}
          <p>Counts are snapshots. The medians above describe the selected pool. Different view ranges and recent posts are sampled separately. This is a small, nonrandom comparison.</p>
          {!!b?.count&&<p>{[b.median_engagement!=null?'Median interactions per view '+pct(b.median_engagement,2):'',b.median_views_per_follower!=null?'Median views per follower '+b.median_views_per_follower.toFixed(2)+'×':''].filter(Boolean).join(' · ')}</p>}
          {!!e.coverage&&<p>Across the full search, {e.coverage.full} detailed results, {e.coverage.transcript_chunks} timed transcripts, {e.coverage.ocr_frames} with timed screen text and {e.coverage.audio_title} with audio titles.</p>}
          {e.provenance?.map((p,i)=><div className="ori-req" key={i}><span>{p.label||p.operation}</span><small>{p.projection} {p.returned!=null?'· '+p.returned:''}</small></div>)}
          <p>{fresh(e)?n(e.credits_consumed)+' credits used':'No new credits used'}{e.credits_reserved?' · '+e.credits_reserved+' reserved':''}</p>
          {e.errors?.map((err,i)=><p key={i}>{err}</p>)}
        </details>
      </div>
      <History e={e} show={show}/>
      <div className="ori-basis">
        {mode==='saved'?<><div>The sample uses {asset.prior?.reference_count} published examples. These search results are for context.</div>
          {recommended.length>0&&<button className="link" data-testid="use-saved" onClick={()=>choose('saved')} disabled={locked||searching}>Use {recommended.length} matches instead <ArrowRight size={14}/></button>}</>:
        asset.prior?.reference_count?<><div>Both cuts use {asset.prior.reference_count} qualifying posts by {asset.prior.creator_count} creators.</div>
          <button className="link" onClick={()=>setScope(!scope)}>{scope?'Hide method':'How the baseline works'}<ChevronDown size={12}/></button>
          {scope&&<p className="note">Each creator gets one vote. Only posts with at least 100 views and a usable rate qualify. The model pulls the median of creator rates toward a fixed assumption. The resulting starting rate is {pct(asset.prior.prior_rate,2)}. It is a simulation input.</p>}</>:
        <div>Rates use assumptions. Select at least five usable posts from three creators to set a reference baseline.</div>}
      </div>
      <div className="line space ori-pick"><h3>{edit?'Choose references':'Reference clips'}</h3>
        <button className="link" data-testid="select-posts" disabled={locked||searching} onClick={()=>{select(!edit);more(6);setTerm('');setIds(recommended.map(r=>r.id))}}>{edit?'Cancel':<><SlidersHorizontal size={13}/>Choose posts</>}</button>
      </div>
      <div className="ori-filter"><label><Search size={14}/><input type="search" placeholder="Creator, caption or speech" aria-label="Search results" value={term} onChange={ev=>{setTerm(ev.target.value);more(6)}}/></label>
        <label className="select"><select aria-label="Order results" value={sort} onChange={ev=>order(ev.target.value)}><option value="relevance">Relevance</option><option value="close">Duration</option><option value="share">Share rate</option><option value="views">Views</option></select><ChevronDown size={13}/></label></div>
      {edit?<div className="ori-selection">
        <button className="link" onClick={()=>setIds(selected?[]:e.records.map(r=>r.id))}>{selected?'Clear':'Select all'}</button>
        <button className="secondary" data-testid="apply-posts" disabled={!selected||locked||searching} onClick={()=>choose('select')}>Use {selected} posts <ArrowRight size={13}/></button>
      </div>:<div className="ori-options">{filters.map(([k,v])=><button key={k} aria-pressed={tab===k} onClick={()=>{setTab(k);more(6)}}>{v}</button>)}</div>}
      {tab==='openers'&&!edit&&<p className="note">Spoken lines starting in the first three seconds of a matching post.</p>}
      {tab==='visual'&&!edit&&status?.oriane&&(asset.sample||status.oriane_frames)&&<VisualSearch asset={asset} show={show} seek={seek}/>}
      {tab==='visual'&&!edit&&<p className="note">Topic search · {asset.sample?'Similar to the SOL frame at 7.8s.':'Visual matches for the topic description.'} Some may be outside the reference set.</p>}
      {tab==='all'&&!edit&&<p className="note">Includes keyword and visual results outside the reference set.</p>}
      {records.slice(0,limit).map(r=><div key={r.id} className="ori-row">
        {edit&&<button className="ori-check" aria-label={'Include '+r.creator} role="checkbox" aria-checked={ids.includes(r.id)} onClick={()=>toggled(r.id)}>{ids.includes(r.id)&&<Check size={14}/>}</button>}
        <Match r={r} show={()=>show(r)}/>
        {!edit&&<Pin compact reference={r}/>}
      </div>)}
      {!records.length&&<p>No matching posts. <button className="link" onClick={()=>{setTab('all');setTerm('')}}>Show all results</button></p>}
      {records.length>limit&&<button className="ghost stretch" onClick={()=>more(limit+10)}>Show more · {records.length-limit} remaining <ChevronDown size={13}/></button>}
    </>}
    {dialog&&<LiveDialog asset={asset} controls={controls} close={()=>setDialog(undefined)} mode={dialog} count={selected} confirm={()=>change(dialog)}/>}
    {post&&<Post row={post} close={()=>show(undefined)} used={!!asset.prior?.reference_ids.includes(post.id)}/>}
  </section>
}

type Plan={duration:number,changes:string[],segments:{start:number,end:number,speed?:number}[],reference_count:number,sent_references:number,max_acu:number|null}
export function PlanReview({asset,simulation,close,send,status}:{asset:Asset,simulation:string,close:()=>void,send:()=>void,status:Status|null}){
  const [plan,set]=useState<Plan>(),[error,fail]=useState('')
  const api=status?.devin_mode==='api'
  useEffect(()=>{
    let active=true
    request<Plan>('/api/simulations/'+simulation+'/plan').then(p=>{if(active)set(p)}).catch(err=>{if(active)fail(errorText(err))})
    return ()=>{active=false}
  },[simulation])
  const dur=asset.features.duration
  return <Dialog title="Optimize with Devin" close={close}>
    {error?<p role="alert">{error}</p>:!plan?<p className="line"><LoaderCircle className="spin" size={15}/>Reading edit plan…</p>:<>
      <div className="ori-plan">
        <img src={asset.features.keyframes[0]?.url} alt=""/>
        <div><strong>{asset.name}</strong><div className="line">{dur.toFixed(2)}s <ArrowRight size={16}/> {plan.duration.toFixed(2)}s</div>
          <div className="ori-trim">{plan.segments.map((s,i)=><span key={i} style={{left:pct(s.start/dur),width:pct((s.end-s.start)/dur)}}/>)}</div>
        </div>
      </div>
      {plan.changes.length?plan.changes.map((c,i)=><p key={i}>Proposed edit · {c.replace(/^Removed /,'Remove ').replace(/^Trimmed /,'Trim ').replace(/^Shortened /,'Shorten ')}</p>):<p>The current edit plan keeps the full timeline. Rendering may produce an equivalent cut.</p>}
      <div className="ori-summary"><strong>Devin {api?'Cloud':'CLI'}</strong><span>{api?'Limit · '+plan.max_acu+' ACU':'Local session'}</span></div>
      <p>{api?'Shares the normalized video, extracted speech and text, simulation summary, '+plan.sent_references+' reference records and an edit plan.':'The CLI receives a numeric edit plan and can access the local working copy.'} Your original is preserved.</p>
      <p className="note">This starts a new session and can use credits. Only continue with authorized material.</p>
    </>}
    <div className="buttons"><button className="secondary" onClick={close}>Cancel</button><button className="primary" data-testid="consent" disabled={!plan} onClick={send}><WandSparkles size={16}/>Send to Devin</button></div>
  </Dialog>
}
