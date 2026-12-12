export type Status = {oriane:boolean, replay:boolean, oriane_text:boolean, oriane_frames?:boolean, devin:boolean, devin_max_acu?:number, oriane_max?:number, devin_mode:'api'|'cli'|'off', demo:boolean}
export type Context = {platform:string,language:string,region:string,category:string,objective:string,creator:string}
export type Features = {
  duration:number,width:number,height:number,fps:number,has_audio:boolean,transcript:string,ocr:string,extractors?:{speech:string,ocr:string},
  hook:number,motion:number,brightness:number,audio_energy:number,cut_rate:number,scenes:number[],
  keyframes:{time:number,url:string,motion:number,brightness:number}[],
  timeline:{time:number,motion:number,brightness:number,audio:number}[]
}
export type Reference = {
  id:string,url:string,caption:string,platform:string,creator:string,views:number|null,likes:number|null,
  platform_id?:string,profile_url?:string,profile_id?:string,verified?:boolean|null,following?:number|null,posts?:number|null,
  interactions?:number|null,views_per_follower?:number|null,share_rate?:number|null,hashtags?:string[],mentions?:string[],coauthors?:string[],
  transcript?:string,transcript_chunks?:{start:number,end:number,text:string}[],ocr?:string[],ocr_frames?:{time:number,text:string}[],
  audio_title?:string,audio_author?:string,audio_id?:string,comment_sentiment?:number|null,transcript_sentiment?:number|null,
  popular_comment_count?:number|null,language?:string,country?:string,projection?:string,suggested?:boolean,audio_type?:string,interactions_per_follower?:number|null,
  transcript_sentiment_confidence?:number|null,comment_sentiment_confidence?:number|null,match_reason?:string,matched_topic?:boolean,keywords?:string[],
  comments:number|null,duration:number|null,published_at?:string|null,thumbnail?:string|null,source?:string,topic?:string,followers?:number|null,engagement_rate?:number|null,shares?:number|null,reasons?:string[],rounded_counts?:boolean,engagement_basis?:string,appearance?:{time:number,intersection:number}
}
export type Bench = {count:number,creators?:number,median_views:number|null,median_engagement:number|null,median_share_rate?:number|null,median_duration?:number|null,median_views_per_follower?:number|null}
export type Evidence = {
  status:string,detail:string,records:Reference[],live_records?:Reference[],live_detail?:string,
  duration_reference?:{band:string,red_bull:number,monster:number,scope:string,source:string},
  benchmark?:Bench,creator_benchmark?:(Bench & {creator:string,followers?:number|null,records:Reference[]})|null,
  retrieved_at?:string,cached?:boolean,credits_consumed?:number,elapsed_ms?:number,errors?:string[],query_terms?:string[],caption_terms?:string[],
  selected?:boolean,coverage?:Record<string,number>,credits_reserved?:number,
  provenance?:{operation:string,label?:string,projection?:string,retrieved_at?:string,credits?:number,cached?:boolean,returned?:number,usable?:number,partial?:boolean}[],
  discovery?:Evidence
}
export type Trial = {creator:string,topic:string,url:string,embed_url:string,published_at:string,retrieved_at:string,duration:number,word_count:number|null,text_basis:string,
  selection:string,reference_count:number,creator_count:number,prior_rate:number,inputs:string[],neutral:string[],limitation:string}
export type Asset = {
  inspiration?:import('./postBrief').Post,reference_only?:boolean,reference_trial?:Trial,source_post?:import('./postBrief').Post,
  sha256:string,sample:boolean,cached_features?:boolean,id:string, name:string, url:string,features:Features,context:Context,parent_id:string|null,
  evidence:Evidence,
  prior?:{reference_count:number,reference_ids:string[],basis:string,prior_rate:number,creator_count:number},
  recommendations:{title:string,detail:string,time:number,evidence_ids:string[]}[],
  edit:{audience_test?:import('./AudienceEdit').Target,summary?:string,changes?:string[],segments?:{start:number,end:number,speed?:number}[]}|null
}
export type Provider='devin'|'local'|'replay'
export type Job = {id:string,opening_start?:number,status:'queued'|'running'|'complete'|'failed',provider:Provider|'manual',detail:string,
  session_id:string|null,session_url:string|null,asset:Asset|null}

export type Action='skip'|'watch'|'like'|'save'|'comment'|'share'
export type Counts={reached:number,exposures:number,watches:number,skips:number,likes:number,shares:number,saves:number,comments:number,social:number}
export type Segment=Counts & {name:string,population:number}
export type EventRow = {agent_id:number,action:Action,source:number,tick:number,p_watch:number,p_share:number,exposures:number,memory:number,hop:number}
export type Population={type:'init',population:number,seed:number,ticks:number,labels:string[],agents:[number,number,number,number][]}
export type Tick={type:'tick',tick:number,updates:[number,Action,number][],events:EventRow[],stats:Counts,segments:Segment[]}
export type Result=Counts & {population:number,seed:number,ticks:number,segments:Segment[],model:{name:string,basis:string,reference_count:number},runtime_ms:number,max_hops:number}
export type Run={id:string,init?:Population,ticks:Tick[],result?:Result,error?:string}
type Packet=Population|Tick|{type:'complete',result:Result}|{type:'error',detail:string}

export const n = (value:number|null|undefined) => value==null ? '—' : value.toLocaleString('en-US')
export const pct=(value:number,places=1)=> (value*100).toFixed(places)+'%'
export const ratio=(count:number,total:number)=>total ? pct(count/total) : '—'
export const pad=(val:number,size=2)=>String(val).padStart(size,'0')
export const clock=(s:number)=>pad(Math.floor(s/60))+':'+pad(Math.floor(s%60))+'.'+Math.floor((s%1)*10)
export const safeUrl=(s:string|null|undefined)=>s&&/^https:\/\//i.test(s)?s:undefined
export const errorText = (err:unknown)=>err instanceof Error ? err.message : 'Please try again.'
export async function request<T>(url:string,body?:object):Promise<T>{
  const response=await fetch(url,body===undefined ? undefined : body instanceof FormData ?
    {method:'POST',body} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})
  const data=await response.json().catch(()=>null)
  if(!response.ok||data===null){
    const detail=data?.detail
    throw new Error(typeof detail==='string'?detail:Array.isArray(detail)?detail.map(d=>d.msg).join(' · '):'Unable to load data ('+response.status+').')
  }
  return data
}

export function stream(runId:string,publish:(data:Run)=>void){
  let run:Run={id:runId,ticks:[]}
  const source=new EventSource('/api/simulations/'+encodeURIComponent(runId)+'/events')
  const fail=(error:string)=>{source.close();publish({...run,error})}
  source.onerror=()=>fail('The simulation stream disconnected. Reopen the stream to recover the trace.')
  source.onmessage=event=>{
    try{
      const packet:Packet=JSON.parse(event.data)
      if(packet.type==='init') run={id:runId,init:packet,ticks:[]}
      if(packet.type==='tick') run={...run,ticks:[...run.ticks,packet]}
      if(packet.type==='complete'){source.close();run={...run,result:packet.result}}
      if(packet.type==='error')return fail(packet.detail||'Simulation failed.')
      publish(run)
    }catch{fail('The server sent an unreadable simulation event.')}
  }
  return ()=>source.close()
}
