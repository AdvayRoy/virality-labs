import {useState,useEffect,useRef} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,ArrowUpRight,ChevronRight,LoaderCircle,Pause,Play,Scissors,X,Volume2,VolumeX} from 'lucide-react'
import {type Asset,type Result,n,pct,request,errorText,safeUrl} from './api'
import './openings.css'

type Window={start:number,hook:number,watch_rate:number,delta_pp:number,wins:number,segment_pp:number[]}
type Experiment={population:number,seeds:number,candidates:Window[],labels:string[],limitation:string}
const change=(value:number)=>(value>0?'+':'')+value.toFixed(2)+' pp'
const stamp=(t:number)=>t.toFixed(2)+'s'

function Preview({asset,offset,playing,audible,seek}:{asset:Asset,offset:number,playing:boolean,audible:boolean,seek:number}){
  const ref=useRef<HTMLVideoElement>(null)
  useEffect(()=>{
    const v=ref.current!
    function start(){
      v.currentTime=offset
      if(playing)v.play().catch(()=>{})
      else v.pause()
    }
    const step=()=>{if(v.currentTime>=offset+2||v.ended)start()}
    if(v.readyState)start()
    v.addEventListener('loadedmetadata',start)
    v.addEventListener('ended',step)
    const timer=setInterval(()=>{if(playing)step()},32)
    return ()=>{clearInterval(timer);v.removeEventListener('ended',step);v.removeEventListener('loadedmetadata',start);v.pause()}
  },[playing,offset,seek])
  return <video preload="auto" ref={ref} src={asset.url} muted={!audible} playsInline/>
}

function Workbench({asset,experiment,first,close,render,busy,existing}:{asset:Asset,experiment:Experiment,first:number,close:()=>void,render:(time:number)=>void,busy:boolean,existing:boolean}){
  const modal=useRef<HTMLDialogElement>(null)
  const [index,select]=useState(first),[playing,play]=useState(true),[audio,mute]=useState(false)
  useEffect(()=>{const el=modal.current!;el.showModal();return ()=>el.close()},[])
  const {labels,seeds,candidates}=experiment,candidate=candidates[index],original=candidates[0]
  const max=Math.max(.01,...candidate.segment_pp.map(x=>Math.abs(x)))
  const positive=candidate.segment_pp.filter(x=>x>0).length
  const positiveTotal=candidate.delta_pp>0
  return createPortal(<dialog ref={modal} className="opening-dialog" aria-label="Test openings" onCancel={close} onClick={e=>{if(e.target===e.currentTarget)close()}}>
    <div className="op-wrap">
      <div className="line space"><div className="eyebrow"><span className="spark"/>Opening test · {n(experiment.population)} simulated viewers</div>
        <button className="icon" onClick={close} aria-label="Close opening test"><X/></button></div>
      <h2>Where should the film start?</h2>
      <div className="op-main">
        <section>
          <div className="op-preview">
            <div><span>Original <small>0.00s</small></span><Preview asset={asset} offset={0} playing={playing} audible={false} seek={index}/></div>
            <div><span>Proposed <small>{stamp(candidate.start)}</small></span><Preview asset={asset} offset={candidate.start} playing={playing} audible={audio} seek={index}/></div>
          </div>
          <div className="op-control"><button className="secondary" onClick={()=>play(!playing)}>{playing?<Pause size={14}/>:<Play size={14}/>}{playing?'Pause':'Play'} both</button>
          <small>First 2s · Loop</small>{asset.features.has_audio&&<button className="icon" title="Proposed opening audio" aria-label="Toggle proposed opening audio" onClick={()=>mute(!audio)}>{audio?<Volume2/>:<VolumeX/>}</button>}</div>
        </section>
        <section>
          <div className="op-opts">
            {candidates.slice(1).map((c,i)=><button data-testid={'candidate-'+i} key={c.start} aria-pressed={index===i+1} onClick={()=>select(i+1)}>
              <b>{stamp(c.start)}</b><small>{change(c.delta_pp)}</small>
            </button>)}
          </div>
          <div className="op-gain">
            <div className="eyebrow">Simulated watch rate</div>
            <div className="line space"><h3>{pct(original.watch_rate,2)} <ArrowRight size={17}/> {pct(candidate.watch_rate,2)}</h3><b>{change(candidate.delta_pp)}</b></div>
            <p>{candidate.wins} of {seeds} matched runs favor this opening. {positiveTotal?positive+' of '+labels.length+' viewing styles improve on average.':'Keep the original as the control.'}</p>
          </div>
          <div className="op-groups">
            {labels.map((label,i)=><div key={i}><span>{label}</span>
              <div><i style={{left:(50+Math.min(0,candidate.segment_pp[i])/max*50)+'%',width:(50*Math.abs(candidate.segment_pp[i])/max)+'%',background:candidate.segment_pp[i]<0?'#acbfe6':'var(--accent)'}}/></div>
              <small>{change(candidate.segment_pp[i])}</small>
            </div>)}
          </div>
          <div className="op-caveat">
            <h3>Why the score moved</h3>
            <p>Opening activity changes from {original.hook.toFixed(3)} to {candidate.hook.toFixed(3)}. The model uses motion, contrast and audio energy to change preference and watch probability. It holds duration, later features and references fixed.</p>
            <p className="note">These starts were screened on the same simulations. Check speech and context. Rendering measures the complete cut again.</p>
          </div>
          <button className="primary stretch big" data-testid="render-opening" disabled={busy} onClick={()=>{render(candidate.start);close()}}><Scissors size={17}/>Render from {stamp(candidate.start)} <ArrowRight size={16}/></button>
          <div className="note centered">Local render · {stamp(asset.features.duration-candidate.start)} cut{existing?' · New project':''}</div>
        </section>
      </div>
    </div>
  </dialog>,document.body)
}

export function Openings({asset,result,runId,busy,existing,render,inspect}:{asset:Asset,result:Result,runId:string,busy:boolean,existing:boolean,render:(s:number)=>void,inspect:(i:number)=>void}){
  const [exp,set]=useState<Experiment>(),[err,fail]=useState(''),[nonce,retry]=useState(0),[active,show]=useState(false)
  useEffect(()=>{
    let here=true
    fail('')
    request<Experiment>('/api/simulations/'+runId+'/openings').then(x=>{if(here)set(x)}).catch(e=>{if(here)fail(errorText(e))})
    return ()=>{here=false}
  },[runId,nonce])
  const groups=result.segments.map((s,i)=>({...s,i})).filter(s=>s.exposures>0)
  const weak=groups.sort((a,b)=>b.skips/b.exposures-a.skips/a.exposures)[0]
  const baseline=exp?.candidates[0],choice=exp?.candidates.slice(1).sort((a,b)=>b.delta_pp-a.delta_pp)[0]
  const best=exp&&choice?exp.candidates.indexOf(choice):0
  const rec=asset.recommendations.find(r=>r.title==='Tighten the opening')
  const refs=asset.evidence.records.filter(r=>rec?.evidence_ids.includes(r.id)&&safeUrl(r.url))
  return <section className="op-lead" data-testid="opening-action">
    <div className="line space"><div className="eyebrow"><span className="spark"/>Next edit</div><small>Seed {result.seed}</small></div>
    <h2>{choice&&choice.delta_pp>0?'Try starting at '+stamp(choice.start)+'.':choice?'Keep the original opening.':exp?'Review the full clip.':'Test the opening.'}</h2>
    {weak&&<p><button className="op-text" onClick={()=>inspect(weak.i)}>{weak.name} <ArrowUpRight size={12}/></button> skipped {pct(weak.skips/weak.exposures)} of {n(weak.exposures)} simulated exposures, the highest rate here.</p>}
    {choice&&baseline&&exp?<div className="op-idea">
      <button className="op-entry" data-testid="openings" onClick={()=>show(true)}>
        <div className="op-film"><Preview asset={asset} offset={choice.start} playing={false} audible={false} seek={0}/><span><Play size={11} fill="currentColor"/></span></div>
        <div><small>Top alternate · {exp.seeds} paired runs</small>
          <strong>{change(choice.delta_pp)} <span>watch rate</span></strong>
          <b>Compare {exp.candidates.length} openings <ChevronRight size={14}/></b>
        </div>
      </button>
      <details><summary>How we chose this frame</summary>
        <p>In the first two seconds, measured activity changes from {baseline.hook.toFixed(3)} to {choice.hook.toFixed(3)}. We changed only this input and ranked starts by simulated watch rate. {choice.wins} of {exp.seeds} paired runs favored this start. This is a screen for edits to test.</p>
        {rec&&<p>{rec.detail}</p>}
        {refs.length>0&&<div className="links">References {refs.map((r,i)=><a key={r.id} href={safeUrl(r.url)} target="_blank" rel="noopener">{r.creator||'Post '+(i+1)}<ArrowUpRight size={11}/></a>)}</div>}
        <a className="link" href={'/api/simulations/'+runId+'/openings'} download="opening-test.json">Download results <ArrowUpRight size={12}/></a>
      </details>
    </div>:err?<p className="note">Opening test unavailable. <button className="link" onClick={()=>retry(n=>n+1)}>Retry</button></p>:
      !exp?<div className="op-busy"><LoaderCircle size={17} className="spin"/>Testing alternate starts on the same viewers…</div>:<p>This clip has no second two-second window to test.</p>}
    {active&&exp&&<Workbench asset={asset} experiment={exp} close={()=>show(false)} busy={busy} render={render} existing={existing} first={best}/>}
  </section>
}
