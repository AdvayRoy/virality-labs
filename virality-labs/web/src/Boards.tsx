import {ArrowUpRight, Bookmark, BookmarkCheck, ChevronDown, Download, FolderPlus, LockKeyhole, Pencil, Plus, Trash2, X} from 'lucide-react'
import {useEffect, useRef, useState, useSyncExternalStore, type ReactNode} from 'react'
import {createPortal} from 'react-dom'
import {n, pct, type Reference} from './api'
import './boards.css'

const key = 'virality.boards.v1'
const stages = ['Idea', 'In test', 'Tested', 'Retired'] as const
type Stage = typeof stages[number]
type Board = {id:string, name:string, hypothesis:string, direction:string, test:string, items:Item[]}
type Item = ReturnType<typeof snapshot> & {note:string, stage:Stage}

// Retain only public, durable links. Drop tracking parameters, signed assets
// and provider URLs that point anywhere other than a report or schema.
function link(value?:string, source=false){
  try {
    const u = new URL(value || '')
    if(u.protocol !== 'https:' || u.username || u.password || u.port) return ''
    const host = u.hostname.replace(/^www\./,'')
    if(source){
      if(!((host==='oriane.xyz' && u.pathname.startsWith('/reports/')) ||
            (host==='connect.oriane.xyz' && u.pathname==='/rest/docs'))) return ''
    } else if(!['tiktok.com','instagram.com','youtube.com','youtu.be','x.com','twitter.com'].includes(host)) return ''
    const video = host==='youtube.com' && u.pathname==='/watch' && u.searchParams.get('v')
    return u.origin + u.pathname + (video ? '?v='+encodeURIComponent(video) : '')
  } catch {return ''}
}
const short = (s?:string) => (s||'').replace(/https?:\/\/\S+/gi,'').replace(/\s+/g,' ').trim().slice(0,220)
const valid = (v?:number|null) => typeof v==='number' && Number.isFinite(v) && v>=0 ? v : null
function snapshot(r:Reference){
  const line = r.transcript_chunks?.find(c=>c.start>=0 && c.start<=3 && short(c.text))
  const frame = r.ocr_frames?.find(f=>f.time>=0 && f.time<=3 && short(f.text))
  const cue = line ? 'Speech · '+line.start.toFixed(1)+'s · '+short(line.text) :
    frame ? 'On screen · '+frame.time.toFixed(1)+'s · '+short(frame.text) : ''
  return {
    id:r.id, platform:r.platform||'', creator:r.creator||'', caption:short(r.caption), cue,
    url:link(r.url), source:link(r.source,true), published:r.published_at?.slice(0,10)||'',
    pinned:new Date().toISOString().slice(0,10), topic:short(r.topic), eligible:r.matched_topic!==false,
    views:valid(r.views), duration:valid(r.duration), likes:valid(r.likes), shares:valid(r.shares),
    er:valid(r.engagement_rate), basis:r.engagement_basis||'', rounded:!!r.rounded_counts
  }
}
const same = (i:Item,r:Reference) => i.platform===r.platform && (i.id===r.id || (!!i.url && i.url===link(r.url)))
const platform = (s:string) => ({instagram:'Instagram',tiktok:'TikTok',youtube:'YouTube'}[s]||s)
const title = (i:Item) => i.creator || platform(i.platform) || 'Post'
const sourceLabel = (i:Item) => !i.source ? 'Source unavailable' : i.source.includes('/reports/') ? 'Oriane report' : 'Oriane API'
const formatRate=(v:number)=>v>0&&v<0.01?'<0.01':v.toFixed(2)
const metric = (i:Item) => [
  i.views!=null && (i.rounded?'≈':'')+n(i.views)+' views',
  i.likes!=null && (i.rounded?'≈':'')+n(i.likes)+' likes',
  i.shares!=null && (i.rounded?'≈':'')+n(i.shares)+' shares',
  i.er!=null && pct(i.er,2)+(i.basis==='interactions_per_view'?' interactions / view':' reported engagement')
].filter(Boolean).join('  ·  ')
const meta = (i:Item) => [platform(i.platform), i.published, i.duration!=null?i.duration+'s':'', sourceLabel(i),
  !i.eligible?'Context only':''].filter(Boolean).join(' · ')
function create(name:string):Board{
  return {id:crypto.getRandomValues(new Uint32Array(4)).join('-'),name:name.trim(),hypothesis:'',direction:'',test:'',items:[]}
}

// Share one snapshot across the picker and the library. Keep unsaved work
// in memory on quota errors and surface that state instead of claiming a save.
type Library = {boards:Board[],warning:string}
function read():Library{
  try {
    const parsed = JSON.parse(localStorage.getItem(key) || '[]')
    if(!Array.isArray(parsed)||!parsed.every((b:Board)=>b &&
      [b.id,b.name,b.hypothesis,b.direction,b.test].every(s=>typeof s==='string') &&
      Array.isArray(b.items) && b.items.every(i=>i && stages.includes(i.stage) &&
        [i.id,i.platform,i.creator,i.caption,i.cue,i.url,i.source,i.topic,i.note,i.basis,i.published,i.pinned]
          .every(s=>typeof s==='string') &&
        [i.views,i.duration,i.likes,i.shares,i.er].every(m=>valid(m)===m) &&
        typeof i.rounded==='boolean' && typeof i.eligible==='boolean'
      )))throw new Error()
    return {boards:parsed,warning:''}
  }catch{return {boards:[],warning:'Saved boards unavailable. Changes will only last in this tab.'}}
}
let library = read()
const listeners = new Set<()=>void>()
function emit(){listeners.forEach(fn=>fn())}
window.addEventListener('storage', e=>{
  if((e.key===key||e.key===null) && !library.warning){library=read();emit()}
})
function persist(boards:Board[]){
  let warning=library.warning
  if(!warning || warning.startsWith('Storage full')){
    try{localStorage.setItem(key,JSON.stringify(boards));warning=''}
    catch{warning='Storage full or blocked. Recent changes are only in this tab. Export before leaving.'}
  }
  library={boards,warning}
  emit()
}
const subscribe=(f:()=>void)=>{listeners.add(f);return ()=>{listeners.delete(f)}}
const useBoards=()=>useSyncExternalStore(subscribe,()=>library)
const hasName=(boards:Board[],name:string,except?:string)=>boards.some(b=>b.id!==except && b.name.toLowerCase()===name.trim().toLowerCase())

function Modal({label,close,children,small=false,action}:{label:string,close:()=>void,children:ReactNode,small?:boolean,action?:ReactNode}){
  const ref=useRef<HTMLDialogElement>(null)
  useEffect(()=>{
    const parent=document.activeElement
    const d=ref.current!
    d.showModal()
    return ()=>{d.close();if(parent instanceof HTMLElement && parent.isConnected)parent.focus({preventScroll:true})}
  },[])
  return createPortal(<dialog ref={ref} aria-label={label} className={'vb'+(small?' vb-small':'')} onCancel={event=>{event.stopPropagation();close()}} onKeyDown={event=>event.stopPropagation()}
    onClick={event=>{event.stopPropagation();if(event.target===event.currentTarget)close()}}>
    <div className="vb-body" spellCheck={false}>
      <div className="vb-top">
        <Bookmark size={17}/><h2>{label}</h2>{action}
        <button className="icon" aria-label="Close boards" onClick={close}><X/></button>
      </div>
      {children}
    </div>
  </dialog>,document.body)
}

function Picker({r,close}:{r:Reference,close:()=>void}){
  const {boards,warning}=useBoards()
  const [id,select]=useState(()=>boards.find(b=>!b.items.some(i=>same(i,r)))?.id||'')
  const [name,setName]=useState(''),[note,write]=useState('')
  const board=boards.find(b=>b.id===id)
  const duplicate=hasName(boards,name)
  const disabled=board?board.items.some(i=>same(i,r)):!name.trim()||duplicate
  function save(){
    if(disabled)return
    const target=board||create(name)
    const updated={...target,items:[{...snapshot(r),stage:'Idea' as Stage,note},...target.items]}
    persist([updated,...boards.filter(b=>b.id!==target.id)])
    close()
  }
  return <Modal label="Save to board" small close={close}>
    <form autoComplete="off" className="vb-contents" onSubmit={e=>{e.preventDefault();e.stopPropagation();save()}}>
      <div><strong>{r.creator||platform(r.platform)}</strong><p dir="auto">{short(r.caption)||r.topic}</p>
        {boards.some(b=>b.items.some(i=>same(i,r)))&&
          <div className="note">Saved in {boards.filter(b=>b.items.some(i=>same(i,r))).map(b=>b.name).join(', ')}</div>}
      </div>
      {!!boards.length&&<label>Client board
        <span className="select"><select value={board?.id||''} onChange={e=>select(e.target.value)}>
          {boards.map(b=>{
            const saved=b.items.some(i=>same(i,r))
            return <option key={b.id} disabled={saved} value={b.id}>{b.name}{saved?' · Saved':''}</option>
          })}
          <option value="">+ New board</option>
        </select><ChevronDown size={15}/></span>
      </label>}
      {!board&&<label>New board name<input autoFocus maxLength={70} placeholder="Client or campaign" value={name} onChange={e=>setName(e.target.value)}/>
        {duplicate&&<p role="alert">A board already has that name.</p>}</label>}
      <label>Hook note <small>Optional</small>
        <textarea rows={2} maxLength={1200} placeholder="What would you test in the opening?" value={note} onChange={e=>write(e.target.value)}/>
      </label>
      <div className="note">{warning||'Only this browser stores the post details and your notes.'}</div>
      <button className="primary" type="submit" disabled={disabled}><Bookmark size={15}/>{board?'Save post':'Create board and save'}</button>
    </form>
  </Modal>
}

export function Pin({reference:r,compact=false}:{reference:Reference,compact?:boolean}){
  const {boards,warning}=useBoards()
  const [open,show]=useState(false)
  const names=boards.filter(b=>b.items.some(i=>same(i,r))).map(b=>b.name)
  const saved=names.length>0
  const label=saved?'Saved in '+names.join(', ')+'. Save to another board':'Save to board'
  return <>
    <button type="button" className={'vb-pin'+(saved?' vb-saved':'')} aria-label={label} title={warning||label}
      onClick={e=>{e.stopPropagation();show(true)}}>
      {saved?<BookmarkCheck size={15}/>:<Bookmark size={15}/>}
      {!compact&&(saved?warning?'In tab':'Saved':'Save')}
    </button>
    {open&&<Picker r={r} close={()=>show(false)}/>}
  </>
}

function median(values:number[]){
  const a=[...values].sort((x,y)=>x-y),k=Math.floor(a.length/2)
  return a.length%2?a[k]:(a[k-1]+a[k])/2
}
// The board is a selected set. Keep platforms, reports, topics, and
// precision separate and count only observed denominators for each rate.
function comparisons(items:Item[]){
  const groups=new Map<string,Item[]>()
  for(const i of items){
    if(!i.eligible || !i.platform || !i.source || !i.views) continue
    const k=JSON.stringify([i.platform,i.source,i.topic,i.rounded])
    if(!groups.has(k))groups.set(k,[])
    groups.get(k)!.push(i)
  }
  return [...groups.values()].filter(g=>g.length>=2).map(g=>{
    const first=g[0]
    const shares=g.flatMap(i=>i.shares==null?[]:[1000*i.shares/i.views!])
    const likes=g.flatMap(i=>i.likes==null?[]:[1000*i.likes/i.views!])
    const rates=g.flatMap(i=>i.er!=null&&i.basis==='interactions_per_view'?[i.er]:[])
    const values=[
      (first.rounded?'≈':'')+n(median(g.map(i=>i.views!)))+' views',
      shares.length>=2&&formatRate(median(shares))+' shares / 1k ('+shares.length+')',
      likes.length>=2&&formatRate(median(likes))+' likes / 1k ('+likes.length+')',
      rates.length>=2&&pct(median(rates),2)+' interactions / view ('+rates.length+')'
    ].filter(Boolean).join(' · ')
    return {label:[platform(first.platform),sourceLabel(first),first.topic,g.length+' posts'].filter(Boolean).join(' · '),values}
  })
}

const comparisonNote='Medians for saved posts with views, grouped by platform, Oriane source, topic and rounding. Context-only posts excluded. Rates show available post counts. This selection cannot predict results.'

// RTF supports editable text, paragraph styles and links offline. Treat all
// text as data, including captions and user notes. No embeds or remote assets.
function escapeRtf(s:string){
  return s.replace(/\r\n?/g,'\n').replace(/[\\{}\n\u0000-\u001f\u007f-\uffff]/g,c=>{
    if(c==='\n')return '\\line '
    const code=c.charCodeAt(0)
    if(code<32)return ' '
    if(code<127)return '\\'+c
    return '\\u'+(code>32767?code-65536:code)+'?'
  })
}
function download(board:Board){
  const rows=['{\\rtf1\\ansi\\deff0\\uc1{\\fonttbl{\\f0 Arial;}}{\\colortbl;\\red22\\green26\\blue33;\\red181\\green57\\blue23;\\red82\\green90\\blue100;}\\margl1200\\margr1200\\margt1080\\margb1080']
  function p(text:string,style=''){
    if(text.trim())rows.push('{\\pard\\f0\\cf1\\fs22\\sa120'+style+' '+escapeRtf(text)+'\\par}')
  }
  const h=(s:string)=>p(s,'\\keepn\\sb240\\fs26\\b')
  const sub=(s:string)=>p(s,'\\fs19\\cf3')
  function url(s:string,source=false){
    const target=link(s,source)
    if(!target)return
    const dest=escapeRtf(target.replace(/"/g,'%22'))
    rows.push('{\\pard\\sa100\\fs19{\\field{\\*\\fldinst HYPERLINK "'+dest+'"}{\\fldrslt{\\ul\\cf2 '+dest+'}}}\\par}')
  }
  p('VIRALITY LABS   /   EDITOR BRIEF     •     '+new Date().toISOString().slice(0,10),'\\cf2\\fs18\\b')
  p(board.name,'\\fs46\\b')
  h('Creative hypothesis');p(board.hypothesis||'[What change would you test and why?]')
  h('Edit direction');p(board.direction||'[Specify the opening, sequence and deliverables.]')
  h('Test plan');p(board.test||'[Set the comparison, audience and metric.]')
  const stats=comparisons(board.items)
  if(stats.length){
    h('Saved post medians')
    for(const g of stats){p(g.label,'\\b\\keepn');p(g.values)}
    sub(comparisonNote)
  }
  if(board.items.length){
    h('Reference posts')
    sub('Oriane snapshots. Dates beside posts indicate publication when known. Speech and screen excerpts use automatic recognition. Verify each original before editing.')
  }
  board.items.forEach((i,j)=>{
    h((j+1)+'. '+title(i)+'   /   '+i.stage)
    sub(meta(i)+' · Saved '+i.pinned+' UTC')
    p(i.note,'\\b')
    if(i.cue)p(i.cue)
    if(i.caption)p('Caption excerpt · '+i.caption)
    p(metric(i))
    url(i.url)
    if(i.source.includes('/reports/'))url(i.source,true)
    sub('Oriane ID · '+i.id)
  })
  rows.push('}')
  const a=document.createElement('a')
  a.href=URL.createObjectURL(new Blob([rows.join('\n')],{type:'application/rtf'}))
  a.download=(board.name.replace(/[^\p{L}\p{N}_-]+/gu,'-')||'board')+'-brief.rtf'
  a.click()
  setTimeout(()=>URL.revokeObjectURL(a.href),30000)
}

type Manage = 'create'|'rename'|'delete'
function BoardForm({mode,board,finish}:{mode:Manage,board?:Board,finish:(id?:string)=>void}){
  const {boards}=useBoards()
  const [name,setName]=useState(mode==='rename'?board!.name:'')
  const duplicate=hasName(boards,name,mode==='rename'?board?.id:undefined)
  const remove=mode==='delete'
  const action=remove?'Delete board':mode==='rename'?'Rename board':'Create board'
  function submit(){
    if(remove){
      const next=boards.filter(b=>b.id!==board?.id)
      persist(next);finish(next[0]?.id)
    }else if(name.trim()&&!duplicate){
      const updated=mode==='rename'?{...board!,name:name.trim()}:create(name)
      persist([updated,...boards.filter(b=>b.id!==updated.id)])
      finish(updated.id)
    }
  }
  return <Modal small label={action} close={()=>finish()}>
    <form autoComplete="off" className="vb-contents" onSubmit={e=>{e.preventDefault();submit()}}>
      {remove?<p>Delete <strong>{board!.name}</strong> and its {board!.items.length} saved posts, notes and brief from this browser? Other boards will stay intact.</p>:
        <label>Board name<input maxLength={70} autoFocus placeholder="Client or campaign" value={name} onChange={e=>setName(e.target.value)}/>
          {duplicate&&<p role="alert">A board already has that name.</p>}</label>}
      <div className="vb-actions"><button type="button" className="ghost" onClick={()=>finish()}>Cancel</button>
        <button className="primary" type="submit" disabled={!remove&&(!name.trim()||duplicate)}>{action}</button>
      </div>
    </form>
  </Modal>
}

function SavedPost({item:i,index,change,remove}:{item:Item,index:number,change:(patch:Partial<Item>)=>void,remove:()=>void}){
  const [asking,ask]=useState(false)
  const url=link(i.url)
  return <article className="vb-post">
    <div className="vb-byline">
      <small>{String(index+1).padStart(2,'0')}</small>
      {url?<a target="_blank" rel="noreferrer noopener" href={url}>{title(i)} <ArrowUpRight size={14}/></a>:<strong>{title(i)}</strong>}
      <label className="select"><select aria-label={'Hook status for '+title(i)} value={i.stage} onChange={e=>change({stage:e.target.value as Stage})}>
        {stages.map(s=><option key={s}>{s}</option>)}
      </select><ChevronDown size={13}/></label>
      <button className="icon" aria-label={'Remove '+title(i)} onClick={()=>ask(true)}><X/></button>
    </div>
    {asking&&<div className="vb-confirm">Remove this post and note?
      <button className="ghost" onClick={()=>ask(false)}>Keep</button>
      <button className="secondary" onClick={remove}>Remove</button>
    </div>}
    <div className="note">{meta(i)}</div>
    {i.cue&&<p className="vb-cue" dir="auto">{i.cue}</p>}
    {i.caption&&<p dir="auto">{i.caption}</p>}
    <div className="vb-metrics">{metric(i)}</div>
    {i.views!=null&&i.views>0&&i.shares!=null&&<small>{formatRate(1000*i.shares/i.views)} shares per 1k views</small>}
    <label>Hook note<textarea rows={2} maxLength={1200} value={i.note} placeholder="What happened in the first seconds? What did you learn?"
      onChange={e=>change({note:e.target.value})}/></label>
  </article>
}

function BoardView({board:b,update}:{board:Board,update:(patch:Partial<Board>)=>void}){
  const groups=comparisons(b.items)
  const tested=b.items.filter(i=>i.stage==='Tested').length
  const editor=useRef<HTMLTextAreaElement>(null)
  return <div className="vb-columns">
    <div className="vb-list">
      <div className="vb-head">
        <h3>Saved posts</h3><small>{b.items.length} saved · {tested} tested</small>
        <button className="vb-jump" onClick={()=>editor.current?.focus()}>Edit brief<ChevronDown size={13}/></button>
      </div>
      {b.items.length>0?<div className="note">Saved snapshots stay fixed. Verify automatic excerpts against the original.</div>:
        <div className="vb-empty">
          <Bookmark size={25}/><h3>Collect a reference</h3>
          <p>Open an Oriane post, choose Save and select this board. Keep notes on each hook and track what you test.</p>
        </div>}
      {b.items.map((i,j)=><SavedPost key={i.id} item={i} index={j}
        change={patch=>update({items:b.items.map(a=>a===i?{...a,...patch}:a)})}
        remove={()=>update({items:b.items.filter(a=>a!==i)})}/>)}
    </div>
    <div className="vb-editor">
      {!!b.items.length&&<div className="vb-stats">
        <div className="vb-head"><h3>Board medians</h3></div>
        {groups.map((g,k)=><div className="vb-group" key={k}><div>{g.label}</div><strong>{g.values}</strong></div>)}
        <div className="note">{groups.length?comparisonNote:'Save two posts with views from the same platform, Oriane source and topic to compare. Context-only posts stay separate.'}</div>
      </div>}
      <div className="vb-head"><h3>Editor brief</h3><small>Editable RTF</small></div>
      <label>Creative hypothesis<textarea ref={editor} rows={3} maxLength={2000} placeholder="What change could affect the audience and why?" value={b.hypothesis} onChange={e=>update({hypothesis:e.target.value})}/></label>
      <label>Edit direction<textarea rows={3} maxLength={2000} placeholder="Opening shot, sequence and versions to deliver" value={b.direction} onChange={e=>update({direction:e.target.value})}/></label>
      <label>Test plan<textarea rows={2} maxLength={2000} placeholder="Control cut, audience and success metric" value={b.test} onChange={e=>update({test:e.target.value})}/></label>
      <p className="note">The export includes your brief, notes, original links and available evidence. Review before sharing.</p>
    </div>
  </div>
}

export function Boards({close}:{close:()=>void}){
  const {boards,warning}=useBoards()
  const [id,select]=useState(boards[0]?.id)
  const [manage,open]=useState<Manage>()
  const board=boards.find(b=>b.id===id)||boards[0]
  useEffect(()=>{if(board?.id!==id){select(board?.id);open(undefined)}},[board?.id,id])
  const exportable=board&&(board.items.length||board.hypothesis.trim()||board.direction.trim()||board.test.trim())
  return <Modal label="Client boards" close={close} action={board&&
    <button className="primary" disabled={!exportable} onClick={()=>download(board)}><Download size={15}/>Export brief</button>}>
    <div className="vb-nav">
      {board&&<>
        <label className="select"><select aria-label="Current board" value={board.id} onChange={e=>select(e.target.value)}>
          {boards.map(b=><option value={b.id} key={b.id}>{b.name}</option>)}
        </select><ChevronDown size={16}/></label>
        <button className="icon" aria-label="Rename board" title="Rename board" onClick={()=>open('rename')}><Pencil/></button>
        <button className="icon" aria-label="Delete board" title="Delete board" onClick={()=>open('delete')}><Trash2/></button>
        <button className="secondary" onClick={()=>open('create')}><Plus size={16}/>New board</button>
      </>}
      <span className="note">{warning?<span role="alert">{warning}</span>:<><LockKeyhole size={13}/>Saved in this browser only</>}</span>
    </div>
    {board?<BoardView board={board} key={board.id} update={patch=>persist(boards.map(b=>b===board?{...b,...patch}:b))}/>:
      <div className="vb-empty vb-first"><FolderPlus size={30}/><h3>Build a client swipe file</h3>
        <p>Save Oriane posts, compare like-for-like results and turn your hook notes into an editable brief.</p>
        <button className="primary" onClick={()=>open('create')}><Plus size={16}/>New board</button>
      </div>}
    {manage&&(manage==='create'||board)&&<BoardForm mode={manage} board={board} finish={next=>{if(next)select(next);open(undefined)}}/>}
  </Modal>
}
