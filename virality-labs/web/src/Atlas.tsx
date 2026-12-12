import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowLeft,ArrowUpRight,ChevronDown,ChevronLeft,ChevronRight,Download,Info,LoaderCircle,Search,X} from 'lucide-react'
import {errorText,n,request,safeUrl} from './api'
import './atlas.css'

type Row={title:string,collection:string,platform:string,topic:string,url:string|null,source:string,
  metrics:Record<string,number|string>,details:Record<string,unknown>}
type Data={posts:number,points:number,duplicates:number,fields:Record<string,number>,collections:Record<string,number>,rows:Row[]}
const labels:Record<string,string>={published_at:'Published',views:'Views',likes:'Likes',shares:'Shares',comments:'Comments',duration:'Duration',
  ocr_frames:'On-screen text',engagement_basis:'Rate definition',transcript_chunks:'Timed transcript'}
const name=(s:string)=>labels[s]??s[0].toUpperCase()+s.slice(1).replaceAll('_',' ')
const pageSize=40
function value(key:string,v:unknown,short=false):string{
  if(v==null)return '—'
  if(key==='published_at')return short?String(v).slice(0,10):String(v).replace('T',' ').replace('.000Z',' UTC')
  if(key==='duration')return v+' s'
  if(key==='engagement_basis')return v==='reported_unspecified'?'Report did not specify denominator':'Interactions per view'
  if(typeof v==='number'){
    if(key==='engagement_rate'||key==='share_rate')return (100*v).toLocaleString('en-US',{maximumFractionDigits:5})+'%'
    return v.toLocaleString('en-US',{maximumFractionDigits:6})
  }
  if(typeof v==='boolean')return v?'Yes':'No'
  if(Array.isArray(v))return v.map(x=>typeof x==='string'?x:(x.start??x.time)+'s · '+x.text).join(typeof v[0]==='string'?', ':'\n')
  return String(v)
}

function Detail({row,fields,back}:{row:Row,fields:string[],back:()=>void}){
  const link=safeUrl(row.url)
  const source=safeUrl(row.source)||(row.collection==='Study'?'/research/study-manifest.json':undefined)
  return <section className="at-detail">
    <button className="at-back link" onClick={back}><ArrowLeft size={15}/> All results</button>
    <div className="eyebrow"><span className="spark"/>{row.collection} · {row.platform}</div>
    <h3>{row.title}</h3>
    <div className="line space"><span>{row.topic}</span><small>{Object.keys(row.metrics).length}/{fields.length} fields</small></div>
    <div className="at-values">{fields.map(k=><div key={k}><small>{name(k)}</small><strong>{value(k,row.metrics[k],true)}</strong></div>)}</div>
    {row.metrics.published_at&&<small>{value('published_at',row.metrics.published_at)}</small>}
    {row.collection==='Study'&&<p>Study records omit handles, captions and links. Post numbers identify rows in this snapshot.</p>}
    {row.collection==='Reports'&&<p>{row.details.rounded_counts?'Counts are rounded. ':''}A dash means the report supplied no value.</p>}
    <div className="line">{link&&<a target="_blank" rel="noreferrer" className="secondary" href={link}>Open post <ArrowUpRight size={14}/></a>}
      <a target="_blank" rel="noreferrer" className="ghost" href={source}>{row.collection==='Study'?'Search manifest':row.collection==='Reports'?'Source report':'API documentation'}<ArrowUpRight size={14}/></a></div>
    <div className="at-context"><strong>Additional context</strong><small>Excluded from total</small></div>
    {Object.entries(row.details).sort(([a],[b])=>Number(b==='caption')-Number(a==='caption')).map(([k,v])=>{
      const text=value(k,v)
      return text.length>75?<details key={k}><summary>{name(k)} <ChevronDown size={14}/></summary><p>{text}</p></details>:
        <div key={k} className="at-prop"><span>{name(k)}</span><span>{text}</span></div>
    })}
  </section>
}

function Browse({data}:{data:Data}){
  const [q,search]=useState(''),[source,filter]=useState(''),[topic,choose]=useState(''),[sort,order]=useState('')
  const [picked,select]=useState<Row>(),[page,go]=useState(0),[info,show]=useState(false)
  const list=useRef<HTMLDivElement>(null)
  function reset(p=0){go(p);select(undefined);list.current?.scrollTo(0,0)}
  const fields=Object.keys(data.fields)
  const query=q.trim().toLowerCase()
  const options=data.rows.filter(r=>!source||r.collection===source)
  const rows=options.filter(r=>(!topic||r.topic===topic)&&(!query||JSON.stringify(r).toLowerCase().includes(query)))
  if(sort)rows.sort((a,b)=>sort==='published_at'?String(b.metrics[sort]??'').localeCompare(String(a.metrics[sort]??'')):
    Number(b.metrics[sort]??-1)-Number(a.metrics[sort]??-1))
  const visible=rows.slice(page*pageSize,(page+1)*pageSize)
  const active=picked??visible[0]
  function menu(title:string,current:string,items:string[],change:(v:string)=>void){
    return <label><select aria-label={title} value={current} onChange={e=>{change(e.target.value);reset()}}>
      <option value="">{title}</option>
      {items.map(x=><option key={x} value={x}>{labels[x]??x}</option>)}</select><ChevronDown size={13}/></label>
  }
  return <>
    <div className="at-total">
      <h2>{n(data.points)} data points</h2><span>from {n(data.posts)} posts</span>
      <button className="link" aria-expanded={info} onClick={()=>show(!info)}><Info size={15}/> How we count</button>
    </div>
    {info?<div className="at-rules">
      <p>Each published date, duration, view count, like count, comment count or share count contributes once per post. Zero counts. Missing fields, identifiers, computed rates and profile data add nothing. Platform IDs are matched against study hashes. {data.duplicates} duplicate rows removed.</p>
      <p>{Object.entries(data.collections).map(([k,v])=>k+' '+n(v)).join(' · ')}. Search snapshots and curated examples have selection bias. Counts reflect retrieval time. The simulator uses only eligible references in the selected panel to set a starting rate. This library shows wider coverage.</p>
    </div>:<div className="at-bars">{fields.map(k=><div key={k}><small>{name(k)}</small>
      <b>{n(data.fields[k])}</b><i><span style={{width:100*data.fields[k]/data.posts+'%'}}/></i></div>)}</div>}
    <div className="at-tools">
      <label><Search size={15}/><input type="search" placeholder="Search posts, text or platform" aria-label="Search posts" value={q}
        onChange={e=>{search(e.target.value);reset()}}/></label>
      {menu('All sources',source,Object.keys(data.collections),s=>{filter(s);choose('')})}
      {menu('All topics',topic,[...new Set(options.map(r=>r.topic))].sort(),choose)}
      {menu('Sort by',sort,fields,order)}
    </div>
    <div className={'at-grid'+(picked?' at-open':'')}>
      <section className="at-list">
        <div className="at-pager"><strong>{n(rows.length)} {rows.length===1?'post':'posts'}</strong><span className="spacer"/>
          <small>{rows.length?page*pageSize+1:0}–{page*pageSize+visible.length}</small>
          <button aria-label="Previous posts" className="icon" disabled={!page} onClick={()=>reset(page-1)}><ChevronLeft/></button>
          <button aria-label="Next posts" className="icon" disabled={(page+1)*pageSize>=rows.length} onClick={()=>reset(page+1)}><ChevronRight/></button>
        </div>
        <div ref={list} className="at-rows">
          {!visible.length&&<p>No matches. Try another topic or search term.</p>}
          {visible.map((r,i)=><button key={i} className="at-row" aria-pressed={r===active} onClick={()=>select(r)}>
            <span><strong>{r.title}</strong><small>{r.topic} · {r.platform}</small></span>
            <small>{r.collection}<br/>{value('published_at',r.metrics.published_at,true)}</small>
            <span>{r.details.rounded_counts?'≈':''}{value('views',r.metrics.views)}<small>views</small></span><ChevronRight size={13}/>
          </button>)}
        </div>
      </section>
      {active&&<Detail key={data.rows.indexOf(active)} row={active} fields={fields} back={()=>select(undefined)}/>}
    </div>
  </>
}

export function Atlas({close}:{close:()=>void}){
  const ref=useRef<HTMLDialogElement>(null)
  const [data,set]=useState<Data>(),[error,fail]=useState('')
  useEffect(()=>{const d=ref.current!;d.showModal();request<Data>('/api/atlas').then(set).catch(e=>fail(errorText(e)));return()=>d.close()},[])
  return createPortal(<dialog className="atlas" data-testid="atlas-dialog" ref={ref} aria-label="Oriane data explorer" onCancel={close} onClick={e=>{if(e.target===ref.current)close()}}>
    <div className="at-inner">
      <div className="line"><div className="eyebrow"><span className="spark"/>Oriane · Data explorer</div><span className="spacer"/>
        <a className="icon" aria-label="Download all posts as JSON" title="Download all posts as JSON" href="/api/atlas" download="oriane-atlas.json"><Download/></a>
        <button className="icon" aria-label="Close data explorer" onClick={close}><X/></button></div>
      {data?<Browse data={data}/>:error?<p role="alert">{error}</p>:<LoaderCircle className="spin"/>}
    </div>
  </dialog>,document.body)
}
