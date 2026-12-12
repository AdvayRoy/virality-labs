import {Atlas} from './Atlas'
import {ArrowUpRight, ChevronDown, Download, LoaderCircle, X} from 'lucide-react'
import {useEffect,useRef,useState,type ReactNode} from 'react'
import {errorText,request,type Reference} from './api'
import {ReferenceRow} from './Analysis'

type Paper={summary:string,experiments:{id:string,title:string,status:string,detail:string}[]}

export function Dialog({title,close,children,wide=false}:{title:string,close:()=>void,children:ReactNode,wide?:boolean}){
  const el=useRef<HTMLDialogElement>(null)
  useEffect(()=>{const d=el.current!;d.showModal();return ()=>d.close()},[])
  return <dialog ref={el} aria-labelledby="modal-title" className={wide?'wide':''} onCancel={close}
    onClick={e=>{if(e.target===e.currentTarget)close()}}>
    <div className="dialog-inner">
      <div className="line space"><h2 id="modal-title">{title}</h2><button className="icon" aria-label="Close dialog" onClick={close}><X/></button></div>
      {children}
    </div>
  </dialog>
}

function Explorer(){
  const [rows,setRows]=useState<Reference[]>(),[topic,setTopic]=useState('Beauty'),[error,fail]=useState('')
  const [limit,setLimit]=useState(6)
  useEffect(()=>{request<Reference[]>('/api/references').then(setRows).catch(e=>fail(errorText(e)))},[])
  if(error)return <p>{error}</p>
  if(!rows)return <LoaderCircle className="spin"/>
  const filtered=rows.filter(r=>!topic||r.topic===topic)
  return <div>
    <div className="line space">
      <h3>{filtered.length} of {rows.length} posts</h3>
      <label className="select"><select aria-label="Reference topic" value={topic} onChange={e=>{setTopic(e.target.value);setLimit(6)}}>
        <option value="">All topics</option>
        {[...new Set(rows.map(r=>r.topic))].filter(Boolean).sort().map(t=><option key={t}>{t}</option>)}
      </select><ChevronDown size={14}/></label>
    </div>
    <p>Curated Oriane reports. Some counts are rounded and engagement definitions vary. Publication dates appear where available.</p>
    {filtered.slice(0,limit).map(r=><ReferenceRow key={r.id} r={r}/>)}
    {limit<filtered.length&&<button className="secondary" onClick={()=>setLimit(limit+6)}>Show more</button>}
  </div>
}

export function Research({close}:{close:()=>void}){
  const [atlas,openAtlas]=useState(false)
  const [tab,setTab]=useState(0),[paper,setPaper]=useState<Paper>(),[error,fail]=useState('')
  useEffect(()=>{request<Paper>('/research/results.json').then(setPaper).catch(e=>fail(errorText(e)))},[])
  return <Dialog title="Research Lab" close={close} wide>
    <div className="tabs">{['Experiments','Oriane library','Files'].map((name,i)=>
      <button key={i} className={tab===i?'active':''} onClick={()=>setTab(i)}>{name}</button>)}</div>
    <div className="scroll" key={tab}>
      {tab===0&&(paper?<div className="paper">
        <div className="line space"><div className="eyebrow"><span className="spark"/>Neurascope</div>
          <a className="secondary" href="/research/report.pdf" target="_blank" rel="noreferrer">Full paper <ArrowUpRight size={14}/></a>
        </div>
        <a className="science-entry" href="/science" target="_blank" rel="noopener"><span><small>BEHAVIORAL SCIENCE</small>How well do people predict attention?</span><ArrowUpRight size={19}/></a>
        <button className="secondary stretch" onClick={()=>openAtlas(true)}>Explore 5,362 Oriane data points <ArrowUpRight size={14}/></button>
        {atlas&&<Atlas close={()=>openAtlas(false)}/>}
        <p>{paper.summary}</p>
        {paper.experiments.map(e=><details key={e.id}><summary><small>{e.id}</small>{e.title}<span className="spacer"/><small>{e.status}</small><ChevronDown size={15}/></summary><p>{e.detail}</p></details>)}
      </div>:error?<p>{error}</p>:<LoaderCircle className="spin"/>)}
      {tab===1&&<Explorer/>}
      {tab===2&&[['Behavioral evidence','behavior.pdf'],['Analysis data','behavior.json'],['Research paper','report.pdf'],['Experiment results','results.json'],['Public report manifest','manifest.json'],['Search manifest','study-manifest.json'],['Later posts','live-study.md'],['All 394 predictions','live-study.json'],['Cloud comparison','cloud-comparison.json'],['CLI trials','paired.csv'],['Model card','model-card.md'],['Oriane capabilities','capabilities.json']].map(([title,path])=>
        <a key={path} className="resource" href={'/research/'+path} download>{title}<span className="spacer"/><small>{path}</small><Download size={15}/></a>)}
    </div>
  </Dialog>
}
