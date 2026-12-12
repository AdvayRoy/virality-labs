import {Matchup} from './Matchup'
import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,ArrowUpRight,BadgeCheck,ChevronDown,Eye,ImageOff,LoaderCircle,Search,X} from 'lucide-react'
import {Pin} from './Boards'
import {errorText,n,request,type Bench,type Reference} from './api'
import {date,excerpt,handle,rate,thumbnail,tiktok,type Post} from './postBrief'
import './discovery.css'

const fields={caption:'Caption',transcript:'Speech',onScreenText:'On screen'}
type Field=keyof typeof fields
type Item=Reference & {rank?:number|null,eligible?:boolean}
export type SearchResult={
  status:'live'|'empty',term:string,field:Field,records:Item[],benchmark:Bench,
  analysis:{returned:number,usable:number,creators:number,eligible:number,images:number},
  cached:boolean,partial:boolean,credits_consumed:number,retrieved_at:string,detail:string
}
type Props={close:()=>void,open:(post:Post)=>void,live:boolean,initial?:SearchResult}
type Sort='covers'|'latest'|'views'|'interactions'|'shares'
type CardProps={row:Item,mode:'saved'|'opened'|'inspect'|'source',busy:boolean,loading:boolean,inspect:()=>void}

function interactions(r:Item) {
  if(!r.views||r.likes==null||r.comments==null||r.shares==null) return null
  return (r.likes+r.comments+r.shares)/r.views
}
function value(row:Item,sort:Sort) {
  if(sort==='covers') return Number(!!thumbnail(row.thumbnail))
  if(sort==='latest') return Date.parse(row.published_at||'')||0
  if(sort==='interactions') return interactions(row)??-1
  return row[sort]??-1
}
function indexed(r:Item,field:Field) {
  if(field==='caption') return r.caption
  if(field==='transcript') return [r.transcript,...(r.transcript_chunks||[]).map(x=>x.text)].join(' ')
  return [...(r.ocr||[]),...(r.ocr_frames||[]).map(x=>x.text)].join(' ')
}
function issue(text:string) {
  if(Array.from(text).length<2||Array.from(text).length>80||!/[\p{N}\p{L}]/u.test(text)) return 'Use 2–80 characters and include a letter or number.'
  if(/@|:\/\/|www\.|\b[\w-]+\.[a-z]{2,}(?:\b|\/)|\d[\d ().-]{7,}\d|[\p{Cc}\p{Cf}\p{Cs}]/iu.test(text))
    return 'Use a brand name or phrase. Leave out web links, handles and contact details.'
  return ''
}

function Card({row:r,mode,busy,loading,inspect}:CardProps) {
  const [broken,hide]=useState(false)
  const src=thumbnail(r.thumbnail)
  const url=tiktok(r.url)
  const author=handle(r),rateValue=interactions(r)
  const caption=excerpt(r.caption,155)
  const cost=mode==='inspect'?'Up to 48 credits':'0 credits'
  const action=mode==='source'?'TikTok':mode==='opened'?'Reopen':mode==='saved'?'Open':'Inspect'
  return <article className="ds-card" data-testid="discovery-card">
    <div className="ds-visual">
      <button type="button" className="ds-cover" aria-label={action+' '+author+' · '+cost} disabled={busy||!url} onClick={inspect}>
        {src&&!broken?<img alt="" loading="lazy" decoding="async" referrerPolicy="no-referrer" src={src} onError={()=>hide(true)}/>:
          <span className="ds-fallback"><ImageOff size={20}/><small>Cover unavailable</small></span>}
        <span className="ds-overlay"/>
        <span className="ds-chips">
          {r.duration!=null&&<span>{n(r.duration)}s</span>}
          {r.rank!=null&&<span title="Rank by interactions per view in this search">Rate #{r.rank}</span>}
        </span>
        <span className="ds-inspect">
          {loading?<><LoaderCircle size={15} className="spin"/>Opening…</>:<>
            {action}<small>{mode==='inspect'?'≤48 credits':'Free'}</small><ArrowRight size={15}/>
          </>}
        </span>
      </button>
      <Pin compact reference={r}/>
    </div>
    <div className="ds-name">
      {url?<a href={url} target="_blank" rel="noreferrer" title={'Open '+author+' on TikTok'}>
        <span>{author}</span>{r.verified&&<BadgeCheck size={14} aria-label="Verified creator"/>}<ArrowUpRight size={13}/>
      </a>:<strong>{author}</strong>}
    </div>
    <p dir="auto" title={caption}>{caption||'No caption available'}</p>
    <div className="ds-data">
      <span title={n(r.views)+' views'}><Eye size={14}/>{n(r.views)}<span className="ds-sr"> views</span></span>
      <span title="Interactions per view">{rateValue==null?'—':rate(rateValue)}<span className="ds-sr"> interactions per view</span></span>
    </div>
    <details>
      <summary>{date(r.published_at)||'Post metrics'}<ChevronDown size={13}/></summary>
      <dl>
        <dt>Likes</dt><dd>{n(r.likes)}</dd>
        <dt>Comments</dt><dd>{n(r.comments)}</dd>
        <dt>Shares</dt><dd>{n(r.shares)}</dd>
      </dl>
      {r.eligible===false&&<small>Outside the search benchmark.</small>}
    </details>
  </article>
}

function Summary({result:s}:{result:SearchResult}) {
  const b=s.benchmark
  return <div className="ds-report">
    <div className="ds-source">
      <strong>{s.cached?'Cached search':'Live search'}{s.partial?' · Partial':''}</strong>
      <span>{date(s.retrieved_at,true)}</span>
      <span>{n(s.credits_consumed)} credits used</span>
    </div>
    {s.records.length>0&&<div className="ds-summary">
      <div><small>Creators</small><strong>{n(s.analysis.creators)}</strong></div>
      <div><small>Eligible posts</small><strong>{n(b.count)}</strong></div>
      <div><small>Median views</small><strong>{n(b.median_views)}</strong></div>
      <div><small>Median rate</small><strong>{b.median_engagement==null?'—':rate(b.median_engagement)}</strong></div>
    </div>}
    <details><summary>How to read this search <ChevronDown size={13}/></summary>
      <p>{s.detail}</p>
      <p>Both medians use posts with at least 100 views and complete counts for likes, comments and shares. Their sum divided by views gives the interaction rate. Dash marks indicate missing values.</p>
      <p>Rate ranks apply only within this search, with ties sharing a rank. They require at least five eligible posts and three creators. A small selection of recent posts can differ from a brand’s typical results.</p>
    </details>
  </div>
}

export function Discovery({close,open,live,initial}:Props) {
  const modal=useRef<HTMLDialogElement>(null)
  const scroll=useRef<HTMLDivElement>(null)
  const input=useRef<HTMLInputElement>(null)
  const mounted=useRef(false)
  const locked=useRef(false)
  const [examples,saveExamples]=useState<Post[]>()
  const [exampleError,failExamples]=useState(false)
  const [result,publish]=useState<SearchResult|undefined>(initial)
  const [saved,showSaved]=useState(!initial)
  const [term,typeTerm]=useState(initial?.term??'')
  const [field,chooseField]=useState<Field>(initial?.field??'caption')
  const [order,sort]=useState<Sort>('covers')
  const [error,warn]=useState('')
  const [pending,setPending]=useState<'search'|{url:string}>()
  const [history,remember]=useState<Map<string,Post>>(()=>new Map())
  useEffect(()=>{
    const d=modal.current!
    d.showModal()
    mounted.current=true
    let cancelled=false
    request<{clips:Post[]}>('/api/examples').then(data=>{
      if(!cancelled) saveExamples(data.clips.slice(0,3))
    }).catch(()=>{if(!cancelled) failExamples(true)})
    return ()=>{cancelled=true;mounted.current=false;d.close()}
  },[])

  const query=term.normalize('NFKC').trim().replace(/\s+/g,' ')
  const activeSearch=!saved ? result : undefined
  const records:Item[]=activeSearch?activeSearch.records.slice(0,20):(examples||[]).map(p=>p.record)
  const list=live||activeSearch?records:records.filter(r=>!query||indexed(r,field)?.toLowerCase().includes(query.toLowerCase()))
  const rows=[...list].sort((a,b)=>value(b,order)-value(a,order))
  const busy=pending!=null
  const changeView=(flag:boolean)=>{
    warn('');showSaved(flag);scroll.current?.scrollTo(0,0)
  }
  // Only an explicit button activation may start a billable request. No
  // prefetch, change handler, render, automatic retry or local sort can do so.
  async function search() {
    if(!live||locked.current) return
    const invalid=issue(query)
    if(invalid) {warn(invalid);input.current?.focus();return}
    locked.current=true
    setPending('search')
    warn('')
    try{
      const data=await request<SearchResult>('/api/discovery',{term:query,field})
      if(!mounted.current) return
      if(!Array.isArray(data.records) || !data.benchmark || !data.analysis) throw Error('Incomplete search response.')
      publish(data)
      sort('covers')
      changeView(false)
    }catch(e){
      if(mounted.current) warn(errorText(e))
    }finally{
      locked.current=false
      if(mounted.current)setPending(undefined)
    }
  }
  async function inspect(row:Item) {
    if(!live||locked.current||!tiktok(row.url)) return
    locked.current=true
    setPending({url:row.url})
    warn('')
    try{
      const post=await request<Post>('/api/lookup',{url:row.url})
      if(!mounted.current) return
      if(!post.record || tiktok(post.record.url)!==tiktok(row.url)) throw Error('The returned post did not match your selection.')
      remember(prev=>new Map(prev).set(row.url,post))
      open(post)
    }catch(e){
      if(mounted.current) warn(errorText(e))
    }finally{
      locked.current=false
      if(mounted.current)setPending(undefined)
    }
  }
  function dismiss(){
    mounted.current=false
    modal.current?.close()
    close()
  }
  const waiting=saved&&!examples&&!exampleError
  return createPortal(<dialog ref={modal} className="discovery" aria-labelledby="ds-title" data-testid="discovery-dialog"
    onCancel={e=>{e.preventDefault();e.stopPropagation();dismiss()}} onKeyDown={e=>e.stopPropagation()}>
    <div className="ds-shell">
      <div className="ds-top">
        <div>
          <div className="eyebrow"><span className="spark"/>Oriane · TikTok</div>
          <h2 id="ds-title">Find real posts</h2>
        </div>
        {result&&<div className="ds-switch" role="group" aria-label="Results">
          <button disabled={busy} aria-pressed={saved} onClick={()=>changeView(true)}>Examples</button>
          <button disabled={busy} aria-pressed={!saved} onClick={()=>changeView(false)}>Last search</button>
        </div>}
        <button className="icon" aria-label="Close discovery" onClick={dismiss}><X size={20}/></button>
      </div>
        {error&&<div className="ds-error" role="alert">{error}<button className="icon" aria-label="Dismiss discovery error" onClick={()=>warn('')}><X size={15}/></button></div>}
      <div className="ds-scroll" ref={scroll}>
        {(live||saved)&&<div className="ds-inputs" role="search">
          <div className="ds-query">
            <Search size={19}/>
            <input type="search" data-testid="discovery-term" ref={input} disabled={busy} autoComplete="off" spellCheck={false}
              aria-label="Brand or phrase" aria-describedby="ds-cost" placeholder={live?'Search a brand, product or phrase':'Filter the saved examples'}
              value={term} onChange={e=>{typeTerm(e.target.value);warn('')}}/>
          </div>
          <div className="ds-fields" role="group" aria-label="Search within">
            {(Object.keys(fields) as Field[]).map(f=><button key={f} type="button" disabled={busy} aria-pressed={field===f}
              onClick={()=>{chooseField(f);warn('')}}>{fields[f]}</button>)}
          </div>
          {live&&<button className="primary ds-search" data-testid="discovery-search" disabled={!query||busy}
            aria-describedby="ds-cost" onClick={()=>void search()}>
            {pending==='search'?<><LoaderCircle className="spin" size={16}/>Searching…</>:<>Search Oriane <ArrowRight size={16}/></>}
          </button>}
        </div>}
        <p className="ds-cost" id="ds-cost">{live?'Up to 40 credits to search 20 posts. Inspecting a new post uses up to 48 more. Saved examples open free.':
          saved?'Filter the saved examples at no charge. Live search needs an Oriane connection.':'These results are available locally. A live Oriane connection is required for full details.'}</p>
        {pending==='search'?<div className="ds-state" role="status"><LoaderCircle className="spin" size={22}/><h3>Searching TikTok with Oriane…</h3></div>:
        <>
          <div className="ds-heading">
            <div aria-live="polite">
              <h3>{activeSearch?'“'+activeSearch.term+'”':'Saved examples'}</h3>
              {!waiting&&<small>{n(rows.length)} {rows.length===1?'post':'posts'}{activeSearch?' · '+fields[activeSearch.field]:''}</small>}
            </div>
            {rows.length>1&&<label className="ds-sort">
              <select aria-label="Sort posts" value={order} disabled={busy} onChange={e=>sort(e.target.value as Sort)}>
                <option value="covers">Covers first</option><option value="latest">Newest first</option><option value="views">Most views</option>
                <option value="interactions">Highest rate</option><option value="shares">Most shares</option>
              </select><ChevronDown size={14}/>
            </label>}
          </div>
          {activeSearch&&<Summary result={activeSearch}/>}
          {activeSearch&&activeSearch.analysis.eligible>=2&&<details className="ds-pair">
            <summary>Compare two posts &amp; write a test brief <ChevronDown size={14}/></summary>
            <Matchup data={activeSearch} key={activeSearch.retrieved_at+activeSearch.term}/>
          </details>}
          {waiting?<div className="ds-state" role="status"><LoaderCircle size={20} className="spin"/>Loading examples…</div>:
            saved&&exampleError?<p role="alert">Saved examples couldn’t load. Reopen this panel to try again.</p>:
            !rows.length?<div className="ds-state" role="status">
              <Search size={24}/><h3>No matching posts</h3>
              <p>{live?'Try a shorter phrase or a different search field.':'Try another phrase or clear the filter.'}</p>
              <button className="secondary" onClick={()=>{if(!live)typeTerm('');input.current?.focus();input.current?.select()}}>{live?'Edit search':'Clear filter'}</button>
            </div>:<>
              <div className={'ds-grid'+(!activeSearch?' ds-examples':'')}>
                {rows.map(row=>{
                  const stored=activeSearch?history.get(row.url):examples?.find(p=>p.record.id===row.id)
                  return <Card key={row.id} row={row} busy={busy}
                    mode={stored?activeSearch?'opened':'saved':live?'inspect':'source'}
                    loading={typeof pending==='object'&&pending.url===row.url}
                    inspect={()=>{
                      if(stored)open(stored)
                      else if(live)void inspect(row)
                      else if(tiktok(row.url))window.open(tiktok(row.url),'_blank','noopener,noreferrer')
                    }}/>
                })}
              </div>
              <div className="ds-foot">Views and interactions per view · Likes, comments and shares count as interactions. Tap a creator’s name to open TikTok.</div>
            </>}
        </>}
      </div>
    </div>
  </dialog>,document.body)
}
