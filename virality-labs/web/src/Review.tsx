import {useRef,useState} from 'react'
import {ArrowUpRight,Download,FileInput,LoaderCircle,Play,TrendingUp} from 'lucide-react'
import {errorText,n,pct,request,safeUrl,type Asset,type Reference} from './api'
import {Dialog} from './Research'
import './review.css'

export type Note={cut:0|1,at:number,stamp:string,text:string}
export type Feedback={outcome:string,before?:string,shown?:string,reviewer:string,notes:Note[]}
type Binding={original:string,job:string,asset:string,revised:string,hashes:[string,string],durations:[number,number]}

// Parsed locally. Only the random trial ID goes to this studio. Checksums tie
// comments to the exact two videos but do not authenticate the author.
async function parse(file:File){
  const malformed=new Error('Choose a decision .txt saved from a Virality Labs client review.')
  if(!file.name.toLowerCase().endsWith('.txt')||file.size>1024*1024)throw malformed
  const data=(await file.text()).replaceAll('\r','')
  const trial=/^Review ID +([0-9a-f]{32})$/m.exec(data)?.[1]
  const outcome=/^Decision +(Test cut A|Test cut B|Test both cuts|Request changes)$/m.exec(data)?.[1]
  const before=/^Before reveal (Test cut A|Test cut B|Test both cuts|Request changes|No selection)$/m.exec(data)?.[1]
  const shown=/^Model shown   (Yes|No)$/m.exec(data)?.[1]
  const reviewer=/^Reviewer +(.{1,100})$/m.exec(data)?.[1]??'Unspecified'
  const hashes=Array.from(data.matchAll(/^SHA-256 +([0-9a-f]{64})$/gm),m=>m[1])
  if(!data.startsWith('VIRALITY LABS  /  CREATIVE REVIEW\n')||!trial||!outcome||hashes.length!==2)throw malformed
  const binding=await request<Binding>('/api/reviews/'+trial).catch(()=>{throw new Error('This review needs the local studio that made it, with both original files still available.')})
  if(binding.revised!==trial||binding.hashes.some((h,i)=>h!==hashes[i]))throw new Error('The file checksums do not match this pair of cuts.')
  let cut:0|1|undefined
  const notes:Note[]=[]
  for(const line of data.split('\n')){
    if(line==='SIMULATED EVIDENCE')break
    if(line.startsWith('CUT A  /')){cut=0; continue}
    if(line.startsWith('CUT B  /')){cut=1; continue}
    if(cut===undefined)continue
    const entry=/^\[((\d{2}):(\d{2}\.\d{2}))\]  (.*)$/.exec(line)
    if(entry){
      const at=Number(entry[2])*60+Number(entry[3])
      if(Number(entry[3])>=60||at>binding.durations[cut]+.1||notes.length>300)throw malformed
      notes.push({cut,at,stamp:entry[1],text:entry[4]})
    }else if(line.startsWith('             ')&&notes.length)notes[notes.length-1].text+='\n'+line.slice(13)
  }
  return {binding,feedback:{outcome,before,shown,reviewer,notes}}
}

export function FeedbackInput({open,fail}:{open:(b:Binding,f:Feedback)=>void,fail:(msg:string)=>void}){
  const picker=useRef<HTMLInputElement>(null),[loading,set]=useState(false)
  return <>
    <input type="file" hidden data-testid="feedback-file" ref={picker} accept="text/plain,.txt" onChange={async e=>{
      const f=e.target.files?.[0]
      if(!f)return
      e.target.value='';set(true);fail('')
      try{const {binding,feedback}=await parse(f);open(binding,feedback)}
      catch(err){fail(errorText(err))}
      finally{set(false)}
    }}/>
    <button className="ghost" disabled={loading} title="Open a decision text file from this studio" aria-label="Import feedback" onClick={()=>picker.current?.click()}>{loading?<LoaderCircle className="spin" size={16}/>:<FileInput size={16}/>}<span>Import feedback</span></button>
  </>
}

export function Notes({feedback,jump}:{feedback:Feedback,jump:(n:Note)=>void}){
  return <section className="return-notes" data-testid="returned">
    <div className="eyebrow"><span className="spark"/>Client feedback</div>
    <h2>{feedback.outcome}</h2>
    {feedback.shown&&<div className="note">{feedback.shown==='No'?'Saved without revealing the recommendation.':'Selection before model reveal · '+feedback.before}</div>}
    <p>{feedback.reviewer==='Unspecified'?'No reviewer name':feedback.reviewer} · {feedback.notes.length} {feedback.notes.length===1?'note':'notes'}</p>
    {feedback.notes.map((note,i)=><button key={i} onClick={()=>jump({...note})}>
      <span className="time"><Play size={10} fill="currentColor"/>{note.cut?'B':'A'} · {note.stamp}</span><span>{note.text}</span>
    </button>)}
    <div className="note">Both file checksums match. The reviewer’s identity is unverified. Keep the text file to reopen these notes.</div>
  </section>
}

type Observed=Reference & {interactions_per_view:number|null,shares_per_view:number|null}
type Outcome={records:[Observed,Observed],same_creator:boolean,retrieved_at:string,cached:boolean,credits_consumed:number}
function exportResult(data:Outcome){
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
  const link=document.createElement('a')
  link.href=url
  link.download='Oriane-public-comparison.json'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(url),30000)
}
function sameCreatorPair(rows:Reference[]){
  for(let i=0;i<rows.length;i++){
    const a=rows[i],b=rows.slice(i+1).find(r=>r.creator===a.creator&&r.url!==a.url)
    if(b)return [a,b].sort((a,b)=>(a.published_at||'').localeCompare(b.published_at||'')).map(r=>r.url)
  }
}
export function Outcomes({asset}:{asset:Asset}){
  const [visible,show]=useState(false),[links,setLinks]=useState(['','']),[sample,choose]=useState(false)
  const [busy,wait]=useState(false),[result,set]=useState<Outcome>(),[error,fail]=useState('')
  const [lookupSample,mark]=useState(false)
  const examples=sameCreatorPair((asset.evidence.discovery??asset.evidence).records.filter(r=>r.platform==='tiktok'&&r.matched_topic))
  const format=(v:number|null|undefined)=>v==null?'—':v>0&&v<.0001?'<0.01%':pct(v,2)
  async function load(){
    if(busy)return
    wait(true);fail('');set(undefined)
    try{
      const next=await request<Outcome>('/api/outcomes',{a:links[0].trim(),b:links[1].trim(),consent:true})
      set(next);mark(sample)
    }catch(err){fail(errorText(err))}
    finally{wait(false)}
  }
  return <>
    <button className="link out-trigger" data-testid="outcomes" onClick={()=>show(true)}><TrendingUp size={15}/>Check published results<ArrowUpRight size={13}/></button>
    {visible&&<Dialog title="Published results" close={()=>show(false)} wide>
      <div className="scroll out-body">
        <p>Compare two public TikToks using Oriane’s indexed counts. Use full links from the same creator at a similar age when possible.</p>
        {examples&&<button type="button" className="link" data-testid="public-example" disabled={busy} onClick={()=>{setLinks(examples);choose(true);set(undefined);fail('')}}>Use two reference posts <ArrowUpRight size={13}/></button>}
        <form onSubmit={e=>{e.preventDefault();void load()}}>
          <fieldset disabled={busy}>
            {links.map((url,i)=><label key={i}>Post {i?'B':'A'}
              <input required type="url" value={url} placeholder="Paste a full TikTok link" maxLength={1024} onChange={e=>{setLinks(links.map((v,j)=>j===i?e.target.value:v));choose(false);set(undefined);fail('')}}/>
            </label>)}
            <div className="line space">
              <div className="note">Sends two post IDs to Oriane · Up to 4 credits</div>
              <button className="primary" data-testid="lookup" disabled={!links.every(x=>x.trim())||busy}>{busy?<><LoaderCircle className="spin" size={14}/>Checking…</>:'Check posts'}</button>
            </div>
          </fieldset>
        </form>
        {error&&<p role="alert">{error}</p>}
        {result&&<section className="observed" data-testid="observed">
          <div className="line space"><h3>{lookupSample?'Reference posts':'Public counts'}</h3><button className="link" onClick={()=>exportResult(result)}><Download size={13}/>JSON</button></div>
          <p className="note">{result.cached?'Cached':'Retrieved'} · {new Date(result.retrieved_at).toLocaleString()} · {result.credits_consumed} credits used</p>
          <table>
            <thead><tr><th>Observed</th>{result.records.map((r,i)=><th key={i}><a className="link" href={safeUrl(r.url)} target="_blank" rel="noreferrer">{i?'B':'A'} · @{r.creator}<ArrowUpRight size={11}/></a></th>)}</tr></thead>
            <tbody>
              <tr><th>Published</th>{result.records.map((r,i)=><td key={i}>{r.published_at?.slice(0,10)??'—'}</td>)}</tr>
              {(['views','likes','comments','shares','interactions_per_view','shares_per_view'] as const).map(key=><tr key={key}><th>{({views:'Views',likes:'Likes',comments:'Comments',shares:'Shares',interactions_per_view:'Interactions / view',shares_per_view:'Shares / view'})[key]}</th>
                {result.records.map((r,i)=><td key={i}>{key.includes('_per_')?format(r[key]):n(r[key])}</td>)}</tr>)}
            </tbody>
          </table>
          <p className="note">{lookupSample?'These are real reference clips, separate from your two cuts. ':''}{result.same_creator?'Same creator. ':'Different creators. '}Interactions include likes, comments and shares. Post age, distribution and spend can differ. These counts cannot isolate an edit’s effect.</p>
        </section>}
      </div>
    </Dialog>}
  </>
}
