import {useEffect,useRef,useState} from 'react'
import {ArrowUpRight,Bookmark,Check,ChevronRight,Clapperboard,Download,FolderOpen,LoaderCircle,Plus,Search,SlidersHorizontal,Star,X} from 'lucide-react'
import {type Asset,request,type Job} from './api'
import './projects.css'

export type View='editor'|'analysis'|'simulation'|'compare'|'revision'
export type Session={asset:string,original?:string,job?:string,revised?:string,view:View,project?:string}
const stages=['Draft','In review','Changes requested','Ready to test','Published'] as const
type Stage=typeof stages[number]
type Project={id:string,session:Session,name:string,client:string,stage:Stage,note:string,pinned:boolean,updated:number,thumb?:string,platform:string,goal:string,seconds:number,posts:number}
const storageKey='virality.projects.v1'
const idPattern=/^[a-f0-9]{32}$/
function all():Project[]{
  const data=JSON.parse(localStorage.getItem(storageKey)||'[]')
  if(!Array.isArray(data))throw Error('Invalid workspace')
  return data.filter(p=>p?.id && idPattern.test(p.session?.asset)&&[p.session.job,p.session.original,p.session.revised].every(i=>!i||idPattern.test(i)))
}
function write(project:Project){
  localStorage.setItem(storageKey,JSON.stringify([project,...all().filter(p=>p.id!==project.id)]))
}
function id(s:Session){return s.project||s.asset}
export function openSession(a:Asset):Session{return {asset:a.id,view:'analysis',project:crypto.randomUUID()}}
export function reviewSession(r:Session):Session{
  try{
    const p=all().find(p=>p.session.revised===r.revised)
    return {...r,project:p?.id||r.revised}
  }catch{return r}
}
export function remember(s:Session,a:Asset){
  const prev=all().find(p=>p.id===id(s))
  if(prev&&JSON.stringify(s)===JSON.stringify(prev.session))return
  const frames=a.features.keyframes
  const p:Project={id:id(s),session:s,name:prev?.name||a.name,client:prev?.client||'',stage:prev?.stage||'Draft',
    note:prev?.note||'',pinned:!!prev?.pinned,updated:Date.now(),thumb:a.source_post?.record.thumbnail??frames[Math.floor(frames.length/2)]?.url,
    platform:a.context.platform,goal:a.context.objective,seconds:a.features.duration,posts:a.prior?.reference_count??0}
  write(p)
}

// Reopen the original local case when present. A fresh installation can rebuild
// the pair from the same cached provider files without calling either paid API.
export async function sampleCase(progress:(s:string)=>void):Promise<Session>{
  progress('Opening the SOL comparison…')
  const url='/api/showcase'
  const {trial}=await request<{trial?:string}>(url)
  if(trial){
    const {asset,original,job,revised}=await request<Required<Session>>('/api/reviews/'+trial)
    return reviewSession({asset,original,job,revised,view:'compare'})
  }
  const a=await request<Asset>('/api/demo',{})
  async function poll<T extends {status:string}>(path:string){
    for(let i=0;i<180;i++){
      const j=await request<T>(path)
      if(j.status==='complete')return j
      if(j.status==='failed')break
      await new Promise(r=>setTimeout(r,500))
    }
    throw Error('Could not finish the sample. Open the draft and run it again.')
  }
  const run=async(asset_id:string)=>{
    const {id}=await request<{id:string}>('/api/simulations',{asset_id,seed:42,population:10000})
    await poll('/api/simulations/'+id)
    return id
  }
  progress('Running cut A with 10,000 simulated viewers…')
  const original=await run(a.id)
  progress('Loading the saved Devin edit…')
  const job=await request<Job>('/api/edits',{simulation_id:original,provider:'replay'})
  const b=await poll<Job>('/api/edits/'+job.id)
  progress('Running cut B with the same viewers…')
  const revised=await run(b.asset!.id)
  return {asset:a.id,original,job:job.id,revised,view:'compare',project:revised}
}

function exportProjects(rows:Project[]){
  const quote=(value:unknown)=>{
    const v=String(value)
    return '"'+(/^\s*[=+@-]/.test(v)?"'":'')+v.replaceAll('"','""')+'"'
  }
  const content=[['Project','Client','Stage','Channel','Goal','Duration (s)','Baseline posts','Hypothesis','Updated (UTC)','Original ID','Revised run'],
    ...rows.map(p=>[p.name,p.client,p.stage,p.platform,p.goal,p.seconds,p.posts,p.note,new Date(p.updated).toISOString(),p.session.asset,p.session.revised||''])]
  const file=new Blob([content.map(line=>line.map(quote).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'})
  const a=document.createElement('a')
  a.href=URL.createObjectURL(file);a.download='Virality-projects.csv';a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}

export function Projects({close,resume,current,create,boards,showcase,progress}:{
  close:()=>void,resume:(s:Session)=>void,current?:Session,create:()=>void,boards:()=>void,showcase:()=>void,progress:string
}){
  const ref=useRef<HTMLDialogElement>(null)
  const [rows,set]=useState<Project[]>(()=>{try{return all()}catch{return []}}),[error,fail]=useState(''),[draft,change]=useState<Project>()
  const [term,search]=useState(''),[stage,filter]=useState(''),[client,choose]=useState('')
  function refresh(){
    try{set(all().sort((a,b)=>Number(b.pinned)-Number(a.pinned)||b.updated-a.updated))}
    catch{fail('Allow local storage to view projects in this browser.')}
  }
  useEffect(()=>{
    const d=ref.current!
    d.showModal();refresh()
    window.addEventListener('storage',refresh)
    return ()=>{d.close();window.removeEventListener('storage',refresh)}
  },[])
  function update(p:Project){
    try{
      const source=all().find(x=>x.id===p.id)
      if(!source)throw Error()
      write({...source,name:p.name.trim(),stage:p.stage,client:p.client.trim(),pinned:p.pinned,note:p.note.trim(),updated:Date.now()})
      change(undefined);fail('');refresh()
    }catch{fail('Could not save. Check available browser storage.')}
  }
  const clients=Array.from(new Set(rows.map(p=>p.client).filter(Boolean))).sort()
  const visible=rows.filter(p=>(!stage||stage===p.stage)&&(!client||client===p.client)&&
    [p.name,p.client,p.note,p.platform,p.goal].join(' ').toLowerCase().includes(term.trim().toLowerCase()))
  return <dialog ref={ref} className="projects" aria-label="Workspace" onCancel={close} onClick={e=>{if(e.target===e.currentTarget)close()}}>
    <div className="project-page">
      <div className="line space"><div className="eyebrow"><FolderOpen size={16}/>Workspace</div>
        <button className="icon" aria-label="Close workspace" onClick={close}><X/></button></div>
      {draft?<form onSubmit={e=>{e.preventDefault();update(draft)}}>
        <h2>Project details</h2>
        <label>Project name<input required maxLength={180} value={draft.name} onChange={e=>change({...draft,name:e.target.value})}/></label>
        <label>Client<input list="clients" maxLength={100} value={draft.client} onChange={e=>change({...draft,client:e.target.value})}/></label>
        <datalist id="clients">{clients.map(c=><option value={c} key={c}/>)}</datalist>
        <label>Stage<select aria-label="Stage" value={draft.stage} onChange={e=>change({...draft,stage:e.target.value as Stage})}>{stages.map(s=><option key={s}>{s}</option>)}</select></label>
        <label>What are you testing?<textarea maxLength={1200} value={draft.note} placeholder="Describe the edit, target audience and what would change your decision." onChange={e=>change({...draft,note:e.target.value})}/></label>
        <div className="buttons"><button type="button" className="secondary" onClick={()=>change(undefined)}>Cancel</button>
        <button className="primary" disabled={!draft.name.trim()}><Check size={16}/>Save project</button></div>
      </form>:<>
        <div className="project-title">
          <h2>Projects <span>{rows.length}</span></h2>
          <div className="buttons">
            <button className="secondary" onClick={boards} disabled={!!progress}><Bookmark size={15}/>Boards</button>
            <button className="primary" onClick={create} disabled={!!progress}><Plus size={16}/>New video</button>
          </div>
        </div>
        <div className="project-tools">
          <label><Search size={16}/><input placeholder="Search projects" aria-label="Search projects" value={term} onChange={e=>search(e.target.value)}/></label>
          <select aria-label="Filter by client" value={client} onChange={e=>choose(e.target.value)}><option value="">All clients</option>{clients.map(c=><option key={c}>{c}</option>)}</select>
          <select aria-label="Filter by stage" value={stage} onChange={e=>filter(e.target.value)}><option value="">All stages</option>{stages.map(s=><option key={s}>{s}</option>)}</select>
          <button className="icon" aria-label="Export filtered projects" title="Export filtered projects as CSV" disabled={!visible.length} onClick={()=>exportProjects(visible)}><Download/></button>
        </div>
        <div className="project-rows">
          {visible.map(p=><div className="project-row" key={p.id}>
            <button className="icon" aria-label={'Pin '+p.name} aria-pressed={p.pinned} onClick={()=>update({...p,pinned:!p.pinned})}><Star fill={p.pinned?'currentColor':'none'}/></button>
            <button className="project-open" title={p.note||p.name} disabled={!!progress} onClick={()=>resume(p.session)}>
              {p.thumb&&p.thumb.startsWith('/api/assets/'+p.session.asset+'/frame-')?<img src={p.thumb} alt=""/>:<Clapperboard/>}
              <span><strong>{p.name}</strong><small>{[p.client||p.platform,p.seconds.toFixed(1)+'s',p.goal].join(' · ')}</small></span>
              <span className="project-stage">{p.stage}<small>{current&&id(current)===p.id?'Current':p.session.revised?'A/B comparison':p.session.original?'Simulation':'Analysis'}</small></span>
              <ChevronRight size={16}/>
            </button>
            <button className="icon" aria-label={'Edit '+p.name} title="Project details" onClick={()=>change(p)}><SlidersHorizontal/></button>
          </div>)}
          {!visible.length&&<div className="pj-empty">{rows.length?'No projects match these filters.':'Upload your first video or explore a completed project.'}</div>}
        </div>
        <div className="project-resources"><button className="pj-show" disabled={!!progress} onClick={showcase}>
          {progress?<><LoaderCircle size={16} className="spin"/>{progress}</>:<><Clapperboard size={16}/>Explore an Oriane video <ArrowUpRight size={15}/></>}
        </button>
        <a className="pj-show" href="/agency" target="_blank" rel="noopener">Pricing · Free <ArrowUpRight size={14}/></a></div>
        <p className="note">Project details are saved in this browser. Videos and runs stay on this computer. Imported feedback stays in the open view.</p>
      </>}
      {error&&<p role="alert">{error}</p>}
    </div>
  </dialog>
}
