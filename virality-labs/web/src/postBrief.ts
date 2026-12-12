import {n,pct,type Reference} from './api'

export type Baseline={
  topic:string,n:number,creators:number,lower:number|null,upper:number|null,
  quartiles:number[],median_views:number,scope:'duration'|'topic',observed_rate:number|null,delta_pp:number|null,
  empirical_rank?:{below:number,tied:number,above:number,percentile:number}|null
}
export type Post={
  status:'live'|'saved',record:Reference,embed_url:string,retrieved_at:string,
  credits_consumed:number,cached?:boolean,detail:string,baseline?:Baseline|null,trial_id:string,
  partial?:boolean,rank?:number,source?:string,trial_eligible?:boolean,trial_reason?:string
}

export function tiktok(raw:string,player=false) {
  try {
    const u=new URL(raw)
    if(u.protocol!=='https:'||u.port||u.username||u.password||!['www.tiktok.com','tiktok.com'].includes(u.hostname)) return
    const expected=player?/^\/player\/v1\/\d+\/?$/:/^\/@[^/]+\/video\/\d+\/?$/
    if(!expected.test(u.pathname)) return
    return u.origin+u.pathname
  } catch {return}
}
export function thumbnail(raw?:string|null) {
  if(!raw) return
  try {
    const u=new URL(raw)
    if(u.protocol==='https:'&&!u.username&&!u.password&&!u.port&&!u.search&&!u.hash&&
      ['social-catalog-static.oriane.xyz','oriane-contents.s3.us-east-1.amazonaws.com'].includes(u.hostname)) return u.href
  } catch {return}
}
export function date(raw?:string|null,time=false) {
  if(!raw || !Number.isFinite(Date.parse(raw))) return ''
  return new Date(raw).toLocaleString('en-GB',{
    timeZone:'UTC',day:'numeric',month:'short',year:'numeric',...(time?{hour:'2-digit',minute:'2-digit'}:{})
  })+(time?' UTC':'')
}
export const excerpt=(s:string,limit=96)=>{
  const clean=(s||'').replace(/https?:\/\/\S+/gi,'').replace(/\s+/g,' ').trim()
  return clean.length>limit ? clean.slice(0,limit).trimEnd()+'…' : clean
}
export const handle=(r:Reference)=>r.creator?'@'+r.creator.replace(/^@/,''):'TikTok post'
export const rate=(v:number)=>v>0&&v<.0001?'<0.01%':pct(v,2)
export function gap(b:Baseline) {
  if(b.delta_pp==null) return ''
  const d=Math.abs(b.delta_pp)
  return d===0?'At median':(d<0.01?'<0.01':d.toFixed(2))+' pp '+(b.delta_pp>0?'above':'below')
}
export function cohort(b:Baseline) {
  return n(b.n)+' '+b.topic.toLowerCase()+' posts · '+(b.scope==='duration'?b.lower+'–'+b.upper+'s':'All lengths')+' · Aug & Oct 2026'
}
export function position(b:Baseline) {
  const rank=b.empirical_rank
  if(!rank) return ''
  return n(rank.below)+' of '+n(b.n)+' past posts had a lower rate'+(rank.tied?' · '+n(rank.tied)+' tied':'')
}
export const stamp=(t:number)=>Number(t.toFixed(3))+'s'
export type Cue={at:number,end?:number,kind:'Speech'|'Screen text',text:string}
export const when=(cue:Cue)=>stamp(cue.at)+(cue.end!=null?'–'+stamp(cue.end):'')

// Oriane timestamps mark the start and end of a speech chunk. Do not infer
// individual word times or assume that an OCR token describes the product.
export function cues(r:Reference) {
  const list:Cue[]=[]
  for(const part of r.transcript_chunks??[]) {
    const line=excerpt(part.text).match(/^[^.!?。！？]+[.!?。！？]?/)?.[0]?.trim()
    if(line && Number.isFinite(part.start) && part.start>=0 && part.end>=part.start)
      list.push({at:part.start,end:part.end,kind:'Speech',text:line})
  }
  for(const frame of r.ocr_frames??[]) {
    const text=excerpt(frame.text,74)
    if(text && Number.isFinite(frame.time) && frame.time>=0)
      list.push({at:frame.time,kind:'Screen text',text})
  }
  return list.filter(c=>r.duration==null||c.at<=r.duration).sort((a,b)=>a.at-b.at)
}

export const fields=[
  ['line','Opening line'],
  ['a','A · First second'],
  ['b','B · First second'],
  ['both','Both cuts · 1–3 seconds']
] as const
export type Draft=Record<typeof fields[number][0],string>
export const measurement='Keep the rest of the edit, audio and duration identical. Randomly show each viewer one cut. Compare the share who reach three seconds without skipping.'

const productTerms=/\b(soda|cola|coffee|brew|sparkling|water|lemonade|drink|serum|sunscreen|spf|moisturi[sz]er|skincare|skin|cream)\b/i

// Keep the full evidence list available in the UI. For the client brief, prefer
// speech and on-screen product terms to isolated characters from the OCR.
export function excerpts(list:Cue[]) {
  const speech=list.filter(c=>c.kind==='Speech').slice(0,2)
  const screen=list.filter(c=>c.kind==='Screen text' && c.text.length>2)
  const matched=screen.filter(c=>productTerms.test(c.text))
  return [...speech,...(matched.length?matched:screen).slice(0,2)].sort((a,b)=>a.at-b.at)
}

type Shot={object:string,action:string,follow:string,question:string,line:string,title:string}
function shotFor(topic:string|undefined,caption:string):Shot {
  if(topic!=='Beverages' && topic!=='Skincare') return {
    object:'shot',action:'Start in motion on the first visible action in your own footage.',
    follow:'Continue the same shot until the result is visible. Keep all later cuts aligned.',
    question:'What happens next?',line:'I’m trying this one step at a time.',title:'Watch what happens next.'
  }
  const skin=topic==='Skincare'
  if(skin && /\bserum\b/i.test(caption)) return {
    object:'drop',action:'Show one drop of serum falling from a pipette onto a clear swatch card.',
    follow:'Stay on the same drop as it spreads across the card. Keep the background and lighting fixed.',
    question:'How does one drop spread?',line:'I’m looking at one drop up close.',title:'One drop, up close.'
  }
  if(skin) return {
    object:'swipe',action:'Show a single swipe of product across a clean swatch card.',
    follow:'Cut to the same close-up of the swatch under side lighting. Hold so the texture is visible.',
    question:'What does one swipe look like?',line:'I’m testing the texture in one swipe.',title:'One swipe. A closer look.'
  }
  if(/\b(soda|cola|sparkling)\b/i.test(caption)) return {
    object:'pour',action:'Start as soda hits the ice. Frame the rim and the first bubbles in close-up.',
    follow:'Continue the same pour. Hold on the bubbles around the ice before widening to the product.',
    question:'What happens when this hits ice?',line:'I’m checking the fizz up close.',title:'A closer look at the first pour.'
  }
  if(/\b(lemonade|lemon)\b/i.test(caption)) return {
    object:'squeeze',action:'Show the first drops from a lemon landing in a glass.',
    follow:'Stay on the same glass as the drops hit the surface. End with the product in frame.',
    question:'Can you spot the first drop?',line:'I’m starting with a squeeze of lemon.',title:'The first squeeze.'
  }
  return {
    object:'pour',action:'Open on a close-up of the first pour hitting the ice.',
    follow:'Use the same close-up of the glass filling. Let the drink settle before the wider product shot.',
    question:'What happens when this hits ice?',line:'I’m trying this over ice.',title:'Over ice, up close.'
  }
}

export function brief(r:Reference) {
  const moments=cues(r)
  const speech=moments.find(c=>c.kind==='Speech'&&c.at<=3)
  const screen=moments.find(c=>c.kind==='Screen text'&&c.at<=3&&c.text.length>2)
  const hook=speech??screen
  const caption=excerpt(r.caption)
  const text=hook?.text||caption
  const question=/[?？]/.test(text)
  const firstPerson=/^(?:i\b|we\b|my\b|our\b)/i.test(text)
  const origin=hook?hook.kind==='Speech'?'The speaker':'The on-screen text':caption?'The caption':''
  // These are original production prompts, not claims about the footage.
  const shot=shotFor(r.topic,r.caption||'')
  const cue=origin&&question?origin+' opens with a question. ':
    origin&&firstPerson?origin+' opens in the first person. ':''
  const reason=cue+'Try one line over two versions of the same '+shot.object+'. Freeze the first second in A and let it move in B.'
  const draft:Draft={
    line:question?shot.question:firstPerson?shot.line:shot.title,
    a:'Hold the first frame of B for one second. Keep the same crop, text and sound.',
    b:shot.action,both:shot.follow
  }
  return {moments,hook,caption,reason,draft}
}

const html=(s:string)=>s.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
  .replaceAll('"','&quot;').replaceAll("'","&#39;")
export function downloadBrief(post:Post,draft:Draft) {
  const {record:r,baseline:b}=post
  const {moments,hook,caption,reason}=brief(r)
  const url=tiktok(r.url)
  const rows=fields.map(([key,label])=>'<div class="row"><b>'+html(label)+'</b><div dir="auto">'+html(draft[key])+'</div></div>').join('')
  const numbers=[n(r.views)+' views',n(r.likes)+' likes',n(r.comments)+' comments',n(r.shares)+' shares'].join(' · ')
  const comparison=b&&b.observed_rate!=null&&b.quartiles?.[1]!=null?
    '<p><b>'+html(rate(b.observed_rate))+'</b> interactions per view · '+html(rate(b.quartiles[1]))+' group median · '+html(gap(b))+'</p>'+
    '<p>'+html(cohort(b))+' · '+n(b.creators)+' creators</p><p>'+html(position(b))+'</p>':
    '<p>'+html(post.trial_reason||'Comparison unavailable.')+'</p>'
  const timeline=excerpts(moments).map(c=>
    '<div class="row"><b>'+html(c.kind+' · '+when(c))+'</b><div dir="auto">'+html(c.text)+'</div></div>').join('')
  const documentBody='<!doctype html><html lang="en"><meta charset="utf-8">'+
    '<meta name="viewport" content="width=device-width,initial-scale=1">'+
    '<meta http-equiv="Content-Security-Policy" content="default-src \'none\'; style-src \'unsafe-inline\'; base-uri \'none\'; form-action \'none\'">'+
    '<title>Creative brief · '+html(r.topic||'TikTok')+'</title><style>'+
    '*{box-sizing:border-box}body{max-width:820px;margin:auto;padding:4vw;color:#17191d;background:#fff;font:15px/1.5 Arial,sans-serif;overflow-wrap:anywhere}'+
    'section,.row{break-inside:avoid}header{display:flex;justify-content:space-between;gap:12px;border-top:4px solid #f76a3b;padding-top:14px}'+
    'small,header{font:12px/1.5 monospace;color:#565c64}h1{font-size:clamp(32px,5vw,54px);font-weight:600;letter-spacing:-.055em;line-height:1.05;margin:26px 0 12px}'+
    'h2{font-size:21px;letter-spacing:-.03em;margin:22px 0 10px}h2:before{content:"";display:inline-block;height:12px;width:4px;background:#ec5b28;margin-right:9px}p{margin:6px 0}a{color:#96310e}'+
    '.row{border-top:1px solid #ddd;padding:10px 0;display:grid;grid-template-columns:32% 1fr;gap:15px}.row div{white-space:pre-wrap}'+
    '@media(max-width:520px){.row{grid-template-columns:1fr;gap:4px}}@page{margin:13mm}@media print{body{font-size:10pt;padding:0;-webkit-print-color-adjust:exact}small,header{font-size:8pt}.row{padding:5px 0}h1{font-size:25pt}h2{font-size:15pt;margin:14px 0 8px}}'+
    '</style><header>VIRALITY LABS <span>CREATIVE BRIEF · '+html(r.topic||'TikTok')+'</span></header>'+
    '<h1>Test the first second</h1><p>'+html(reason)+'</p>'+
    '<section><h2>Shot list for your footage</h2>'+rows+'<p>'+html(measurement)+'</p></section>'+
    '<section><h2>Observed TikTok reference</h2><p>'+(url?'<a href="'+html(url)+'" rel="noreferrer" target="_blank">'+html(handle(r))+'</a>':html(handle(r)))+
    ' · '+html(date(r.published_at))+' · '+html(r.duration==null?'Duration unknown':stamp(r.duration))+'</p>'+
    '<p>'+html(numbers)+'</p>'+comparison+'<small>Interactions per view = (likes + comments + shares) / views. Differences use percentage points (pp). Historical posts have at least 100 views. Audiences and post ages vary. These observations cannot isolate the effect of an opening.</small></section>'+
    '<h2>Reference cues</h2>'+(timeline||'<p>'+html(hook?.text||caption||'No timed excerpts available.')+'</p>')+
    '<p><small>Speech times describe full segments. Screen readings are automatic and may contain errors. Verify against the original before use.</small></p>'+
    '<p><small>Oriane · Retrieved '+html(date(post.retrieved_at,true))+' · '+html(post.detail)+'</small></p></html>'
  const a=document.createElement('a')
  a.download='Creative-brief-'+(r.platform_id?.match(/^\d+$/)?.[0]||'TikTok')+'.html'
  a.href=URL.createObjectURL(new Blob([documentBody],{type:'text/html;charset=utf-8'}))
  a.click()
  window.setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}


const draftKey=(post:Post)=>'virality.brief.v1.'+post.record.id
export function readDraft(post:Post,base:Draft){
  try{
    const d=JSON.parse(localStorage.getItem(draftKey(post))||'null')
    if(d&&fields.every(([key])=>typeof d[key]==='string'&&d[key].length<=500))return d as Draft
  }catch{/* Storage may be unavailable in private sessions. */}
  return base
}
export function storeDraft(post:Post,draft:Draft){
  try{localStorage.setItem(draftKey(post),JSON.stringify(draft));return true}catch{return false}
}
