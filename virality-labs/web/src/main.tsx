import {createRoot} from 'react-dom/client'
import {useEffect,useRef,useState} from 'react'
import {Menu as MenuIcon,Bookmark, FolderOpen, FlaskConical, BookOpen, ChevronLeft, LoaderCircle, Plus, X} from 'lucide-react'
import {PlanReview,type SearchControls} from './Oriane'
import {FeedbackInput,type Feedback} from './Review'
import {Menu} from './Menu'
import {Reference} from './Reference'
import {Atlas} from './Atlas'
import {Studio} from './Studio'
import {Analysis} from './Analysis'
import {Simulation} from './Simulation'
import {Compare} from './Compare'
import {Dialog,Research} from './Research'
import {errorText,request,stream,type Asset,type Job,type Provider,type Run,type Status} from './api'
import '@fontsource/ibm-plex-mono/latin-500.css'
import './style.css'

import {Boards} from './Boards'
import {Projects,remember,reviewSession,openSession,sampleCase,type View,type Session} from './Projects'
import './studio-plus.css'
import './glass.css'
import './launch.css'
import {Cutroom} from './Cutroom'
import type {Clip} from './sequence'

import {AudienceEdit,type Aim} from './AudienceEdit'
import './black.css'
import './desk.css'

const storageKey='virality.studio'
function load():Session|undefined{
  try{return JSON.parse(sessionStorage.getItem(storageKey)||'null')??undefined}catch{return undefined}
}
function save(state?:Session){
  try{
    if(state)sessionStorage.setItem(storageKey,JSON.stringify(state))
    else sessionStorage.removeItem(storageKey)
  }catch{/* Storage is optional. */}
}

function useSimulation(id?:string){
  const [run,setRun]=useState<Run>(),[nonce,bump]=useState(0)
  useEffect(()=>{
    if(!id){setRun(undefined);return}
    setRun({id,ticks:[]})
    return stream(id,setRun)
  },[id,nonce])
  return [run?.id===id?run:undefined,()=>bump(i=>i+1)] as const
}

function landingAction(id:string){
  document.querySelector<HTMLElement>('[data-testid="'+id+'"]')?.click()
}

function App(){
  const [audience,showAudience]=useState(false),[bring,showBring]=useState(false)
  const [targetCuts,setTargetCuts]=useState<Clip[]>()
  const [phase,showPhase]=useState('')
  const intake=useRef<HTMLInputElement>(null)
  const [source,setSource]=useState<{file:File,post:import('./postBrief').Post}>()
  const [projects,showProjects]=useState(location.hash==='#projects'),[boards,showBoards]=useState(false),[progress,setProgress]=useState('')
  const [menu,showMenu]=useState(false),[atlas,showAtlas]=useState(false)
  const [feedback,setFeedback]=useState<Feedback>()
  const [searching,search]=useState(false)
  const [session,store]=useState<Session|undefined>(()=>['#case','#devin','#trial','#film','#edit','#use-cases','#product','#pricing','#workflow','#faq','#home'].includes(location.hash)?undefined:load())
  const [status,setStatus]=useState<Status|null>(null),[asset,setAsset]=useState<Asset>(),[job,setJob]=useState<Job>()
  const [research,showResearch]=useState(false),[consent,showConsent]=useState(false),[confirm,showConfirm]=useState(false)
  const [attaching,setAttaching]=useState(false)
  const [busy,setBusy]=useState(false),[error,fail]=useState('')
  const [original,reconnect]=useSimulation(session?.original),[revised,reopen]=useSimulation(session?.revised)
  const view=session?.view
  useEffect(()=>{request<Status>('/api/status').then(setStatus).catch(()=>fail('The local server is unavailable. Check the connection and refresh.'))},[])
  useEffect(()=>{save(session)},[session])
  useEffect(()=>{
    async function launch(){
      if(location.hash!=='#devin')return
      history.replaceState(null,'',location.pathname)
      try{
        const {trial}=await request<{trial?:string}>('/api/launch-review')
        if(!trial){location.replace('/#film');location.reload();return}
        const {asset,original,job,revised}=await request<Session>('/api/reviews/'+trial)
        switchProject(reviewSession({asset,original,job,revised,view:'compare'}))
      }catch(e){fail(errorText(e))}
    }
    void launch()
    window.addEventListener('launch-review',launch)
    window.addEventListener('hashchange',launch)
    return ()=>{window.removeEventListener('launch-review',launch);window.removeEventListener('hashchange',launch)}
  },[])
  useEffect(()=>{if(location.hash==='#render-proof'){
    history.replaceState(null,'',location.pathname)
    void showcase()
  }},[])
  useEffect(()=>{
    if(session&&session.asset===asset?.id&&asset){
      try{remember(session,asset)}
      catch{fail('Project history unavailable. Check your browser storage.')}
    }
  },[session,asset])
  function switchProject(s?:Session){
    setSource(undefined);setAsset(undefined);setJob(undefined);setFeedback(undefined);store(s);fail('')
    showProjects(false);showConfirm(false);showBoards(false)
    if(location.hash)history.replaceState(null,'',location.pathname)
    window.scrollTo(0,0)
  }
  async function showcase(){
    if(busy)return
    setBusy(true)
    try{switchProject(await sampleCase(setProgress))}
    catch(e){showProjects(false);fail(errorText(e))}
    finally{setBusy(false);setProgress('')}
  }
  async function attach(file:File){
    if(!session?.original||busy)return
    if(file.size>100*1024*1024)return fail('Select a revision under 100 MB.')
    const form=new FormData()
    form.set('file',file);form.set('simulation_id',session.original)
    setBusy(true);setAttaching(true);fail('')
    try{
      const j=await request<Job>('/api/alternatives',form)
      setJob(j);setFeedback(undefined)
      store({...session,view:'compare',job:j.id,revised:undefined,
        project:session.job?crypto.randomUUID():session.project})
    }catch(e){fail(errorText(e))}
    finally{setBusy(false);setAttaching(false)}
  }
  useEffect(()=>{window.scrollTo(0,0)},[view])
  useEffect(()=>{
    if(!session?.asset||asset)return
    let closed=false
    request<Asset>('/api/assets/'+encodeURIComponent(session.asset)).then(a=>{if(!closed)setAsset(a)})
      .catch(()=>{if(!closed){store(undefined);fail('The previous video is unavailable. Upload it again to restart.')}})
    return ()=>{closed=true}
  },[session?.asset,asset])
  function navigate(view:View){if(phase)return;store(s=>s&&{...s,view})}
  function updateJob(j:Job){
    setJob(j)
    if(j.status==='complete'&&j.asset&&(job||!session?.job||session.view==='simulation'&&!session.revised))navigate('compare')
  }
  useEffect(()=>{
    if(phase||!session?.job||job?.status==='complete'||job?.status==='failed')return
    let closed=false,timer=0
    const url='/api/edits/'+encodeURIComponent(session.job)
    const poll=async()=>{
      try{
        const j=await request<Job>(url)
        if(!closed)updateJob(j)
      }catch(e){
        if(closed)return
        fail('Unable to read the edit status. Retrying. '+errorText(e))
        timer=window.setTimeout(poll,5000)
      }
    }
    timer=window.setTimeout(poll,!job?0:job.provider==='local'?850:3200)
    return ()=>{closed=true;clearTimeout(timer)}
  },[session?.job,job,phase])
  function reset(){switchProject()}
  const apply:SearchControls["apply"]=async(mode,ids)=>{
    if(!asset||busy||editing)return false
    fail('');setBusy(true);search(true)
    try{
      const updated=await request<Asset>('/api/assets/'+asset.id+'/references',{mode,consent:mode==='refresh',ids})
      setFeedback(undefined);setJob(undefined);setAsset(updated);store(session?.original?openSession(updated):{...session,asset:updated.id,view:'analysis'})
      return true
    }catch(err){fail(errorText(err));return false}
    finally{setBusy(false);search(false)}
  }
  async function start(population:number,seed:number,revision=false){
    if(!asset||!session||busy)return
    if(!revision&&session.original){navigate('simulation');return}
    fail('');setBusy(true)
    try{
      const {id}=await request<{id:string}>('/api/simulations',{population,seed,asset_id:revision?job?.asset?.id:asset.id})
      store(revision?{...session,revised:id}:{...session,original:id,view:'simulation'})
    }catch(e){fail(errorText(e))}
    finally{setBusy(false)}
  }
  async function edit(provider:Provider,start?:number){
    if(!original?.result||busy||!session||provider==='devin'&&!consent)return
    fail('');setBusy(true);showConsent(false)
    try{
      const j=await request<Job>('/api/edits',{simulation_id:original.id,provider,start,consent:provider==='devin'})
      if(session.job&&job?.asset){
        setFeedback(undefined)
        store({...session,job:j.id,view:'simulation',revised:undefined,project:crypto.randomUUID()})
      }else store({...session,job:j.id})
      updateJob(j)
    }catch(e){fail(errorText(e))}
    finally{setBusy(false)}
  }
  async function prepareAudience(){
    if(!asset||!session||busy||editing)return
    if(asset.reference_only){showBring(true);return}
    if(session.original&&original?.result){showAudience(true);return}
    setBusy(true);showPhase('Testing original…');fail('')
    try{
      const sid=session.original||(await request<{id:string}>('/api/simulations',{asset_id:asset.id,population:10000,seed:42})).id
      store({...session,original:sid})
      showAudience(true)
    }catch(e){fail(errorText(e))}
    finally{setBusy(false);showPhase('')}
  }
  async function renderSequence(segments:Clip[],aim?:Aim){
    if(busy||editing||!session||!asset||asset.reference_only)return
    setBusy(true);fail('')
    let saved=session
    try{
      showPhase('Testing original…')
      const sid=session.original||(await request<{id:string}>('/api/simulations',{asset_id:asset.id,population:10000,seed:42})).id
      saved={...session,original:sid}
      store(saved)
      async function wait<T extends {status:string,detail?:string}>(path:string){
        for(let i=0;i<420;i++){
          const data=await request<T>(path)
          if(path.startsWith('/api/edits/'))setJob(data as unknown as Job)
          if(data.status==='complete')return data
          if(data.status==='failed')throw Error(data.detail||'The test failed. The original is intact.')
          await new Promise(r=>setTimeout(r,aim?1800:500))
        }
        throw Error('Still processing. Reopen the project to check progress.')
      }
      const base=await wait<{status:string,population:number,seed:number}>('/api/simulations/'+sid)
      showPhase(aim?'Devin is editing…':'Rendering timeline…')
      const j=aim?await request<Job>('/api/edits',{simulation_id:sid,provider:'devin',consent:true,...aim}):
        await request<Job>('/api/timeline',{simulation_id:sid,segments})
      saved={...saved,project:session.job?crypto.randomUUID():session.project,view:'editor',job:j.id,revised:undefined}
      setFeedback(undefined);setJob(j);store(saved)
      const done=await wait<Job>('/api/edits/'+j.id)
      setJob(done)
      if(!done.asset)throw Error('The render is missing its video.')
      showPhase('Testing revision…')
      saved={...saved,view:'compare'}
      const b=await request<{id:string}>('/api/simulations',{asset_id:done.asset.id,population:base.population,seed:base.seed})
      store({...saved,revised:b.id})
    }catch(e){store(saved);fail(errorText(e))}
    finally{showPhase('');setBusy(false)}
  }
  const editing=!!session?.job&&(!job||job.status==='running'||job.status==='queued')
  const waiting=<main className="center"><LoaderCircle className="spin"/>Loading workspace…</main>
  const originalView=view==='simulation'||view==='revision'
  function trial(){showProjects(false);switchProject();location.hash='trial';window.dispatchEvent(new Event('start-trial'))}
  const content=!session?<Studio initial={source} status={status} progress={progress} open={(a,original,editor)=>{
      setSource(undefined);setAsset(a);setJob(undefined);store({...openSession(a),original,view:editor?'editor':original?'simulation':'analysis'})
      if(location.hash)history.replaceState(null,'',location.pathname)
    }} fail={fail}/>:
    !asset?waiting:
    view==='editor'?<Cutroom key={asset.id} asset={asset} devin={prepareAudience} connected={!!status?.devin} initial={targetCuts} clearInitial={()=>setTargetCuts(undefined)}
      detail={job?.provider==='devin'?job.detail:undefined} link={job?.provider==='devin'?job.session_url??undefined:undefined} busy={busy||editing} phase={phase||(editing?'Rendering…':'')} render={renderSequence}
      simulate={()=>start(10000,42)} hasRun={!!session.original} upload={()=>intake.current?.click()}/>: 
    view==='analysis'&&asset.source_post?<Reference editor={()=>navigate('editor')} asset={asset} start={start} resume={!!session.original} busy={busy} status={status} create={()=>intake.current?.click()}/>:
    view==='analysis'?<Analysis editor={()=>navigate('editor')} asset={asset} start={start} running={busy} controls={{status,searching,locked:busy||editing,existing:!!session.original,apply}}/>:
    view==='simulation'&&original?<Simulation key={original.id} asset={asset} run={original} source={()=>navigate('analysis')} reconnect={reconnect} job={job} status={status} edit={edit}
      busy={busy||editing} attach={attach} compare={()=>navigate('compare')} consent={()=>showConsent(true)}/>:
    view==='revision'&&revised&&job?.asset?<Simulation key="revision" revision asset={job.asset} run={revised} reconnect={reopen} job={job} status={status} edit={edit}
      busy={busy} compare={()=>navigate('compare')} consent={()=>showConsent(true)}/>:
    view==='compare'&&job?.asset&&original?.result?<Compare key={job.id} attach={attach} feedback={feedback} hasOriane={!!status?.oriane} original={asset} job={job} result={original.result} revised={revised}
      start={()=>start(original.result!.population,original.result!.seed,true)} pending={busy} inspect={()=>navigate('revision')} fail={fail}/>:
    original?.error?<main className="center">{original.error}<button className="primary" onClick={reconnect}>Reconnect</button></main>:waiting
  return <>
    <header className={!session?'landing':''}>
      <button className="identity" aria-label="Virality Labs home" disabled={busy||editing} onClick={()=>session?reset():window.scrollTo({top:0,behavior:'smooth'})}><img src="/mark.svg" alt=""/>VIRALITY LABS</button>
      {!session&&<div className="main-links"><a href="#product">Product</a><button onClick={()=>landingAction('discovery')}>Discover</button><a href="#workflow">Live demo</a><a href="#use-cases">Use cases</a><a href="/science" target="_blank" rel="noopener">Science</a><a href="#pricing">Pricing</a></div>}
      {asset&&<div className="filename" title={asset.name}>{asset.name}</div>}
      {session&&<nav aria-label="Project workflow">
        <button disabled={!!phase} className={view==='analysis'?'active':''} onClick={()=>navigate('analysis')}><span className="step">1</span>Analysis</button>
        <button className={originalView?'active':''} disabled={!!phase||!session.original||searching} onClick={()=>navigate('simulation')}><span className="step">2</span>Simulation</button>
        <button data-testid="open-editor" disabled={!!phase||searching} className={view==='editor'?'active':''} onClick={()=>navigate('editor')}><span className="step">3</span>Edit</button>
        {!asset?.reference_only&&<button className={view==='compare'?'active':''} disabled={!job?.asset||searching} onClick={()=>navigate('compare')}><span className="step">4</span>Compare</button>}
      </nav>}
      <div className="right">
        {!session&&<FeedbackInput fail={fail} open={({asset,original,job,revised},notes)=>{
          setFeedback(notes);store(reviewSession({asset,original,job,revised,view:'compare'}))
        }}/>}
        {view==='revision'&&<button className="ghost" onClick={()=>navigate('compare')}><ChevronLeft size={14}/>Comparison</button>}
        <a className="ghost science-link" aria-label="Science" title="Science and methods" href="/science" target="_blank" rel="noopener"><FlaskConical size={16}/><span>Science</span></a>
        <button className="ghost" aria-label="Research Lab" title="Research Lab" data-testid="research" onClick={()=>showResearch(true)}><BookOpen size={16}/><span>Research Lab</span></button>
        <button className="ghost" aria-label="Boards" title="Reference boards" onClick={()=>showBoards(true)}><Bookmark size={16}/><span>Boards</span></button>
        <button className={session?'ghost':'secondary project-trigger'} aria-label="Workspace" data-testid="projects" title="Workspace" disabled={busy} onClick={()=>showProjects(true)}><FolderOpen size={16}/><span>Workspace</span></button>
        {!session&&<button className="icon menu-toggle" aria-label="Open menu" onClick={()=>showMenu(true)}><MenuIcon size={22}/></button>}
        {session&&<button className="secondary new" aria-label="New video" disabled={busy} onClick={()=>showConfirm(true)}><Plus size={15}/><span>New video</span></button>}
      </div>
    </header>
    {asset?.source_post&&<input hidden type="file" data-testid="draft-picker" accept=".mov,.mp4,video/mp4,video/quicktime" ref={intake} onChange={e=>{
      const file=e.target.files?.[0],post=asset.source_post
      e.target.value=''
      if(!file||!post)return
      if(!/\.(mp4|mov)$/i.test(file.name)||file.size>100*1024*1024)return fail('Choose an MP4 or MOV up to 100 MB.')
      switchProject()
      setSource({file,post})
    }}/>}
    {content}
    {audience&&session?.original&&asset&&(original?.result?<AudienceEdit status={status} simulation={session.original} result={original.result} asset={asset}
      close={()=>showAudience(false)} local={clips=>{showAudience(false);setTargetCuts(clips)}}
      send={aim=>{showAudience(false);void renderSequence([],aim)}}/>:
      <Dialog title="Test the original" close={()=>showAudience(false)}>
        {original?.error?<p role="alert">{original.error}<button onClick={reconnect}>Reconnect</button></p>:<p className="line"><LoaderCircle size={15} className="spin"/>Building the audience · {original?.ticks.length??0} / 24 steps</p>}
      </Dialog>)}
    {bring&&<Dialog title="Edit your video with Devin" close={()=>showBring(false)}>
      <p>TikTok provides a player. Devin needs a source file you have permission to edit. Your Oriane creative brief stays linked when you upload.</p>
      <p>Choose a viewing style and goal in Edit. We screen different openings locally. You approve the precise cut before the video leaves this machine.</p>
      <div className="buttons">
        <button className="primary" onClick={()=>{showBring(false);intake.current?.click()}}>Upload footage</button>
        <button className="secondary" onClick={()=>{showBring(false);switchProject();location.hash='film';window.dispatchEvent(new Event('start-trial'))}}>Try our launch film</button>
      </div>
    </Dialog>}
    {!session&&menu&&<Menu close={()=>showMenu(false)} projects={()=>showProjects(true)} boards={()=>showBoards(true)}
        research={()=>showResearch(true)} atlas={()=>showAtlas(true)} showcase={trial}
        upload={()=>landingAction('picker')} sample={()=>landingAction('discovery')}/>}
    {atlas&&<Atlas close={()=>showAtlas(false)}/>}
    {attaching&&<div role="status" className="toast"><LoaderCircle size={16} className="spin"/>Analyzing cut B locally with the original references…</div>}
    {projects&&<Projects close={()=>{showProjects(false);if(location.hash)history.replaceState(null,'',location.pathname)}} current={session} resume={s=>switchProject(s)}
      create={reset} boards={()=>{showProjects(false);showBoards(true)}} showcase={trial} progress={progress}/>}
    {boards&&<Boards close={()=>showBoards(false)}/>}
    {research&&<Research close={()=>showResearch(false)}/>}
    {consent&&asset&&original&&<PlanReview asset={asset} simulation={original.id} status={status} close={()=>showConsent(false)} send={()=>edit('devin')}/>}
    {confirm&&<Dialog title="Start a new video?" close={()=>showConfirm(false)}>
      <p>This closes the current workspace and leaves the original file intact. {editing?'Your edit is still running.':''}</p>
      <div className="buttons"><button className="secondary" onClick={()=>showConfirm(false)}>Cancel</button><button className="primary" disabled={editing} onClick={reset}>New video</button></div>
      {editing&&<p>Wait for the edit to finish so you can retrieve it here.</p>}
    </Dialog>}
    {error&&<div role="alert" className="toast">{error}<button className="icon" aria-label="Dismiss error" onClick={()=>fail('')}><X size={16}/></button></div>}
  </>
}
createRoot(document.getElementById('root')!).render(<App/>)
