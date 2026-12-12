import {RefreshPost} from './RefreshPost'
import {PostSignals} from './PostSignals'
import {SignalField} from './SignalField'
import {useEffect,useRef,useState} from 'react'
import {ArrowUpRight,ArrowRight,ChevronDown,FileText,LoaderCircle,Orbit,Play,Radio,Upload} from 'lucide-react'
import {n,pct,clock,type Asset,type Status} from './api'
import {cohort,cues,date,position,rate} from './postBrief'
import {Surprise} from './Surprise'
import {Pin} from './Boards'
import './reference.css'

const origin='https://www.tiktok.com'
type Props={editor:()=>void,asset:Asset,start:(population:number,seed:number)=>void,resume:boolean,busy:boolean,status:Status|null,create:()=>void}

export function Reference({asset,start,resume,busy,create,editor,status}:Props){
  const m=asset.reference_trial!,post=asset.source_post!,r=post.record,b=post.baseline
  const player=useRef<HTMLIFrameElement>(null),pending=useRef<number|null>(null)
  const [paused,setPaused]=useState(false)
  const [play,loadPlayer]=useState(false)
  const [time,setTime]=useState(0),[ready,setReady]=useState(false),[failed,setFailed]=useState(false)
  const [brief,showBrief]=useState(false),[tab,setTab]=useState('Post'),[query,filter]=useState('All')
  const [population,setPopulation]=useState(10000)
  const [speed,update]=useState('')
  const all=cues(r)
  const lines=all.filter(c=>query==='All'||c.kind===query)
  const active=lines.reduce((last,c,i)=>c.at<=time?i:last,-1)
  const selected=lines[active]
  const contains=!!(b?.quartiles.length&&b?.observed_rate!=null)
  const stats=[['Views',r.views],['Likes',r.likes],['Comments',r.comments],['Shares',r.shares]] as const
  useEffect(()=>{
    function receive(e:MessageEvent){
      if(e.origin!==origin||e.source!==player.current?.contentWindow||!e.data?.['x-tiktok-player'])return
      const {type,value}=e.data
      if(type==='onPlayerReady'){
        setReady(true)
        if(pending.current!==null){
          send('seekTo',pending.current);send('play');pending.current=null;update('')
        }
      }
      if(type==='onStateChange')setPaused(value===2||value===0)
      if(type==='onCurrentTime'&&Number.isFinite(value?.currentTime)){
        setTime(value.currentTime);setReady(true)
      }
      if(type==='onPlayerError')setFailed(true)
    }
    window.addEventListener('message',receive)
    return ()=>window.removeEventListener('message',receive)
  },[])
  function send(type:string,value?:number){
    player.current?.contentWindow?.postMessage({type,value,'x-tiktok-player':true},origin)
  }
  function seek(to:number){
    loadPlayer(true);setTime(to)
    if(!ready||failed){pending.current=to;update('Opening TikTok at '+to.toFixed(2)+'s…');return}
    update('');send('seekTo',to);send('play')
  }
  const pctAt=(s:number)=>pct(Math.min(1,s/m.duration),3)
  return <main className="workspace analysis refdesk">
    <section className="editor">
      <div className="rd-head">
        <div className="eyebrow"><Radio size={15}/>TikTok · Oriane</div>
        {play&&paused&&<button className="rd-resume" onClick={()=>seek(time>=m.duration-.4?0:time)}><Play size={12}/>Resume</button>}
        <a target="_blank" rel="noreferrer" href={m.url}>Original post <ArrowUpRight size={14}/></a>
      </div>
      <div className="rd-cinema">

        <SignalField asset={asset} time={time} seek={seek}/><div className="rd-screen">
          {!play?<button className="rd-cover" onClick={()=>loadPlayer(true)} aria-label="Play TikTok">
            {r.thumbnail&&<img src={r.thumbnail} alt=""/>}<span><Play fill="currentColor" size={22}/></span><small>Watch on TikTok</small>
          </button>:<iframe ref={player} title={'TikTok · @'+m.creator} src={m.embed_url+'?autoplay=1&rel=0&music_info=0&description=0'}
            allow="autoplay; encrypted-media; fullscreen; picture-in-picture" allowFullScreen referrerPolicy="strict-origin-when-cross-origin"/>}
        </div>
      </div>
      <div className="rd-timeline">
        <div className="line space">
          <small>{clock(time)} <span>/ {clock(m.duration)}</span></small>
          <button onClick={editor}>Edit timeline · {n(all.length)} cues <ArrowRight size={13}/></button>
        </div>
        <div className="rd-rails" onClick={e=>{const rect=e.currentTarget.getBoundingClientRect();seek((e.clientX-rect.left)/rect.width*m.duration)}}>
          {['Speech','Screen text'].map((kind,i)=><div key={kind}>{all.filter(c=>c.kind===kind).map((c,j)=>
            <i key={j} className={'rd-cue rd-k'+i} style={{left:pctAt(c.at),width:pctAt(c.end?c.end-c.at:m.duration*.009)}}/>)}</div>)}
          <b style={{left:pctAt(time)}}/>
        </div>
        <div className="line space rd-key"><span>Speech</span><span>Screen text</span><small>Indexed excerpts</small></div>
        {failed||speed?<p>{failed?'TikTok playback is unavailable here. Open the original post or use the timed text.':speed}</p>:
          <p dir="auto">{selected?.text||'Select a marker to jump to a moment.'}</p>}
      </div>
    </section>
    <aside className="panel">
      <div className="tabs">{['Post','Timeline','Signals','Model'].map(s=><button className={tab===s?'active':''} onClick={()=>setTab(s)} key={s}>{s}</button>)}</div>
      <div className="scroll" key={tab}>
        {tab==='Post'?<>
          <div className="line space"><div className="eyebrow"><span className="spark"/>{post.cached?'Saved':'Live'} · Oriane</div><Pin reference={r}/></div>
          <h2>@{m.creator}</h2>
          <div className="fine">{date(m.published_at)} · {m.duration}s · {m.topic}</div>
          <p dir="auto">{r.caption.length>=219?r.caption.slice(0,215).replace(/\s+\S*$/,'')+'…':r.caption}</p>
          <div className="rd-stats">{stats.map(([label,v])=><div key={label}><b>{n(v)}</b><span>{label}</span></div>)}</div>
          <RefreshPost post={post} enabled={!!status?.oriane}/>
          {contains&&b&&<article>
            <h3>Interactions per view</h3>
            <p>{position(b)||cohort(b)}</p>
            {r.likes!=null&&r.shares!=null&&r.comments!=null&&!!r.views&&<small>({n(r.likes)} likes + {n(r.comments)} comments + {n(r.shares)} shares) ÷ {n(r.views)} views</small>}
            {[b.observed_rate!,b.quartiles[1]].map((v,i)=><div className="rd-bar" key={i}><span>{i?'Median':'This video'}</span>
              <i><b style={{width:pct(v/Math.max(b.observed_rate!,b.quartiles[1],.00001))}}/></i>{rate(v)}</div>)}
            <small>{cohort(b)}</small>
          </article>}
          <div className="rd-box">
            <h3>What to try in your cut</h3>
            <p>{all.some(c=>c.kind==='Screen text'&&c.at<=3)?'The opening already carries text. Test your first line on screen against the same shot with speech alone.':'Try a second cut that shows the result before the introduction. Keep the rest of the edit identical.'}</p>
            <button onClick={()=>showBrief(true)}>Write a creative brief <ArrowRight size={15}/></button>
          </div>
          <details><summary>Source and measurement <ChevronDown size={15}/></summary>
            <p>Oriane retrieved this post on {date(m.retrieved_at,true)}. The player can show newer counts. Interactions include likes, shares and comments. Historical comparisons do not establish cause.</p>
            <p>{post.detail}</p>
          </details>
        </>:tab==='Signals'?<PostSignals post={post}/>:tab==='Timeline'?<>
          <h2>Find the opening.</h2>
          <p>Select a speech or screen cue to seek in the original player. Timecodes refer to excerpts, so a marker can cover several words.</p>
          <div className="rd-filter">{['All','Speech','Screen text'].map(v=><button key={v} aria-pressed={v===query} onClick={()=>filter(v)}>{v}</button>)}</div>
          {lines.map((c,i)=><button key={i} className="rd-moment" aria-pressed={active===i} onClick={()=>seek(c.at)}>
            <small><Play size={11}/>{c.at.toFixed(1)}s · {c.kind}</small><span dir="auto">{c.text}</span>
          </button>)}
          {!lines.length&&<p>No timed excerpts for this filter.</p>}
        </>:<>
          <div className="eyebrow"><span className="spark"/>Neurascope</div>
          <h2>Inside this trial</h2>
          <p>The simulation uses a public post as a reference. Its observed results are held out of the calculation.</p>
          <article><h3>01 · Select a baseline</h3><p>{m.selection}</p>
            <div className="rd-stats">{[[m.reference_count,'Posts'],[m.creator_count,'Creators'],[pct(m.prior_rate,2),'Starting rate']].map(([v,l])=><div key={l}><b>{v}</b><span>{l}</span></div>)}</div>
            <p>Each creator contributes their median interaction rate. We pull the median across creators toward a 6% assumption to reduce the influence of a small group.</p>
          </article>
          <article><h3>02 · Measure available cues</h3><p>{m.duration}s duration{m.word_count?' · '+m.word_count+' words · '+(m.word_count/m.duration).toFixed(1)+' words per second':''}.</p>
            <p>{m.text_basis} Text density caps at 3 words per second.</p><p>Neutral inputs · {m.neutral.join(', ')}.</p></article>
          <article><h3>03 · Replay the feed</h3><p>Each profile can watch, skip or share. Peer deliveries, previous exposures and memory affect the next tick. Select any dot to inspect its probability and draw.</p></article>
          <p className="note">{m.limitation}</p>
          <a className="link" href="/science" target="_blank" rel="noopener">Read the evidence <ArrowUpRight size={14}/></a>
        </>}
      </div>
      <div className="actions">
        {!resume&&<div className="line space rd-seed"><label htmlFor="rd-size">Simulated viewers</label>
          <select id="rd-size" value={population} onChange={e=>setPopulation(+e.target.value)}>{[1000,10000,50000,100000].map(x=><option key={x} value={x}>{n(x)}</option>)}</select></div>}
        <button data-testid="simulate" className="primary stretch big" disabled={busy} onClick={()=>start(population,42)}>{busy?<LoaderCircle className="spin" size={16}/>:<Orbit size={17}/>}{resume?'View simulation':'Run simulation'}<ArrowRight size={16}/></button>
        <div className="rd-tools"><button onClick={()=>showBrief(true)}><FileText size={15}/>Creative brief</button><button onClick={create}><Upload size={15}/>Use my footage</button></div>
        <small>Reference only · Upload your own source to render edits.</small>
      </div>
    </aside>
    {brief&&<Surprise initialBrief initial={post} allowLive={false} onUse={create} close={()=>showBrief(false)} />}
  </main>
}
