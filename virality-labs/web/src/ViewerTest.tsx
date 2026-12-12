import {useEffect, useRef, useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight, Download, FastForward, Play, Trash2, X} from 'lucide-react'
import type {Asset} from './api'
import './viewer.css'

type Arm = 'A' | 'B'
type Outcome = 'held' | 'skipped' | 'interrupted'
type Counts = Record<Arm,Record<Outcome,number>>
type Stage = 'plan' | 'consent' | 'play' | 'review' | 'return' | 'results' | 'erase'
type Trial = {arm:Arm, started:boolean, outcome?:Outcome}
const arms: Arm[] = ['A','B']
const question = 'Does the edit change the share of viewers who let the first three seconds play?'
const limits = 'Small groups can differ by chance. Volunteers self-report eligibility and repeat visits cannot be detected. Muted playback cannot establish attention, feed retention or future reach.'
const protocol = 'Each adult volunteer sees one muted cut, with a 50% chance of either version. An early skip means activating Skip before 3 seconds of playback. Stop at 4 seconds. Exclude interruptions and omit withdrawals.'
const fingerprint = (a:Asset) => (a as Asset & {sha256?:string}).sha256 || ''
const eligible = (a:Asset) => /^[a-f0-9]{64}$/i.test(fingerprint(a)) &&
  /^\/api\/assets\/[a-z0-9_-]+\/video\.mp4$/i.test(a.url) && Number.isFinite(a.features.duration) && a.features.duration >= 4

function read(key:string):Counts {
  const raw = localStorage.getItem(key)
  const counts:Counts = {A:{held:0,skipped:0,interrupted:0},B:{held:0,skipped:0,interrupted:0}}
  if (raw !== null) {
    const data = JSON.parse(raw)
    for (const arm of arms) for (const k of ['held','skipped','interrupted'] as const) {
      const n = data[arm][k]
      if (!Number.isSafeInteger(n) || n < 0) throw new Error('Invalid counts')
      counts[arm][k] = n
    }
  }
  return counts
}

function summary(counts:Counts, arm:Arm) {
  const c = counts[arm], usable = c.held + c.skipped
  return {...c,usable,heldFraction:usable ? c.held / usable : null}
}

type PilotProps = {original:Asset,revised:Asset,close:()=>void}

export function ViewerTest(props:PilotProps) {
  const pair = ['virality.viewer.v1',fingerprint(props.original),fingerprint(props.revised)].join('.')
  return createPortal(<Pilot key={pair} storageKey={pair} {...props}/>,document.body)
}

function Pilot({original,revised,close,storageKey:key}:PilotProps & {storageKey:string}) {
  const cuts = {A:original,B:revised}
  const ready = eligible(original) && eligible(revised) && fingerprint(original) !== fingerprint(revised) && original.url !== revised.url
  const dialog = useRef<HTMLDialogElement>(null)
  const media = useRef<HTMLVideoElement>(null)
  const skip = useRef<HTMLButtonElement>(null)
  const trial = useRef<Trial|null>(null)
  const [stage,show] = useState<Stage>('plan')
  const [accepted,accept] = useState(false)
  const [started,start] = useState(false)
  const [counts,setCounts] = useState<Counts|null>(null)
  const [error,warn] = useState('')

  useEffect(()=>{
    const d=dialog.current!
    d.showModal()
    return ()=>{trial.current=null;d.close()}
  },[])
  useEffect(()=>{
    dialog.current?.scrollTo(0,0)
    dialog.current?.querySelector<HTMLHeadingElement>('#vt-heading')?.focus({preventScroll:true})
    if (stage!=='play') return
    const video = media.current!
    let frame = 0, last = performance.now(), progress = 0
    const interrupted = ()=>finish('interrupted')
    const hidden = ()=>{if(document.hidden) interrupted()}
    const tick = (now:number)=>{
      if (!trial.current || trial.current.outcome) return
      if (trial.current.started) {
        if (now-last>500) return interrupted()
        if (video.currentTime>progress) {progress=video.currentTime; last=now}
        if (video.currentTime>=4) return finish('held')
      } else last=now
      frame = requestAnimationFrame(tick)
    }
    const timeout = window.setTimeout(interrupted,12000)
    window.addEventListener('blur',interrupted)
    document.addEventListener('visibilitychange',hidden)
    frame = requestAnimationFrame(tick)
    return ()=>{
      clearTimeout(timeout)
      cancelAnimationFrame(frame)
      window.removeEventListener('blur',interrupted)
      document.removeEventListener('visibilitychange',hidden)
    }
  },[stage])
  // Focus only after React commits the enabled button, even for cached local clips.
  useEffect(()=>{
    if(stage==='play' && started) skip.current?.focus()
  },[stage,started])

  function begin() {
    if (!accepted || !ready || trial.current) return
    const arm = arms[crypto.getRandomValues(new Uint8Array(1))[0] % 2]
    const t:Trial = {arm, started:false}
    trial.current=t
    start(false)
    show('play')
    const v=media.current!
    v.muted=true
    v.src=cuts[arm].url
    v.play().catch(()=>{if(trial.current===t) finish('interrupted')})
  }
  function stop() {
    const v=media.current!
    v.pause()
    v.removeAttribute('src')
    v.load()
    start(false)
  }
  function finish(outcome:Outcome) {
    const t=trial.current
    if (!t || t.outcome) return
    t.outcome=outcome
    stop()
    show('review')
  }
  function release() {
    trial.current=null
    stop()
    accept(false)
    warn('')
    show('return')
  }
  function save(interrupted=false) {
    const t=trial.current
    if (!t?.outcome) return
    try {
      const next=read(key)
      next[t.arm][interrupted?'interrupted':t.outcome]++
      localStorage.setItem(key,JSON.stringify(next))
      release()
    } catch {warn('Could not save on this device. Retry or withdraw.')}
  }
  function results() {
    warn('')
    try {setCounts(read(key))}
    catch {setCounts(null); warn('Cannot read local counts. Check browser storage or clear this pair.')}
    show('results')
  }
  function erase() {
    try {localStorage.removeItem(key);results()}
    catch {warn('Could not clear this browser’s storage.')}
  }
  function download() {
    if (!counts) return
    const data={protocolVersion:1,question,protocol,limits,cuts:arms.map(arm=>({
      arm,cut:arm==='A'?'Original':'Revised',sha256:fingerprint(cuts[arm]),...summary(counts,arm)
    }))}
    const link=document.createElement('a')
    link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
    link.download='viewer-pilot-'+fingerprint(revised).slice(0,10)+'.json'
    link.click()
    window.setTimeout(()=>URL.revokeObjectURL(link.href),2000)
  }
  function back() {
    if(stage==='plan') close()
    else if(stage==='erase') results()
    else if(stage==='results'||stage==='return') {warn('');show('plan')}
    else release()
  }
  const facilitator = stage==='plan'||stage==='results'||stage==='erase'
  const disrupted=trial.current?.outcome==='interrupted'
  return <dialog className="viewer-test" data-testid="viewer-test" ref={dialog} aria-labelledby="vt-heading"
    onCancel={e=>{e.preventDefault();back()}} onKeyDown={e=>e.stopPropagation()}>
    <div className="vt-page">
      <div className="vt-bar">
        <span><svg width="26" height="20" viewBox="0 0 48 36" aria-hidden="true" fill="var(--accent)"><path d="M0 2h10l14 32H14Z M14 2h10l5 11-5 11Z M37 2h11L34 34H24Z"/></svg>Viewer pilot</span>
        {facilitator ? <button className="ghost" onClick={back}>{stage==='plan'?'Close':'Back'}<X size={16}/></button>
          :stage!=='return' && <button className="ghost" onClick={release}>{stage==='consent'?'Decline':'Withdraw'}</button>}
      </div>
      <div className="vt-player" hidden={stage!=='play'}>
        <h2 tabIndex={-1} id={stage==='play'?'vt-heading':undefined} aria-live="polite">{started?'Playing muted':'Loading clip…'}</h2>
        <video ref={media} playsInline muted preload="none" disablePictureInPicture disableRemotePlayback
          onPlaying={()=>{
            const t=trial.current
            if (!t || t.outcome) return
            if (document.hidden || media.current!.duration<4) return finish('interrupted')
            t.started=true
            start(true)
          }}
          onSeeking={()=>finish('interrupted')} onError={()=>finish('interrupted')}
          onWaiting={()=>{if(trial.current?.started) finish('interrupted')}}
          onVolumeChange={e=>{if(!e.currentTarget.muted) finish('interrupted')}}
          onRateChange={e=>{if(e.currentTarget.playbackRate!==1) finish('interrupted')}}
          onPause={e=>finish(e.currentTarget.ended && e.currentTarget.currentTime>=4?'held':'interrupted')}
          onEnded={e=>finish(e.currentTarget.currentTime>=4?'held':'interrupted')}/>
        <button className="primary big" ref={skip} disabled={!started}
          onClick={()=>finish(media.current!.currentTime<3?'skipped':'held')}>Skip <FastForward size={18}/></button>
      </div>
      {stage!=='play' && <div className="vt-body">
        <div className="eyebrow">{facilitator?'Facilitator · Local study':'Volunteer · Private session'}</div>
        {stage==='plan' && <>
          <h2 tabIndex={-1} id="vt-heading">{question}</h2>
          {ready ? <>
            <p>{protocol}</p>
            <div className="vt-note">Use one tab. Invite each person once. Set a sample size before checking results. Open the consent screen before handing over the device. Keep both cuts and results out of sight.</div>
            <div className="vt-actions">
              <button className="primary big" onClick={()=>show('consent')}>Prepare for a viewer <ArrowRight size={17}/></button>
              <button className="secondary big" onClick={results}>View results</button>
            </div>
          </> : <p>Choose two distinct local cuts of at least four seconds each. Both cuts need a verified file hash.</p>}
        </>}
        {stage==='consent' && <>
          <h2 tabIndex={-1} id="vt-heading">Watch one short clip?</h2>
          <p>You’ll see a randomly chosen video, muted for up to four seconds. Skip whenever you like. We measure whether you skip early and flag playback interruptions.</p>
          <p>Taking part is optional. You can withdraw until you confirm. This browser stores totals only. The facilitator can export them. In a small group, someone may infer your response.</p>
          <label className="vt-check"><input type="checkbox" checked={accepted} onChange={e=>accept(e.target.checked)}/>I’m 18 or older, haven’t seen either cut before and agree to take part.</label>
          <button className="primary big" disabled={!accepted} onClick={begin}><Play size={16}/>Start clip</button>
        </>}
        {stage==='review' && <>
          <h2 tabIndex={-1} id="vt-heading">{disrupted?'Playback interrupted':'Include your response?'}</h2>
          <p>{disrupted?'This viewing can only be counted as interrupted. It will be excluded from the comparison.':'If something distracted you, count this viewing as interrupted to exclude it.'} After saving, individual responses cannot be removed.</p>
          <div className="vt-actions">
            <button className="primary big" onClick={()=>save()}>{disrupted?'Count interruption':'Include response'}</button>
            {!disrupted && <button className="secondary big" onClick={()=>save(true)}>Count as interrupted</button>}
            <button className="ghost big" onClick={release}>Withdraw and discard</button>
          </div>
        </>}
        {stage==='return' && <>
          <h2 tabIndex={-1} id="vt-heading">Thank you.</h2>
          <p>Please hand the device back to the facilitator.</p>
          <button className="secondary big" onClick={back}>Facilitator setup <ArrowRight size={16}/></button>
        </>}
        {stage==='results' && <>
          <h2 tabIndex={-1} id="vt-heading">Three seconds without a skip</h2>
          <p>Observed in this browser · Share of usable viewings. Interrupted trials are excluded.</p>
          {counts && <div className="vt-metrics">{arms.map(arm=>{
            const c=summary(counts,arm)
            return <div key={arm}>
              <strong>{arm} · {arm==='A'?'Original':'Revised'}</strong>
              <small>SHA {fingerprint(cuts[arm]).slice(0,10)}</small>
              <b>{c.heldFraction===null?'—':Math.round(c.heldFraction*100)+'%'}</b>
              <span>{c.usable ? c.held+' of '+c.usable+' reached 3s' : 'No usable trials'}</span>
              <small>{c.skipped} early skips · {c.interrupted} interrupted</small>
            </div>
          })}</div>}
          <p>{limits}</p>
          <div className="vt-actions">
            <button className="secondary big" disabled={!counts} onClick={download}><Download size={16}/>Export totals</button>
            <button className="ghost big" onClick={()=>show('erase')}><Trash2 size={15}/>Clear this pair</button>
          </div>
        </>}
        {stage==='erase' && <>
          <h2 tabIndex={-1} id="vt-heading">Erase both totals?</h2>
          <p>This permanently clears this cut pair in this browser. Any downloaded files remain.</p>
          <div className="vt-actions"><button className="primary big" onClick={erase}>Erase totals</button><button className="secondary big" onClick={results}>Cancel</button></div>
        </>}
        {error && <p role="alert">{error}</p>}
      </div>}
    </div>
  </dialog>
}
