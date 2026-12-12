import {Download,ArrowUpRight,ChevronDown} from 'lucide-react'
import {n,pct,safeUrl} from './api'
import {type Post,date,cues} from './postBrief'
import './postSignals.css'

export function receipt(name:string,payload:object){
  const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}))
  const a=document.createElement('a')
  a.href=url;a.download=name+'.json';a.click()
  setTimeout(()=>URL.revokeObjectURL(url),15000)
}
const rate=(x?:number|null)=>x==null?'—':pct(x,2)
const per=(x?:number|null,y?:number|null)=>x!=null&&y?x/y:null
const score=(x?:number|null)=>x==null?'—':x.toFixed(2)

export function PostSignals({post}:{post:Post}){
  const r=post.record
  const lines=cues(r)
  const spoken=lines.filter(c=>c.kind==='Speech'),words=lines.filter(c=>c.kind==='Screen text')
  const tags=[...r.hashtags??[],...(r.mentions??[]).map(v=>'@'+v.replace(/^@/,''))]
  const values=Object.entries(r).filter(([,v])=>v!=null&&v!==''&&(!Array.isArray(v)||v.length))
  const engagement=[['Likes',r.likes],['Comments',r.comments],['Shares',r.shares]] as const
  const all=engagement.every(([,v])=>v!=null)?engagement.reduce((total,[,v])=>total+v!,0):null
  const source=safeUrl(r.profile_url)
  return <div className="ps" data-testid="post-signals">
    <div className="ps-meta">Oriane · {r.projection||'Post'} · {values.length} populated fields</div>
    <h3>What did people do?</h3>
    <div className="ps-actions">{engagement.map(([label,num])=><div key={label}>
      <span>{label}</span><i><b style={{width:pct(per(num,all)??0,2)}}/></i><strong>{n(num)}</strong>
    </div>)}</div>
    <p>Share of {n(all)} recorded interactions. A person can take more than one action.</p>
    <dl><dt>Shares per view</dt><dd>{rate(per(r.shares,r.views))}</dd>
      <dt>Interactions per view</dt><dd>{rate(per(all,r.views))}</dd>
      <dt>Interactions per follower</dt><dd>{rate(r.interactions_per_follower)}</dd>
    </dl>
    <h3>Creator context {source&&<a href={source} target="_blank" rel="noreferrer">Profile <ArrowUpRight size={13}/></a>}</h3>
    <dl><dt>Followers</dt><dd>{n(r.followers)}</dd><dt>Following</dt><dd>{n(r.following)}</dd><dt>Published posts</dt><dd>{n(r.posts)}</dd>
      <dt>Verified</dt><dd>{r.verified==null?'—':r.verified?'Yes':'No'}</dd>
      <dt>Views per 1,000 followers</dt><dd>{r.views_per_follower==null?'—':n(Math.round(r.views_per_follower*1000))}</dd>
      <dt>Country · Language</dt><dd>{r.country||'—'} · {r.language||'—'}</dd></dl>
    <p>Follower counts come from the creator profile at retrieval. Views can come from people who do not follow the account.</p>
    <h3>Production cues</h3>
    <dl><dt>Speech segments</dt><dd>{spoken.length||'—'}</dd><dt>Screen readings</dt><dd>{words.length||'—'}</dd>
      <dt>First spoken cue</dt><dd>{spoken.length?spoken[0].at+'s':'—'}</dd><dt>First screen cue</dt><dd>{words.length?words[0].at+'s':'—'}</dd></dl>
    {r.audio_title&&<p>Audio · {[r.audio_title,r.audio_author,r.audio_type].filter(Boolean).join(' · ')}</p>}
    {tags.length>0&&<p dir="auto">{tags.join(' ')}</p>}
    {r.transcript&&<details><summary>Speech excerpt <ChevronDown size={14}/></summary><p dir="auto">{r.transcript}</p></details>}
    {r.ocr?.length?<details><summary>On-screen text <ChevronDown size={14}/></summary><p dir="auto">{r.ocr.join(' · ')}</p></details>:null}
    {(r.comment_sentiment!=null||r.transcript_sentiment!=null)&&<>
      <h3>Language signals</h3>
      <div className="ps-model"><span>Oriane estimate</span><span>Polarity</span><span>Confidence</span>
        <span>Comments</span><b>{score(r.comment_sentiment)}</b><b>{rate(r.comment_sentiment_confidence)}</b>
        <span>Transcript</span><b>{score(r.transcript_sentiment)}</b><b>{rate(r.transcript_sentiment_confidence)}</b>
      </div>
      <p>Automatic language estimates. {r.popular_comment_count!=null?n(r.popular_comment_count)+' popular comments indexed. ':''}These scores cannot measure how the audience felt. They are excluded from the simulation.</p>
    </>}
    <h3>Source record</h3>
    <p>{date(post.retrieved_at,true)} · {post.cached?'Saved response':post.status==='live'?'API response':'Saved example'}. A dash marks unavailable information.</p>
    <button className="secondary" onClick={()=>receipt('Oriane-'+(r.platform_id||'post'),{retrieved_at:post.retrieved_at,source:post.detail,public_fields:r,comparison:post.baseline})}><Download size={14}/>Export post data</button>
  </div>
}
