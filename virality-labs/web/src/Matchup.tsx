import {useState} from 'react'
import {ArrowUpRight,ChevronDown,Download,Shuffle} from 'lucide-react'
import {n} from './api'
import {handle,rate,thumbnail,tiktok,date} from './postBrief'
import {receipt} from './PostSignals'
import type {SearchResult} from './Discovery'
import {Pin} from './Boards'
import './matchup.css'

type Row=SearchResult['records'][number]
const objectives=['Shares','Interactions','Views'] as const
type Metric=typeof objectives[number]
const score=(row:Row,m:Metric)=>m==='Views'?row.views!:m==='Interactions'?(row.likes!+row.comments!+row.shares!)/row.views!:row.shares!/row.views!
const format=(x:number,m:Metric)=>m==='Views'?n(x):rate(x)
const label=(m:Metric)=>m==='Views'?'Views':m+' per view'
const names={caption:'caption',transcript:'speech',onScreenText:'on-screen text'}

export function Matchup({data,open}:{data:SearchResult,open?:()=>void}){
  const [metric,measure]=useState<Metric>('Shares')
  const [selection,pick]=useState<string[]>([])
  const [note,save]=useState<string>()
  const eligible=data.records.filter(x=>x.eligible&&(x.views??0)>=100&&x.likes!=null&&x.comments!=null&&x.shares!=null)
  if(eligible.length<2)return null
  const ranked=[...eligible].sort((a,b)=>score(b,metric)-score(a,metric)||b.views!-a.views!)
  const first=ranked.find(x=>x.id===selection[0])??ranked[0]
  const second=ranked.find(x=>x.id===selection[1]&&x.id!==first.id)??ranked.filter(x=>x.id!==first.id)[Math.floor((ranked.length-1)/2)]
  const posts=[first,second]
  const scores=posts.map(x=>score(x,metric))
  const gap=scores[0]-scores[1]
  const mid=Math.floor(ranked.length/2)
  const median=(score(ranked[mid],metric)+score(ranked[Math.floor((ranked.length-1)/2)],metric))/2
  const winner=posts[gap<0?1:0]
  const change=metric==='Views'?n(Math.abs(gap))+' views':(Math.abs(gap)*100).toFixed(2)+' percentage points'
  const headline=gap===0?'Both posts have the same '+label(metric).toLowerCase()+'.':
    handle(winner)+' leads by '+change+'.'
  const caveat='The posts differ in audience and publication date. The comparison describes this search and cannot establish which creative choice caused the gap.'
  const suggestion=metric==='Shares'?'Test a specific reason to send the video to a friend against a general closing line. Keep the opening and length fixed.':
    metric==='Interactions'?'Test one answerable question in the opening caption. Keep the picture and audio identical.':
    'Test the first visible action against an establishing shot with the same caption, audience and distribution budget.'
  const summary={search:data.term,field:data.field,retrieved:data.retrieved_at,source:'Oriane · TikTok',metric:label(metric),eligible:eligible.length,
    median,comparison:headline,posts,observed:scores,test:note?.trim()||suggestion,limitations:caveat,detail:data.detail}
  return <div className="matchup" data-testid="matchup">
    <div className="mt-top"><span>{data.term} · {names[data.field]} · {date(data.retrieved_at)}</span>
      <div>{objectives.map(m=><button aria-pressed={metric===m} onClick={()=>{measure(m);pick([]);save(undefined)}} key={m}>{m}</button>)}</div>
    </div>
    <div className="mt-grid">
      <div className="mt-posts">
        {posts.map((row,i)=><article key={i}>
          <div className="mt-cover">
            <a href={tiktok(row.url)} target="_blank" rel="noreferrer" aria-label={'Open '+handle(row)+' on TikTok'}>
              <span className="mt-card-caption">{row.caption||handle(row)}</span>
              {thumbnail(row.thumbnail)&&<img key={row.id} alt="" loading="lazy" onError={e=>{e.currentTarget.hidden=true;e.currentTarget.style.display='none'}} src={thumbnail(row.thumbnail)}/>}
              <ArrowUpRight size={16}/></a>
            <Pin reference={row} compact/>
            <div><strong>{format(scores[i],metric)}</strong><span>{label(metric)}</span></div>
          </div>
          <label><select aria-label={'Reference '+(i?'B':'A')} value={row.id} onChange={e=>pick(posts.map((p,j)=>i===j?e.target.value:p.id))}>
            {ranked.map(opt=><option key={opt.id} value={opt.id} disabled={opt.id===posts[1-i].id}>{handle(opt)} · {n(opt.views)} views</option>)}
          </select><ChevronDown size={14}/></label>
          <small>{n(row.views)} views · {n(row.shares)} shares</small>
        </article>)}
      </div>
      <div className="mt-test">
        <b>{headline}</b>
        <div className="mt-hist" aria-label={'Distribution of '+label(metric)}>
          {ranked.map(x=><button key={x.id} title={handle(x)+' · '+format(score(x,metric),metric)} aria-label={'Compare '+handle(x)+' as B'}
            disabled={x.id===first.id} onClick={()=>pick([first.id,x.id])}><i className={x===first?'mt-a':x===second?'mt-b':''} style={{height:Math.max(3,100*score(x,metric)/(score(ranked[0],metric)||1))+'%'}}/></button>)}
        </div>
        <small>{eligible.length} of {data.records.length} posts · Median {format(median,metric)}{data.partial?' · Partial results':''}</small>
        <p>{caveat}</p>
        <label>Test brief<textarea value={note??suggestion} maxLength={550} onChange={e=>save(e.target.value)} rows={3}/></label>
        <div className="mt-bottom">
          <button className="secondary" disabled={note!=null&&!note.trim()} onClick={()=>receipt('Virality-Labs-research-brief',summary)}><Download size={14}/>Save brief</button>
          {open?<button onClick={open}>See all {data.records.length} posts <ArrowUpRight size={14}/></button>:
            <button onClick={()=>pick([second.id,first.id])}><Shuffle size={14}/>Swap posts</button>}
        </div>
      </div>
    </div>
  </div>
}
