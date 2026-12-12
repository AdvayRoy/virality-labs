import {useEffect, useRef, useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowUpRight, ArrowLeft, ArrowRight, Download, LockKeyhole, Trash2, Upload, X} from 'lucide-react'
import type {Asset} from './api'
import './plantest.css'

type Props = {original:Asset,revised:Asset,close:()=>void}
type Pair = {originalSHA256:string,revisedSHA256:string}
const settings = ['Owned site or app','Controlled viewer panel','Randomized ad experiment']
const events = ['Click during first exposure','Complete first playback','Share within 24 hours','Purchase within 7 days']
const procedure = 'Define one eligible audience before launch. Shuffle equal numbers of A and B assignments and give each unique viewer the next assignment before exposure. Run both cuts at the same time with identical placements, targeting and tracking. Turn off adaptive delivery.'
const stopping = 'Stop at the planned number per cut. Wait for all follow-up windows to close. Include everyone assigned, even if they skip. Count at most one event per person. Treat missing tracking as unknown. Analyze once, without interim checks.'
const power = 'Two independent proportions, equal allocation, two-sided 5% level and 80% target power against zero change. Normal approximation with pooled null and unpooled alternative variances. Round up, requiring at least ten expected events and ten expected non-events per arm under the planning rates.'
const method = 'We subtract the original rate from the revised rate. The approximate 95% Newcombe interval combines two Wilson score intervals without continuity correction. Its lower bound must exceed your minimum to support that gain. The power calculation tests for a difference from zero.'
const limits = 'User-entered aggregate counts. Independence, randomization, complete tracking and a single planned analysis are assumed. Repeated testing, spillovers or adaptive delivery can invalidate this interval. This test does not establish performance in another audience.'
const references=['R. G. Newcombe, Statistics in Medicine 17 (1998), 873–890. PMID 9595617.','statsmodels.stats.proportion.samplesize_proportions_2indep_onetail, two-sided option.']
const Z95=1.959963984540054, Z80=0.8416212335729143
const pretty=(n:number)=>n.toLocaleString('en-US',{maximumFractionDigits:3})
const signed=(n:number)=>Math.abs(n)>0 && Math.abs(n)<0.0005 ? (n>0?'<+0.001':'>−0.001') : (n>0?'+':'')+pretty(n)
const percentInput=(value:string)=>/^(?:[0-9]+(?:\.[0-9]{0,3})?|\.[0-9]{1,3})$/.test(value) ? Number(value) : NaN
const stable=(n:number)=>Number(n.toFixed(10))
const sha=(a:Asset)=>(a as Asset & {sha256?:string}).sha256 || ''
const validDate=(s:string)=>typeof s==='string' && Number.isFinite(Date.parse(s)) && new Date(s).toISOString()===s

// Inputs are in percent and percentage points. Retain thousandths as integers at the boundaries.
function estimate(base:number,delta:number) {
  const a=Math.round(base*1000), shift=Math.round(delta*1000), b=a+shift
  if (base!==a/1000 || delta!==shift/1000 || a<=0 || shift<=0 || b>=100000) return
  const p=a/100000,q=b/100000,m=(p+q)/2
  const size=Math.ceil(((Z95*Math.sqrt(2*m*(1-m))+Z80*Math.sqrt(p*(1-p)+q*(1-q)))/(shift/100000))**2)
  const floor=Math.ceil(1000000/Math.min(a,100000-b))
  return {perArm:Math.max(size,floor),raised:floor>size,target:b/1000}
}

function wilson(count:number,n:number) {
  const p=count/n, z2=Z95**2
  const center=(p+z2/(2*n))/(1+z2/n)
  const margin=Z95*Math.sqrt(p*(1-p)/n+z2/(4*n*n))/(1+z2/n)
  return [Math.max(0,center-margin),Math.min(1,center+margin)]
}

function planFor(pair:Pair,setting:string,event:string,baselinePercent:number,minimumPoints:number,lockedAt:string) {
  const size=estimate(baselinePercent,minimumPoints)
  if (!size || !settings.includes(setting) || !events.includes(event) || !validDate(lockedAt)) throw Error()
  return {version:1,lockedAt,...pair,setting,event,baselinePercent,minimumPoints,viewersPerCut:size.perArm,
    procedure,stopping,power,method,limits,references}
}
type Plan=ReturnType<typeof planFor>

function analyze(plan:Plan,a:number,b:number,recordedAt:string) {
  const n=plan.viewersPerCut
  if (![a,b].every(x=>Number.isSafeInteger(x)&&x>=0&&x<=n) || !validDate(recordedAt)) throw Error()
  const [al,ah]=wilson(a,n), [bl,bh]=wilson(b,n)
  const original=a/n,revised=b/n,differencePoints=(b-a)*100/n
  const lower=stable(differencePoints-100*Math.hypot(revised-bl,ah-original))
  const upper=stable(differencePoints+100*Math.hypot(bh-revised,original-al))
  const interpretation=lower>plan.minimumPoints?'The interval clears the planned minimum in this test.'
    :upper<0?'The interval suggests a lower event rate for the revised cut.'
    :lower>0?'The interval suggests an increase, but does not establish the planned minimum.'
    :upper<plan.minimumPoints?'The interval falls below the planned minimum and includes no change.'
    :'The interval includes both no change and the planned minimum.'
  return {recordedAt,viewersPerCut:n,originalEvents:a,revisedEvents:b,originalPercent:100*original,
    revisedPercent:100*revised,differencePoints,interval95Points:[lower,upper],interpretation}
}
type Reading=ReturnType<typeof analyze>
type Entry={plan:Plan,planSHA256:string,reading?:Reading,readingSHA256?:string}

async function digest(value:unknown) {
  const buf=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(value)))
  return Array.from(new Uint8Array(buf),v=>v.toString(16).padStart(2,'0')).join('')
}
async function seal(plan:Plan,reading?:Reading):Promise<Entry> {
  const planSHA256=await digest(plan)
  return reading ? {plan,planSHA256,reading,readingSHA256:await digest({planSHA256,reading})} : {plan,planSHA256}
}
// Rebuild from allowed inputs. Refuse unknown fields, other pairs and changed analysis or settings.
async function verify(data:Entry,pair:Pair) {
  const p=data.plan,r=data.reading
  const plan=planFor(pair,p.setting,p.event,p.baselinePercent,p.minimumPoints,p.lockedAt)
  const entry=await seal(plan,r && analyze(plan,r.originalEvents,r.revisedEvents,r.recordedAt))
  if (JSON.stringify(entry)!==JSON.stringify(data)) throw Error()
  return entry
}

function Effect({result,minimum}:{result:Reading,minimum:number}) {
  const [left,right]=result.interval95Points
  const lo=Math.min(0,left),span=Math.max(minimum,right)-lo
  const position=(n:number)=>4+92*(n-lo)/span
  return <div aria-hidden="true" className="pt-effect">
    <div className="pt-rail">
      <i style={{left:position(0)+'%'}}/>
      <i style={{left:position(minimum)+'%'}}/>
      <span style={{left:position(left)+'%',width:(position(right)-position(left))+'%'}}/>
      <b style={{left:position(result.differencePoints)+'%'}}/>
    </div>
    <small>Solid line · No change</small><small>Dashed line · {pretty(minimum)} pp minimum</small>
  </div>
}

function download(entry:Entry) {
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([JSON.stringify(entry,null,2)],{type:'application/json'}))
  a.download='field-'+(entry.reading?'result-':'plan-')+entry.planSHA256.slice(0,12)+'.json'
  a.click()
  window.setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}

type Screen='draft'|'locked'|'counts'|'delete'
export function PlanTest({original,revised,close}:Props) {
  const pair={originalSHA256:sha(original),revisedSHA256:sha(revised)}
  const storageKey=['virality.field.v1',pair.originalSHA256,pair.revisedSHA256].join('.')
  return createPortal(<Planner key={storageKey} pair={pair} storageKey={storageKey} close={close}/>,document.body)
}
function Planner({pair,storageKey,close}:{pair:Pair,storageKey:string,close:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null)
  const input=useRef<HTMLInputElement>(null)
  const [screen,setScreen]=useState<Screen>('draft')
  const [history,setHistory]=useState<Entry[]>([])
  const [selected,select]=useState<Entry>()
  const [busy,setBusy]=useState(true)
  const [blocked,block]=useState('')
  const [error,warn]=useState('')
  const [setting,place]=useState('')
  const [event,metric]=useState('')
  const [base,baseline]=useState('')
  const [delta,minimum]=useState('')
  const [values,setValues]=useState(['','','',''])
  const [confirmed,confirm]=useState(false)
  const size=estimate(percentInput(base),percentInput(delta))
  const plan=selected?.plan,reading=selected?.reading
  const validCounts=!!plan && values.every((s,i)=>/^\d+$/.test(s) && (i%2===0?Number(s)===plan.viewersPerCut:Number(s)<=plan.viewersPerCut))

  useEffect(()=>{
    const d=dialog.current!
    let cancelled=false
    d.showModal()
    async function load() {
      if (!Object.values(pair).every(h=>/^[0-9a-f]{64}$/.test(h)) || pair.originalSHA256===pair.revisedSHA256) {
        block('Select two different files with SHA-256 hashes to plan a field test.')
        return
      }
      if (!crypto.subtle) {block('Open the app on localhost or HTTPS to verify file checksums.');return}
      try {
        const data:Entry[]=JSON.parse(localStorage.getItem(storageKey)??'[]')
        const rows=await Promise.all(data.map(item=>verify(item,pair)))
        if(!cancelled) {setHistory(rows);setBusy(false)}
      } catch {if(!cancelled) block('Could not verify this browser’s saved plans. Check storage or open an exported plan in a clean browser profile.')}
    }
    void load()
    return ()=>{cancelled=true;d.close()}
  },[])
  useEffect(()=>{
    dialog.current?.scrollTo(0,0)
    dialog.current?.querySelector('h2')?.focus({preventScroll:true})
  },[screen,selected])

  function go(next:Screen,entry?:Entry) {
    warn('')
    setScreen(next)
    select(entry)
    setValues(['','','',''])
    confirm(false)
  }
  function back() {
    if (screen==='draft') close()
    else if(screen==='locked') go('draft')
    else go('locked',selected)
  }
  function persist(rows:Entry[]) {
    // Refuse stale snapshots, including changes since opening a second tab.
    const current=JSON.parse(localStorage.getItem(storageKey)??'[]')
    if(JSON.stringify(current)!==JSON.stringify(history)) throw Error()
    if(rows.length) localStorage.setItem(storageKey,JSON.stringify(rows))
    else localStorage.removeItem(storageKey)
    setHistory(rows)
  }
  async function run(fn:()=>Promise<void>,message='Could not save. Check browser storage and reopen this panel to refresh saved plans.') {
    if(busy) return
    warn('')
    setBusy(true)
    try {await fn()} catch {warn(message)} finally {setBusy(false)}
  }
  function lock() {
    void run(async()=>{
      const entry=await seal(planFor(pair,setting,event,Number(base),Number(delta),new Date().toISOString()))
      persist([entry,...history])
      go('locked',entry)
      baseline('');minimum('');place('');metric('')
    })
  }
  function record() {
    if(!validCounts || !confirmed || !plan || !selected || reading) return
    void run(async()=>{
      const entry=await seal(plan,analyze(plan,Number(values[1]),Number(values[3]),new Date().toISOString()))
      persist(history.map(item=>item.planSHA256===selected.planSHA256?entry:item))
      go('locked',entry)
    })
  }
  function reopen(file:File) {
    void run(async()=>{
      if(file.size>32000) throw Error()
      const entry=await verify(JSON.parse(await file.text()),pair)
      const saved=history.find(item=>item.planSHA256===entry.planSHA256)
      if(saved?.reading && entry.reading && saved.readingSHA256!==entry.readingSHA256) throw Error()
      if(!saved || (!saved.reading && entry.reading)) persist([entry,...history.filter(item=>item!==saved)])
      go('locked',saved?.reading?saved:entry)
    },'Could not open this file. Use an unchanged export for these two cuts. Check storage and any conflicting results.')
  }
  const title=screen==='draft'?'Plan a field test':screen==='delete'?'Remove this plan?':screen==='counts'?'Record final counts':reading?'Measured difference':'Test plan locked'
  return <dialog ref={dialog} className="plan-test" aria-labelledby="pt-title" data-testid="plan-test"
    onCancel={e=>{e.preventDefault();back()}} onKeyDown={e=>e.stopPropagation()}>
    <div className="pt-bar">
      <span className="eyebrow">Field test · This browser</span>
      <button onClick={back} className="ghost">{screen==='draft'?<>Close<X size={17}/></>:<><ArrowLeft size={16}/>Back</>}</button>
    </div>
    <div className="pt-wrap">
      <h2 tabIndex={-1} id="pt-title">{title}</h2>
      {blocked ? <p role="alert">{blocked}</p> : screen==='draft' ? <>
        <p>Compare two cuts with a randomized test you run separately. Use a historical rate from a similar audience and choose the smallest gain worth acting on.</p>
        <div className="pt-grid">
          <div className="pt-inputs">
            <label>Test setting<select value={setting} onChange={e=>place(e.target.value)}>
              <option value="">Choose a setting</option>{settings.map(s=><option key={s}>{s}</option>)}
            </select></label>
            <label>One event per viewer<select value={event} onChange={e=>metric(e.target.value)}>
              <option value="">Choose an outcome</option>{events.map(s=><option key={s}>{s}</option>)}
            </select></label>
            <div className="pt-twin">
              <label>Baseline (%)<input maxLength={8} inputMode="decimal" autoComplete="off" value={base} onChange={e=>baseline(e.target.value)}/></label>
              <label>Minimum gain (pp)<input maxLength={8} inputMode="decimal" autoComplete="off" value={delta} onChange={e=>minimum(e.target.value)}/></label>
            </div>
            <p className="pt-hint">Enter an absolute gain in percentage points (pp). Use up to three decimal places.</p>
          </div>
          <div className="pt-panel" aria-live="polite">
            <small>Unique viewers per cut</small>
            <strong>{size?pretty(size.perArm):'—'}</strong>
            {size ? <p>{pretty(size.perArm*2)} total · {pretty(Number(base))}% → {pretty(size.target)}%{size.raised?' · Raised for sparse expected counts':''}</p>
              : <p>{base&&delta?'Enter positive decimal rates with a sum below 100%.':'Enter both rates to estimate the sample size.'}</p>}
            <div>Equal groups · 80% target power<br/>Two-sided 5% significance level</div>
          </div>
        </div>
        <details><summary>Protocol and assumptions</summary><p>{procedure}</p><p>{stopping}</p><p>{power}</p><p>{method}</p></details>
        <div className="pt-actions">
          <button className="primary big" disabled={busy||!setting||!event||!size} onClick={lock}><LockKeyhole size={15}/>Lock plan</button>
          <button className="secondary big" disabled={busy} onClick={()=>input.current?.click()}><Upload size={16}/>Open export</button>
          <input ref={input} hidden type="file" accept=".json,application/json" onChange={e=>{
            const file=e.target.files?.[0]
            if(file) reopen(file)
            e.target.value=''
          }}/>
        </div>
        <p className="pt-hint">Lock before enrolling viewers. This saves the plan without launching a campaign.</p>
        {history.length>0 && <div className="pt-history">
          <h3>Saved for these cuts</h3>
          {history.map(entry=><button key={entry.planSHA256} onClick={()=>go('locked',entry)}>
            <span>{entry.plan.event}<small>{new Date(entry.plan.lockedAt).toLocaleString()} · {pretty(entry.plan.viewersPerCut)} per cut</small></span>
            <span>{entry.reading?'Result':'Plan'} <ArrowRight size={15}/></span>
          </button>)}
        </div>}
      </> : screen==='delete' ? <>
        <p>This removes the plan and any result from this browser. Downloaded files remain.</p>
        <div className="pt-actions">
          <button className="primary big" disabled={busy} onClick={()=>void run(async()=>{
            persist(history.filter(row=>row.planSHA256!==selected?.planSHA256))
            go('draft')
          })}>Remove from browser</button>
          <button className="secondary big" onClick={back}>Cancel</button>
        </div>
      </> : plan && selected && <>
        <p>{plan.event} · {plan.setting} · {pretty(plan.viewersPerCut)} per cut</p>
        {screen==='counts' ? <>
          <p>Enter the final number assigned and the number who completed the event. Include everyone randomized. Use complete records from the external test.</p>
          <div className="pt-grid">
            {['A · Original','B · Revised'].map((arm,i)=><div key={arm} className="pt-inputs">
              <h3>{arm}</h3>
              {['Assigned viewers','Viewers with event'].map((name,j)=>{
                const k=i*2+j
                return <label key={name}>{name}<input aria-label={arm+' '+name} inputMode="numeric" autoComplete="off" value={values[k]}
                  onChange={e=>setValues(values.map((v,index)=>k===index?e.target.value:v))}/></label>
              })}
            </div>)}
          </div>
          <p className="pt-hint">Each arm requires exactly {pretty(plan.viewersPerCut)} assigned viewers. Events must be whole counts between zero and that total. If delivery deviated, review the design separately.</p>
          <label className="pt-check"><input type="checkbox" checked={confirmed} onChange={e=>confirm(e.target.checked)}/>I confirm a single randomized test with independent viewers, full follow-up and no interim checks. I’ve verified these final counts.</label>
          <button className="primary big" disabled={busy||!validCounts||!confirmed} onClick={record}>Save final result <ArrowRight size={15}/></button>
          <p className="pt-hint">Only one final result can be saved per plan. Counts cannot be edited afterward.</p>
        </> : <>
          {reading?<div className="pt-panel">
            <small>Revised minus original · Entered counts</small>
            <strong>{signed(reading.differencePoints)} pp</strong>
            <div>95% interval · {signed(reading.interval95Points[0])} to {signed(reading.interval95Points[1])} pp</div>
            <Effect result={reading} minimum={plan.minimumPoints}/>
            <p>{reading.interpretation}</p>
          </div>:<div className="pt-panel">
            <small>Unique viewers per cut</small>
            <strong>{pretty(plan.viewersPerCut)}</strong>
            <div>{pretty(plan.viewersPerCut*2)} in total · Equal randomized allocation</div>
          </div>}
          <div className="pt-cut">
            <span>A · Original <small>{pair.originalSHA256.slice(0,12)}</small></span>
            {reading&&<span>{pretty(reading.originalEvents)} events · {pretty(reading.originalPercent)}%</span>}
          </div>
          <div className="pt-cut">
            <span>B · Revised <small>{pair.revisedSHA256.slice(0,12)}</small></span>
            {reading&&<span>{pretty(reading.revisedEvents)} events · {pretty(reading.revisedPercent)}%</span>}
          </div>
          <p>Baseline {pretty(plan.baselinePercent)}% · Minimum gain {pretty(plan.minimumPoints)} pp</p>
          {reading?<><p>{method}</p><p>{limits}</p></>:<><p>{procedure}</p><p>{stopping}</p></>}
          <details><summary>Method and verification</summary>
            <p>{power}</p>{reading?<><p>{procedure}</p><p>{stopping}</p></>:<p>{method}</p>}
            <p>Browser timestamp · {plan.lockedAt}. The checksum detects changes to this copy. It cannot certify authorship or timing.</p>
            <p className="pt-ref">{references.join(" ")}</p>
            <small>Plan SHA-256 · {selected.planSHA256}</small>
          </details>
          <div className="pt-actions">
            <button className="primary big" onClick={()=>download(selected)}><Download size={16}/>{reading?'Download result':'Download plan'}</button>
            {!reading&&<button className="secondary big" onClick={()=>go('counts',selected)}>Enter final counts</button>}
            <button className="ghost" onClick={()=>go('delete',selected)}><Trash2 size={15}/>Remove</button>
          </div>
        </>}
      </>}
      {error && <p role="alert">{error}</p>}
    </div>
  </dialog>
}

// A field observation belongs to these two exact files. Keep each endpoint
// visible even when it disagrees with the simulation or another experiment.
export function FieldEvidence({original,revised,open}:{original:Asset,revised:Asset,open:()=>void}){
  const [entries,set]=useState<Entry[]>([]),[failed,fail]=useState(false)
  useEffect(()=>{
    const pair={originalSHA256:sha(original),revisedSHA256:sha(revised)}
    const key=['virality.field.v1',pair.originalSHA256,pair.revisedSHA256].join('.')
    let active=true
    async function sync(){
      try{
        const data:Entry[]=JSON.parse(localStorage.getItem(key)??'[]')
        const verified=await Promise.all(data.map(item=>verify(item,pair)))
        if(active){set(verified);fail(false)}
      }catch{if(active){set([]);fail(true)}}
    }
    void sync()
    window.addEventListener('storage',sync)
    return ()=>{active=false;window.removeEventListener('storage',sync)}
  },[original.sha256,revised.sha256])
  if(failed)return <p className="note">Could not read saved field tests in this browser.</p>
  if(!entries.length)return null
  const measured=entries.filter(e=>e.reading),pending=entries.length-measured.length
  return <div className="field-summary">
    <div className="line space"><span className="eyebrow">Field evidence</span><button className="link" onClick={open}>View tests <ArrowUpRight size={14}/></button></div>
    {measured.map(({plan,planSHA256,reading})=>reading&&<article key={planSHA256}>
      <p>{plan.event} · {pretty(plan.viewersPerCut)} per cut</p>
      <strong>{signed(reading.differencePoints)} pp</strong>
      <small>95% interval {signed(reading.interval95Points[0])} to {signed(reading.interval95Points[1])} pp</small>
      <p>{reading.interpretation}</p>
    </article>)}
    {!!measured.length&&<div className="note">User-entered counts. Read each outcome separately. Check randomization and follow-up before acting.</div>}
    {!!pending&&<div className="note">{pending} locked {pending===1?'plan awaits':'plans await'} final counts.</div>}
  </div>
}
