import {useEffect,useState} from 'react'
import {Download,LoaderCircle,RefreshCw} from 'lucide-react'
import {errorText,n,request} from './api'
import {date,tiktok,type Post} from './postBrief'
import {receipt} from './PostSignals'

export function RefreshPost({post,enabled}:{post:Post,enabled:boolean}){
  const row=post.record
  const key='ori.update.'+row.platform_id
  const [fresh,set]=useState<Post>()
  const [busy,wait]=useState(false),[problem,warn]=useState('')
  useEffect(()=>{
    try{
      const saved=JSON.parse(localStorage.getItem(key)||'null')
      if(saved?.record?.url===row.url&&Date.parse(saved.retrieved_at)>=Date.parse(post.retrieved_at))set(saved)
    }catch{/* A stored update is optional. */}
  },[key,post])
  async function check(){
    if(!enabled||busy)return
    wait(true);warn('')
    try{
      const data=await request<Post>('/api/lookup',{url:row.url})
      if(!tiktok(data.record.url)||tiktok(data.record.url)!==tiktok(row.url))throw Error('Mismatched video. Kept the original snapshot.')
      set(data)
      try{localStorage.setItem(key,JSON.stringify(data))}catch{/* Keep the new observation until navigation. */}
    }catch(e){warn(errorText(e))}
    finally{wait(false)}
  }
  return <div className="rd-update">
    <div>Oriane snapshot · {date(post.retrieved_at,true)}</div>
    <span>TikTok may show newer counts.</span>
    {enabled&&<button data-testid="refresh-post" onClick={check} disabled={busy}>{busy?<LoaderCircle className="spin" size={13}/>:<RefreshCw size={13}/>}{busy?'Checking Oriane…':'Check for updates · ≤48 credits'}</button>}
    {problem&&<p role="alert">{problem}</p>}
    {fresh&&<div className="rd-refresh" data-testid="snapshot-diff">
      <b>{fresh.cached?'Cached':'Rechecked'} · {date(fresh.retrieved_at,true)}</b>
      {(['views','likes','comments','shares'] as const).map(k=>{
        const a=row[k],b=fresh.record[k],delta=b!=null&&a!=null?b-a:null
        return <div key={k}><span>{k}</span><span>{n(b)}</span><strong>{delta!=null&&delta>0?'+':''}{n(delta)}</strong></div>
      })}
      <span>Changes since the original snapshot. The simulation stays fixed. Oriane’s index can lag the live post.</span>
      <button onClick={()=>receipt('Oriane-snapshots',{source:row.url,original:{at:post.retrieved_at,record:row},update:{at:fresh.retrieved_at,record:fresh.record}})}><Download size={13}/>Export both snapshots</button>
    </div>}
  </div>
}
