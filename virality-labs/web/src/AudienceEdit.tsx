import {useEffect,useRef,useState} from 'react'
import {ArrowRight,ArrowUpRight,Check,LoaderCircle,Play,Scissors,WandSparkles} from 'lucide-react'
import {Dialog} from './Research'
import {errorText,n,pct,request,safeUrl,type Asset,type Job,type Result,type Status} from './api'
import {type Clip} from './sequence'
import './audience-edit.css'
const goals={watch:'Watch rate',engagement:'Engagement rate',shares:'Share rate'}
type Goal=keyof typeof goals
export type Aim={audience:number,goal:Goal}
type Choice={start:number,hook:number,motion:number,contrast:number,audio:number,rate:number,delta_pp:number,wins:number}
export type Target={audience:string,goal:Goal,selected:Choice,control:Choice,windows:Choice[],population:number,seeds:number,seed:number,method:string}
type Plan={changes:string[],duration:number,segments:Clip[],target:Target,sent_references:number}
type Props={asset:Asset,simulation:string,result:Result,status:Status|null,close:()=>void,send:(aim:Aim)=>void,local:(clips:Clip[])=>void}
const dp=(x:number)=>Math.abs(x)<.005?'≈0 pp':(x>0?'+':'')+x.toFixed(2)+' pp'

export function AudienceEdit({asset,simulation,result,status,close,send,local}:Props){
  const [audience,choose]=useState(1),[goal,measure]=useState<Goal>('watch')
  const [plan,set]=useState<Plan>(),[error,warn]=useState(''),[attempt,retry]=useState(0)
  const [selected,select]=useState(0)
  const preview=useRef<HTMLVideoElement>(null)
  const names=['All viewers',...result.segments.map(s=>s.name)]
  const api=status?.devin_mode==='api',t=plan?.target
  useEffect(()=>{
    let active=true
    set(undefined);warn('')
    request<Plan>('/api/simulations/'+simulation+'/audience-cut?audience='+audience+'&goal='+goal).then(p=>{
      if(active){set(p);select(p.target.selected.start)}
    }).catch(e=>{if(active)warn(errorText(e))})
    return ()=>{active=false}
  },[simulation,goal,audience,attempt])
  function previewAt(start:number){
    select(start)
    if(preview.current){
      preview.current.currentTime=start
      void preview.current.play().catch(()=>{})
    }
  }
  const choice=t?.windows.find(v=>v.start===selected)
  return <Dialog wide title="Edit with Devin" close={close}>
    <div className="aud-edit" data-testid="audience-editor">
      <div className="aud-picks">
        <label>Simulated audience<select aria-label="Target audience" value={audience} onChange={e=>choose(+e.target.value)}>
          {names.map((s,i)=><option key={s} value={i}>{s} · {n(i?result.segments[i-1].population:result.population)}</option>)}
        </select></label>
        <label>Optimize for<select aria-label="Optimization goal" value={goal} onChange={e=>measure(e.target.value as Goal)}>
          {Object.entries(goals).map(([id,s])=><option value={id} key={id}>{s}</option>)}
        </select></label>
      </div>
      {error?<p role="alert">{error} <button className="link" onClick={()=>retry(v=>v+1)}>Retry</button></p>:!plan||!t?<div className="aud-wait"><LoaderCircle className="spin" size={18}/>Measuring openings and testing matched audiences locally…</div>:<>
        <div className="aud-pair">
          <div className="aud-reel">
            <video key={selected} ref={preview} src={asset.url} playsInline autoPlay muted controls
              onLoadedMetadata={e=>e.currentTarget.currentTime=selected}
              onTimeUpdate={e=>{const v=e.currentTarget;if(v.currentTime>=selected+2||v.currentTime<selected-.1)v.currentTime=selected}}/>
            <small>Preview · {selected.toFixed(2)}–{(selected+2).toFixed(2)}s</small>
          </div>
          <div>
            <div className="eyebrow">Simulated {goals[goal].toLowerCase()}</div>
            <div className="aud-number">{pct(t.control.rate,2)} <ArrowRight size={18}/> {pct(t.selected.rate,2)}</div>
            <p>{Math.abs(t.selected.delta_pp)<.005?'The difference rounds to zero. Keep the original as your control.':t.selected.delta_pp<=0?'The original tied or beat every alternative. Keep it as the control.':'The leading alternative won '+t.selected.wins+' of '+t.seeds+' paired trials for '+t.audience.toLowerCase()+'.'} Click a row to preview its opening.</p>
            <div className="aud-ranking">
              {t.windows.map(c=><button key={c.start} aria-pressed={selected===c.start} onClick={()=>previewAt(c.start)}>
                <Play size={11}/><span>{c.start===0?'Original':c.start.toFixed(2)+'s'}</span>
                <span>{pct(c.rate,2)}</span><span>{c.start?dp(c.delta_pp):'Control'}</span>{c.start===t.selected.start&&<Check size={13}/>}
              </button>)}
            </div>
            {choice&&<small>Motion {choice.motion.toFixed(2)} · Contrast {choice.contrast.toFixed(2)} · Sound {choice.audio.toFixed(2)}</small>}
          </div>
        </div>
        <div className="aud-brief">
          <b>Proposed cut · {t.audience}</b>
          <p>{plan.changes[0]} Check for interrupted speech. Devin works from your original. Applying locally replaces the current sequence and can be undone.</p>
          <details><summary>Attention model · Evidence and assumptions</summary>
            <p>{goal==='watch'?'We use watch rate as a proxy for continued viewing. In the 32-video study, the four-region onset model had 12.02 percentage points of prediction error for watch fraction. Lab viewing behavior had 9.73. Use the blind viewer test in Compare to check an edit.':'The fMRI study measured watch duration and daily views. It provides no estimate of shares or engagement for your video. Treat this ranking as a hypothesis and check it against published outcomes.'}</p>
            <p>Visual cuts can prompt an orienting response. A viewer may notice a change and still scroll away. In a separate analysis of 32 YouTube videos, observed viewing behavior predicted watch duration better than onset fMRI alone. We use activity to propose an edit and let real viewers settle the question.</p>
            <p>We sample video and audio six times a second. The two-second activity score weights motion at 55%, scaled contrast at 25% and audio energy at 20%. These are model assumptions. Each opening uses the same {n(t.population)} synthetic profiles per seed, across {t.seeds} seeds. Screening changes only the opening score. Rates include repeat exposures.</p>
            <p>We select the highest mean among the alternatives, even if the original wins. Actual editing may change the sequence, speech and pace. Reanalysis tests the returned MP4. Real audience effects remain unknown.</p>
            <a href="/science" target="_blank" rel="noreferrer">Neuroscience, source studies and controls <ArrowUpRight size={13}/></a>
          </details>
        </div>
        <p className="aud-notice">{api?'Devin Cloud · '+status?.devin_max_acu+' ACU limit. Sends the normalized source video, extracted text, simulation summary, '+plan.sent_references+' reference records and proposed cut. Only send authorized footage.':
          status?.devin?'Devin CLI receives the working copy, numeric brief and edit instructions. This starts a billable session.':'Devin is disconnected. Apply the plan to your timeline to render locally.'}</p>
        {selected!==t.selected.start?<div className="aud-commit"><small>Preview only · {selected.toFixed(2)}s</small><button className="secondary" onClick={()=>previewAt(t.selected.start)}>Return to proposed cut <ArrowRight size={14}/></button></div>:<div className="aud-commit">
          <button className="secondary" onClick={()=>local(plan.segments)}><Scissors size={15}/>Apply locally</button>
          {status?.devin&&<button data-testid="approve-devin" className="primary" onClick={()=>send({audience,goal})}><WandSparkles size={15}/>Send to Devin {api?'Cloud':'CLI'}</button>}
        </div>}
      </>}
    </div>
  </Dialog>
}

export function AudienceReport({job,base,after}:{job:Job,base:Result,after?:Result}){
  const t=job.asset?.edit?.audience_test
  if(!t)return null
  function value(r:Result){
    const s=t!.audience==='All viewers'?r:r.segments.find(x=>x.name===t!.audience)
    if(!s?.exposures)return null
    return (t!.goal==='watch'?s.watches:t!.goal==='shares'?s.shares:s.shares+s.likes+s.comments+s.saves)/s.exposures
  }
  const a=value(base),b=after?value(after):null
  return <div className="aud-brief aud-receipt">
    <div className="eyebrow">Devin · Rendered cut</div>
    <h3>{t.audience}</h3>
    {a!=null&&b!=null?<><div className="aud-number">{pct(a,2)} <ArrowRight size={16}/>{pct(b,2)}</div>
      <p>{dp(100*(b-a))} simulated {goals[t.goal].toLowerCase()} · Seed {t.seed}. The full audience comparison follows.</p></>:<p>Run both files to check the selected audience.</p>}
    <small>Opening screen · {dp(t.selected.delta_pp)} over {t.seeds} paired trials. The full edit can differ.</small>
    {safeUrl(job.session_url)&&<a href={job.session_url!} target="_blank" rel="noreferrer">Open Devin session <ArrowUpRight size={13}/></a>}
  </div>
}
