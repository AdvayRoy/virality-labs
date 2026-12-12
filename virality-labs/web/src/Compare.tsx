import {AudienceReport} from './AudienceEdit'
import {DecisionMemo} from './DecisionMemo'
import {Paths} from './Paths'
import {ArrowUpRight, Download, FileDown, LoaderCircle, Orbit} from 'lucide-react'
import {useEffect, useState} from 'react'
import {JobProgress} from './Simulation'
import {Notes,Outcomes,type Feedback,type Note} from './Review'
import {PairPlayer} from './PairPlayer'
import {n,ratio,request,safeUrl,type Asset,type Counts,type Job,type Result,type Run} from './api'

import {Challenge,type Decision} from './Challenge'
import {AddCut} from './AddCut'

function Deltas({before,after}:{before:Result,after:Result}){
  const items:[string,keyof Counts][]=[['Reach','reached'],['Exposures','exposures'],['Watches','watches'],['Skips','skips'],['Likes','likes'],['Comments','comments'],['Saves','saves'],['Shares','shares'],['Via shares','social']]
  return <div data-testid="compare-table">
    <table>
      <thead><tr><th>Simulated</th><th>Original</th><th>Revised</th><th>Change</th></tr></thead>
      <tbody>{items.map(([label,key])=>{
        const d=after[key]-before[key]
        return <tr key={key}><th>{label}</th><td>{n(before[key])}</td><td>{n(after[key])}</td><td className={d?'changed':''}>{d>0?'+':''}{n(d)}</td></tr>
      })}
      {(['watches','shares','engagement'] as const).map(key=>{
        const count=(r:Result)=>key==='engagement'?r.likes+r.comments+r.shares+r.saves:r[key]
        const diff=count(after)/after.exposures-count(before)/before.exposures
        return <tr key={key+'-rate'}><th>{key==='watches'?'Watch':key==='shares'?'Share':'Engagement'} rate</th><td>{ratio(count(before),before.exposures)}</td>
          <td>{ratio(count(after),after.exposures)}</td><td className="changed">{Number.isFinite(diff)?(diff>0?'+':'')+(100*diff).toFixed(2)+' pp':'—'}</td></tr>
      })}</tbody>
    </table>
    <div className="note">Rates use all exposures. Changes in rates are percentage points. Real-world lift remains untested.</div>
  </div>
}

export function Compare({original,job,result,revised,start,pending,inspect,fail,feedback,hasOriane,attach}:{
  attach:(f:File)=>void,feedback?:Feedback,hasOriane:boolean,original:Asset,job:Job,result:Result,revised?:Run,start:()=>void,pending:boolean,inspect:()=>void,fail:(s:string)=>void
}){
  const [memo,setMemo]=useState(false)
  const [jump,setJump]=useState<Note>()
  const after=job.asset!
  const beforeText=original.features.extractors,afterText=after.features.extractors
  const textWarning=(['ocr','speech'] as const).some(key=>beforeText?.[key]==='failed'||afterText?.[key]==='failed'||beforeText?.[key]!==afterText?.[key])
  const [decision,setDecision]=useState<Decision>(),[error,setError]=useState(false),[retry,again]=useState(0)
  const ready=Boolean(revised?.result)
  useEffect(()=>{
    if(!ready)return
    let current=true
    setError(false)
    request<Decision>('/api/assets/'+after.id+'/decision')
      .then(d=>{if(current)setDecision(d)})
      .catch(()=>{if(current)setError(true)})
    return ()=>{current=false}
  },[ready,after.id,retry])
  return <main className="workspace compare">
    <PairPlayer jump={jump} original={original} after={after} fail={fail}/>
    <aside className="panel">
      <div className="scroll">
        <AudienceReport job={job} base={result} after={revised?.result}/>
        {feedback&&<Notes feedback={feedback} jump={setJump}/>}
        {decision?<Challenge key={after.id} data={decision} original={original} after={after}/>:<>
          <div className="eyebrow"><span className="spark"/>Matched comparison</div>
          <h2>Compare cuts.</h2>
          {ready&&(error?<p role="status">Decision unavailable. <button className="link" onClick={()=>again(n=>n+1)}>Retry</button></p>:
            <p className="line" role="status"><LoaderCircle className="spin" size={14}/>Checking paired trials…</p>)}
        </>}
        {decision&&revised?.result&&<button className="secondary stretch" style={{margin:'12px 0 0'}} data-testid="make-memo" onClick={()=>setMemo(true)}><FileDown size={15}/>Create client memo</button>}
        {memo&&<DecisionMemo original={original} job={job} result={result} revised={revised} close={()=>setMemo(false)}/>}
        {decision&&revised?.result&&<Paths trial={revised.id} seed={result.seed} population={result.population}/>}
        {decision&&hasOriane&&original.context.platform==='tiktok'&&<Outcomes asset={original}/>}
        <div className="note">{ready?'Single trial · ':''}Seed {result.seed} · {n(result.population)} viewers · {result.ticks} ticks</div>
        {textWarning&&<div role="status" className="note basis">Speech or text extraction failed or differed between cuts. Interpret the comparison with caution.</div>}
        {revised?.result&&<Deltas before={result} after={revised.result}/>}
        {!revised&&<div className="note basis">Re-run the revised video against the same initial viewers, network and distribution rules.</div>}
        <div className="swap-cut"><AddCut attach={attach} busy={pending}/><small>{pending?'Analyzing…':'New project · Same control'}</small></div>
        <div className="edit-notes">
          <div className="line space"><h3>{job.provider==='manual'?'Your revision':job.provider==='local'?'Local edit · FFmpeg':job.provider==='replay'?'Devin Cloud replay':'Devin edit'}</h3>
            <div className="line">{safeUrl(job.session_url)&&<a className="link" target="_blank" rel="noopener noreferrer" href={safeUrl(job.session_url)}>Session <ArrowUpRight size={14}/></a>}
            <a className="link" aria-label="Download edit manifest" data-testid="manifest" href={'/api/assets/'+after.id+'/manifest.json'} download="edit-manifest.json">Manifest <Download size={14}/></a></div></div>
          {after.edit?.summary?<p>{after.edit.summary}</p>:<JobProgress job={job}/>}
          {!!after.edit?.changes?.length&&<ul>{after.edit.changes.map((change,i)=><li key={i}>{change}</li>)}</ul>}
          {job.session_id&&<div className="fine">{job.session_id}</div>}
          <details><summary>Measured features</summary>
            <table>
              <thead><tr><th>Feature</th><th>Original</th><th>Revised</th></tr></thead>
              <tbody>{(['hook','motion','brightness','audio_energy','cut_rate'] as const).map(k=><tr key={k}><th>{k.replace('_',' ')}</th><td>{original.features[k].toFixed(3)}</td><td>{after.features[k].toFixed(3)}</td></tr>)}</tbody>
            </table>
          </details>
        </div>
      </div>
      <div className={decision?"actions decided":"actions"}>
        {revised?.error&&<p>{revised.error}</p>}
        {revised&&!revised.error?<button className="secondary stretch" onClick={inspect}>
          {revised.result?<Orbit size={16}/>:<LoaderCircle className="spin" size={15}/>}
          {revised.result?'Inspect revised audience':'Simulating · '+revised.ticks.length+' / '+result.ticks}
        </button>:<button className="primary stretch big" data-testid="resimulate" onClick={start} disabled={pending}><Orbit size={18}/>Re-simulate edit</button>}
        {decision?<div className="deliver">
          <a className="secondary" data-testid="brief" href={'/api/assets/'+after.id+'/brief?trial='+revised?.id} download="Creative-review.html">
            <FileDown size={17}/><span>Client review<small>Both cuts + feedback</small></span>
          </a>
          <a className="primary" data-testid="export" href={'/api/assets/'+after.id+'/download'} download><Download size={16}/>Export MP4</a>
        </div>:<a data-testid="export" className={'stretch '+(ready?'primary big':'secondary')} href={'/api/assets/'+after.id+'/download'} download><Download size={17}/>Export MP4</a>}
      </div>
    </aside>
  </main>
}
