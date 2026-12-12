/// <reference types="vite/client" />
import {useEffect, useRef, useState} from 'react'
import {createPortal} from 'react-dom'
import {Download, LoaderCircle, Printer, X} from 'lucide-react'
import type {Decision} from './Challenge'
import {n, pct, request, type Asset, type Job, type Result, type Run} from './api'
import paperStyle from './memo.css?inline'
import './memo.css'

type Props={original:Asset,job:Job,result:Result,revised?:Run,close:()=>void}
type Fields={client:string,project:string,hypothesis:string,comment:string,owner:string}
type Scenario={id:string,label:string,delta_pp:number,wins:number,losses:number,ties:number,
  watch_pp:number,share_pp:number,engagement_pp:number}
type Check={population:number,seed:number,seeds:number,metric:string,cases:Scenario[],guidance:string}
type Report=Decision & {population:number,interval_pp:[number,number],extraction_warning:boolean}
type Still={url:string,time:number}
type Bundle={decision:Report,check:Check,frames:(Still|null)[]}
const fmt=(v:number)=>v===0?'0.00':Math.abs(v)<.005?(v>0?'<+0.005':'>−0.005'):(v>0?'+':'−')+Math.abs(v).toFixed(2)
const clean=(s:string)=>s.replace(/[\u0000-\u001f\u007f\u202a-\u202e\u2066-\u2069]+/g,' ').trim()
const outcomes:Record<string,string>={
  engagement:'like, comment, share or save on first exposure',
  retention:'complete the first playback',
  shares:'share the video within 24 hours'
}
const assumptions:Record<string,string>={
  baseline:'Default model',no_opening:'Ignore opening activity',no_social:'Remove peer delivery',
  reverse_opening:'Reverse opening preference'
}
const measured:Record<string,string>={
  engagement:'Likes, saves, comments and shares',retention:'Watches, including those with a reaction',shares:'Shares'
}

function trim(a:Asset,b:Asset){
  const edits=b.edit?.segments
  if(edits?.length!==1)return
  const {start,end,speed=1}=edits[0]
  if(start>0&&end>start&&speed===1&&end<=a.features.duration+.05&&
    Math.abs(end-start-b.features.duration)<.1)return start
}

// Only accept local, indexed frame paths. Never load third-party images or include
// an arbitrary URL in the document. Re-encoding discards metadata and trailing data.
async function still(asset:Asset):Promise<Still|null>{
  const frame=asset.features.keyframes[0]
  if(!frame || !/^[\w-]+$/.test(asset.id) ||
    !/^\/api\/assets\/[\w-]+\/frame-\d+\.jpg$/.test(frame.url) ||
    !frame.url.startsWith('/api/assets/'+asset.id+'/'))return null
  const response=await fetch(frame.url,{mode:'same-origin',redirect:'error'})
  if(!response.ok)return null
  const image=await response.blob()
  if(image.type!=='image/jpeg'||image.size>2_000_000)return null
  const bitmap=await createImageBitmap(image)
  try{
    const c=document.createElement('canvas')
    c.width=bitmap.width;c.height=bitmap.height
    const context=c.getContext('2d')
    if(!context)return null
    context.drawImage(bitmap,0,0)
    return {url:c.toDataURL('image/jpeg',.9),time:frame.time}
  }finally{bitmap.close()}
}

async function load(a:Asset,b:Asset,result:Result,revised:Run):Promise<Bundle>{
  const other=revised.result
  if(!other||b.parent_id!==a.id||result.seed!==other.seed||result.population!==other.population
     ||!(/^[\w-]+$/).test(b.id))throw Error('Complete both runs with the same viewers first.')
  const path='/api/assets/'+b.id
  const [decision,check,frames]=await Promise.all([
    request<Report>(path+'/decision'),request<Check>(path+'/sensitivity'),
    Promise.all([a,b].map(cut=>still(cut).catch(()=>null)))
  ])
  const pairs=decision.pairs
  if(check.seed!==result.seed||check.population!==result.population||decision.population!==result.population||
    decision.seeds!==check.seeds||decision.metric!==check.metric||!pairs?.length||pairs.length!==decision.seeds||
    pairs[0][0]!==result.seed||!decision.interval_pp||check.cases.length!==4||
    !Object.keys(assumptions).every(id=>check.cases.some(c=>c.id===id))||
    check.cases.find(c=>c.id==='baseline')?.delta_pp!==decision.delta_pp)
    throw Error('The comparison and assumption checks do not agree. Reopen this pair and try again.')
  return {decision,check,frames}
}

// React has already escaped all text in the preview. Serialize only the paper
// element, never the editor or app. The static file needs no scripts or network.
function documentFor(paper:HTMLElement){
  const policy="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'"
  return '<!doctype html><html lang="en"><head><meta charset="utf-8">'+
    '<meta name="viewport" content="width=device-width, initial-scale=1">'+
    '<meta http-equiv="Content-Security-Policy" content="'+policy+'">'+
    '<title>Creative decision memo · Virality Labs</title><style>'+paperStyle+'@page{size:A4;margin:0}'+
    '</style></head><body class="dm-file">'+paper.outerHTML+'</body></html>'
}

function download(doc:string,project:string){
  const url=URL.createObjectURL(new Blob([doc],{type:'text/html;charset=utf-8'}))
  const link=document.createElement('a')
  link.href=url
  link.download=(project.replace(/[^\p{L}\p{N}]+/gu,'-').slice(0,45)||'Creative')+'-decision-memo.html'
  document.body.append(link);link.click();link.remove()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
}

function printCopy(doc:string){
  const frame=document.createElement('iframe')
  frame.title='Print decision memo'
  frame.style.cssText='position:fixed;left:-2500px;top:0;width:800px;height:1100px;border:0'
  frame.setAttribute('sandbox','allow-same-origin allow-modals')
  frame.onload=()=>{
    const win=frame.contentWindow
    if(!win)return
    win.addEventListener('afterprint',()=>setTimeout(()=>frame.remove(),500),{once:true})
    win.print()
  }
  frame.srcdoc=doc
  document.body.append(frame)
  setTimeout(()=>frame.remove(),180000)
}

function SeedChart({d}:{d:Report}){
  const diffs=d.pairs!.map(([,a,b])=>(b-a)*100)
  const limit=Math.max(.01,...diffs.map(Math.abs))
  return <div className="dm-chart">
    <div className="dm-ruler"><span>B leads</span><span>A leads</span></div>
    <div className="dm-bars" role="img" aria-label={d.wins+' of '+d.seeds+' paired seeds favored B. Bars show B minus A in percentage points.'}>
      {diffs.map((v,i)=>{
        const h=46*Math.abs(v)/limit
        return <div key={i} title={'Seed '+d.pairs![i][0]+' · '+fmt(v)+' pp'}><i style={{
          height:Math.max(1,h)+'%',bottom:(v<0?50-h:50)+'%',background:v>0?'#d74b20':v<0?'#335472':'#777'}}/></div>
      })}
    </div>
  </div>
}

function Paper({a,b,fields,report,date}:{a:Asset,b:Asset,fields:Fields,report:Bundle,date:string}){
  const {decision:d,check,frames}=report
  const [low,high]=d.interval_pp
  const client=clean(fields.client)||'Marketing team',project=clean(fields.project)||'Creative comparison'
  const base=check.cases.find(c=>c.id==='baseline')!
  const opening=trim(a,b)
  const change=opening?('Cut B starts '+opening.toFixed(2)+' seconds into the original.'):
    ('Opening activity scored '+a.features.hook.toFixed(2)+' for A and '+b.features.hook.toFixed(2)+' for B on a 0–1 scale.')
  const prior=a.prior
  const used=new Set(prior?.reference_ids??[])
  const refs=a.evidence.records.filter(r=>used.has(r.id)).slice(0,3)
  const metric=a.context.objective
  const tall=a.features.height>a.features.width||b.features.height>b.features.width
  const wideText=fields.hypothesis.length>125||d.title.length>24||fields.client.length+fields.project.length>62
  const extraNotes=fields.comment.length>100||d.extraction_warning||refs.some(r=>r.creator.length>18)
  const consistency=base.wins===d.seeds?'B led in all '+d.seeds+' paired simulations.':
    base.losses===d.seeds?'A led in all '+d.seeds+' paired simulations.':
    base.ties===d.seeds?'Both cuts tied in all '+d.seeds+' paired simulations.':
    'B led in '+d.wins+' of '+d.seeds+' pairs. A led in '+base.losses+(base.ties?' and '+base.ties+' tied.':'.')
  const header=(page:string)=><div className="dm-head">
    <div><i/> Virality Labs</div><div>Decision memo &nbsp; / &nbsp; {page}</div></div>
  const footer=(page:string)=><div className="dm-foot"><span>{date} · {a.context.platform}</span>
    <span>Simulated outcomes &nbsp; / &nbsp; {page} of 2</span></div>
  return <>
    <article className={wideText?'dm-sheet dm-tight':'dm-sheet'}>
      {header('Recommendation')}
      <div className="dm-client">{client} &nbsp; / &nbsp; {project}</div>
      <h1>{d.title}</h1>
      <div className="dm-lede">{change} {check.guidance}</div>
      <div className="dm-hero">
        <div className={tall?'dm-stills':'dm-stills dm-wide'}>
          {[a,b].map((cut,i)=><div key={i}>
            <div className="dm-image">{frames[i]?<img src={frames[i]!.url} alt={'Cut '+(i?'B':'A')+' at '+frames[i]!.time+' seconds'}/>:<span>Still unavailable</span>}</div>
            <div className="dm-cap">{i?'B · Revised':'A · Original'}</div>
            <div className="dm-fine">{cut.features.duration.toFixed(2)} s</div>
          </div>)}
        </div>
        <div className="dm-outcome">
          <div className="dm-tag">Simulated {d.metric}</div>
          <div className="dm-num">{fmt(d.delta_pp)} <span>pp</span></div>
          <div className="dm-rate"><span>A &nbsp;{pct(d.original,2)}</span><span>B &nbsp;{pct(d.revised,2)}</span></div>
          <div className="dm-text">{consistency} Each pair has equal weight.</div>
        </div>
      </div>
      <section className="dm-block">
        <div className="dm-subhead"><h2>How much did the result vary?</h2><span className="dm-fine">B − A · {d.seeds} seeds</span></div>
        <SeedChart d={d}/>
        <p>The 5th to 95th percentile range was <b>{fmt(low)} to {fmt(high)} percentage points</b>. This spread reflects random seeds. It cannot establish a lift with real viewers.</p>
      </section>
      <section className="dm-ask"><div className="dm-tag">Hypothesis to test</div>
        <div>{clean(fields.hypothesis)||'Does cut B change how many viewers '+outcomes[metric]+'?'}</div>
      </section>
      {footer('01')}
    </article>
    <article className={extraNotes?'dm-sheet dm-tight':'dm-sheet'}>
      {header('Evidence & next steps')}
      <h2 className="dm-title">What could change the call?</h2>
      <p>Each row uses {n(d.population)} synthetic viewers per cut and the same {d.seeds} paired seeds. Differences show B minus A in percentage points (pp).</p>
      <table><thead><tr><th>Model assumption</th><th>Watch</th><th>Engage</th><th>Share</th><th>B wins</th></tr></thead>
        <tbody>{check.cases.map(row=><tr key={row.id}><td>{assumptions[row.id]}</td>
          <td>{fmt(row.watch_pp)}</td><td>{fmt(row.engagement_pp)}</td><td>{fmt(row.share_pp)}</td><td>{row.wins}/{d.seeds}</td></tr>)}</tbody>
      </table>
      <p className="dm-fine">B wins when its {d.metric} is higher. The reverse case favors quieter openings. Peer delivery can stop while sharing continues. The primary rate divides {measured[metric].toLowerCase()} by all exposures, including repeats.</p>
      {d.extraction_warning&&<p className="dm-alert">Speech or text extraction differed or failed. Verify the source material before acting.</p>}
      <section className="dm-block">
        <h2>Where the baseline came from</h2>
        {prior?<p>{prior.basis}. {prior.reference_count>0?n(prior.reference_count)+' eligible posts across '+n(prior.creator_count)+' creators informed the model. ':'No individual post rates entered the model. '}
          The starting response rate was {pct(prior.prior_rate,2)} before viewer and exposure adjustments. Public counts cannot establish how these cuts will perform.</p>:
          <p>No reference breakdown was available. The model assumes how viewers respond to creative changes.</p>}
        {!!refs.length&&<div className="dm-refs">{refs.map(r=><div key={r.id}><b>@{r.creator.replace(/^@/,'')}</b>
          <div>{r.rounded_counts?'≈':''}{n(r.views)} views</div><div>{r.published_at?.slice(0,10)||'Date unavailable'}</div></div>)}</div>}
      </section>
      <section className="dm-block">
        <h2>Approve a controlled test</h2>
        <div className="dm-step"><b>01</b><span>Set the minimum worthwhile change, sample size and stop date before launch. Randomly split eligible viewers equally between A and B.</span></div>
        <div className="dm-step"><b>02</b><span>Keep timing, placement and targeting constant. Count the fraction of assigned viewers who {outcomes[metric]}. Include skips and count each person once.</span></div>
        <div className="dm-step"><b>03</b><span>At the planned finish, check tracking and compare rates with an uncertainty interval. Expand B only if its lower bound for the gain clears the minimum.</span></div>
      </section>
      <section className="dm-notes"><div className="dm-tag">{clean(fields.owner)?'Owner · '+clean(fields.owner):'Team notes'}</div>
        <p>{clean(fields.comment)||'Keep A as the control until a viewer test supports a change.'}</p></section>
      <div className="dm-id">Video SHA-256 prefixes &nbsp; A {a.sha256.slice(0,12)} &nbsp; B {b.sha256.slice(0,12)}</div>
      {footer('02')}
    </article>
  </>
}

export function DecisionMemo({original,job,result,revised,close}:Props){
  const dialog=useRef<HTMLDialogElement>(null),paper=useRef<HTMLDivElement>(null)
  const [bundle,ready]=useState<Bundle>(),[error,fail]=useState(''),[attempt,retry]=useState(0)
  const [preview,show]=useState(false)
  const [date]=useState(()=>new Date().toLocaleDateString('en-GB',{day:'numeric',month:'short',year:'numeric'}))
  const after=job.asset
  const [fields,edit]=useState<Fields>(()=>({
    client:'',project:clean(original.name.replace(/\.[^.]+$/,'')).slice(0,42),owner:'',comment:'',
    hypothesis:'Will viewers assigned to B be more likely to '+outcomes[original.context.objective]+' than viewers assigned to A?'
  }))
  useEffect(()=>{const d=dialog.current!;d.showModal();return()=>d.close()},[])
  useEffect(()=>{
    if(!after||!revised?.result){fail('Complete the revised comparison first.');return}
    let active=true
    fail('');ready(undefined)
    load(original,after,result,revised).then(data=>{if(active)ready(data)}).catch(e=>{if(active)fail(e.message)})
    return ()=>{active=false}
  },[original,after,result,revised,attempt])
  function input(key:keyof Fields,label:string,limit:number,placeholder:string,long=false){
    const attrs={value:fields[key],maxLength:limit,placeholder,
      onChange:(e:React.ChangeEvent<HTMLInputElement|HTMLTextAreaElement>)=>edit({...fields,[key]:e.target.value})}
    return <label>{label}{long?<textarea {...attrs} rows={3}/>:<input {...attrs}/>}</label>
  }
  function save(print=false){
    if(!paper.current||!bundle)return
    const html=documentFor(paper.current)
    if(print)printCopy(html)
    else download(html,fields.project)
  }
  return createPortal(<dialog className="dm-editor" data-testid="decision-memo" ref={dialog} aria-label="Decision memo" onCancel={close}
    onClick={e=>{if(e.target===dialog.current)close()}}>
    <div className="dm-layout">
      <div className="dm-toolbar"><div className="eyebrow"><span className="spark"/>Decision memo</div>
        <button className="dm-switch secondary" onClick={()=>show(!preview)}>{preview?'Edit':'Preview'}</button>
        <button className="icon" aria-label="Close memo" onClick={close}><X/></button></div>
      <div className="dm-work" data-preview={preview}>
        <div className="dm-fields">
          <h2>Brief the team.</h2>
          <p>Set the hypothesis, name the test owner and review the evidence.</p>
          {input('client','Client',42,'Marketing team')}
          {input('project','Project',42,'Creative comparison')}
          {input('owner','Test owner',38,'Optional')}
          {input('hypothesis','Hypothesis to test',170,'What should change for the viewer?',true)}
          {input('comment','Team comments',180,'Add constraints or a decision deadline',true)}
          <p>Download before closing to keep your draft. The memo includes stills and model results. Videos and private feedback stay out.</p>
        </div>
        <div className="dm-preview">
          {bundle&&after?<div className="dm-copy" ref={paper}><Paper a={original} b={after} fields={fields} report={bundle} date={date}/></div>:
            !error&&<div className="dm-loading"><LoaderCircle className="spin" size={16}/> Checking paired trials…</div>}
        </div>
      </div>
      {error&&<div className="dm-failure" role="alert">{error} <button className="link" onClick={()=>retry(i=>i+1)}>Retry</button></div>}
      <div className="dm-actions">
        <small>{bundle&&bundle.frames.includes(null)?'One or more stills unavailable':'Offline HTML · Print ready'}</small>
        <button className="secondary" disabled={!bundle} onClick={()=>save(true)}><Printer size={16}/> Print / PDF</button>
        <button className="primary" data-testid="memo-download" disabled={!bundle} onClick={()=>save()}><Download size={16}/> Download memo</button>
      </div>
    </div>
  </dialog>,document.body)
}
