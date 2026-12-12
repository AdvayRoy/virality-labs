import {useEffect,useState} from 'react'
import {ArrowUpRight,ChartNoAxesColumn,FlaskConical,LoaderCircle,Users} from 'lucide-react'
import {request,pct,type Asset} from './api'
import {ViewerTest} from './ViewerTest'
import {PlanTest,FieldEvidence} from './PlanTest'

export type Decision={title:string,detail:string,metric:string,wins:number,seeds:number,original:number,revised:number,delta_pp:number,pairs?:[number,number,number][]}
type Scenario={target?:{audience:string,metric:string,seeds:number,wins:number,original:number,revised:number,delta_pp:number,pairs:[number,number,number][]},id:string,label:string,original:number,revised:number,delta_pp:number,wins:number,ties:number,losses:number,pairs:[number,number,number][],watch_pp:number,share_pp:number,engagement_pp:number}
type Check={seeds:number,metric:string,cases:Scenario[],guidance:string,risk:string,limitation:string}
const choices:Record<string,[string,string]>={
  baseline:['Default','Measured opening activity contributes to preference and watch probability.'],
  no_opening:['Neutral','Remove the opening signal from preference and watch probability. Other creative features stay in the model.'],
  no_social:['No peers','Disable delivery through shares. Feed delivery and sharing decisions still operate.'],
  reverse_opening:['Reverse','Flip the response to opening activity. This deliberately extreme test asks whether a preference for quieter openings could change the result.']
}
const pp=(v:number)=>(v>0?'+':'')+v.toFixed(2)+' pp'
function Chart({pairs,maximum}:{pairs:[number,number,number][],maximum:number}){
  const [hover,set]=useState<number>()
  const index=hover??0
  const [seed,a,b]=pairs[index]??[0,0,0]
  return <div className="ch-chart" onMouseLeave={()=>set(undefined)}>
    <div className="ch-axis" role="img" aria-label={pairs.length+' paired simulations, '+pairs.filter(([,a,b])=>b>a).length+' favor cut B. Heights show the change in percentage points.'}>
      <small>B<br/>A</small>
      <div>{pairs.map(([seed,a,b],i)=>{
        const diff=100*(b-a),h=47*Math.abs(diff)/maximum
        return <span key={seed} title={'Seed '+seed+' · '+pp(diff)} onPointerEnter={()=>set(i)} onClick={()=>set(i)}
          style={{opacity:hover===undefined||i===hover?1:.36}}><i style={{height:Math.max(h,.8)+'%',bottom:(diff<0?50-h:50)+'%',background:diff>0?'var(--accent)':'#b9c7e2'}}/></span>
      })}</div>
    </div>
    <div className="line space ch-meta"><small>{hover==null?'B − A · by seed':'Seed '+seed+' · '+pp((b-a)*100)}</small>
      <small>{hover==null?'±'+maximum.toFixed(2)+' pp':pct(a,2)+' → '+pct(b,2)}</small>
    </div>
  </div>
}

export function Challenge({data,original,after}:{data:Decision,original:Asset,after:Asset}){
  const [scenario,select]=useState(0),[analysis,show]=useState<Check>(),[failed,error]=useState(false),[retry,again]=useState(0)
  const [dialog,test]=useState<'viewers'|'plan'>()
  useEffect(()=>{
    let current=true
    error(false)
    request<Check>('/api/assets/'+after.id+'/sensitivity').then(s=>{if(current)show(s)}).catch(()=>{if(current)error(true)})
    return ()=>{current=false}
  },[after.id,retry])
  const current=analysis?.cases[scenario],row=current??data
  const leader=row.delta_pp>0?'B':'A'
  const changed=scenario!==0&&row.delta_pp*data.delta_pp<0
  const bound=Math.max(.05,...(analysis?.cases??[data]).flatMap(c=>(c.pairs??[]).map(([,a,b])=>Math.abs(100*(b-a)))))
  function open(mode:'viewers'|'plan'){
    document.querySelectorAll('.pair video').forEach(v=>(v as HTMLVideoElement).pause())
    test(mode)
  }
  return <section className="challenge" data-testid="decision">
    {dialog!=='plan'&&<FieldEvidence original={original} revised={after} open={()=>open('plan')}/>}
    <div className="line space"><div className="eyebrow"><span className="spark"/>Model decision</div>
      <small>{data.seeds} paired simulations</small>
    </div>
    <h2 aria-live="polite">{scenario===0?data.title:Math.abs(row.delta_pp)<.005?'Effectively tied':changed?'Cut '+leader+' takes the lead':'Cut '+leader+' leads'}</h2>
    <div className="decision-metric">Mean simulated {data.metric.replaceAll('_',' ').toLowerCase()}</div>
    <div className="rates" data-testid="scenario-rate">
      <span><small>A</small>{pct(row.original,2)}</span><span><small>B</small>{pct(row.revised,2)}</span>
      <small style={{color:row.delta_pp>=0?'var(--accent)':'#c2d3f4'}}>{pp(row.delta_pp)}</small>
    </div>
    {row.pairs?.length?<Chart pairs={row.pairs} maximum={bound}/>:null}
    <div className="line space ch-head"><h3>Challenge the result</h3><a className="link" target="_blank" rel="noopener" href="/science#stress">Method <ArrowUpRight size={13}/></a></div>
    {analysis&&current?<div data-testid="stress">
      <div className="ch-switch" role="group" aria-label="Model assumptions">
        {analysis.cases.map((c,i)=><button key={c.id} data-testid={'stress-'+c.id} aria-pressed={i===scenario} onClick={()=>select(i)} title={choices[c.id][1]}>{choices[c.id][0]}</button>)}
      </div>
      <p aria-live="polite">{scenario===0?analysis.guidance:choices[current.id][1]}</p>
      {current.target&&<div className="aud-brief" data-testid="target-holdout" aria-live="polite">
        <div className="eyebrow">{current.target.audience} · {choices[current.id][0]}</div>
        <div className="aud-number">{pct(current.target.original,2)} → {pct(current.target.revised,2)}</div>
        <b>{pp(current.target.delta_pp)} simulated {current.target.metric}</b>
        <p>Devin’s cut led in {current.target.wins} of {current.target.seeds} new pairs. These seeds were held back when choosing the opening. The model still uses the same assumptions.</p>
        <Chart pairs={current.target.pairs} maximum={Math.max(.05,...analysis.cases.flatMap(c=>(c.target?.pairs??[]).map(([,a,b])=>Math.abs(100*(b-a)))))}/>
        <p>Try Neutral or Reverse above. If the lead disappears, the edit depends on how viewers respond to motion, contrast and sound. Test that opening with real people.</p>
      </div>}
      <details className="ch-detail"><summary><ChartNoAxesColumn size={14}/>B led in {current.wins} of {analysis.seeds} pairs · All rates</summary>
        <table><thead><tr><th>Assumption</th><th>Watch</th><th>Engage</th><th>Share</th></tr></thead>
        <tbody>{analysis.cases.map(c=><tr key={c.id}><th>{choices[c.id][0]}</th>{[c.watch_pp,c.engagement_pp,c.share_pp].map((v,i)=><td key={i}>{v?.toFixed(2)}</td>)}</tr>)}</tbody></table>
        <p className="note">B minus A in percentage points. {analysis.limitation} This switch explores scenarios. Client exports keep the default model.</p>
        <a className="link" href={'/api/assets/'+after.id+'/sensitivity'} download="sensitivity.json">Download paired results <ArrowUpRight size={13}/></a>
      </details>
    </div>:failed?<p>Assumption check unavailable. <button className="link" onClick={()=>again(n=>n+1)}>Retry</button></p>:<p className="line"><LoaderCircle size={14} className="spin"/>Testing {data.seeds*4} matched pairs…</p>}
    <div className="ch-next">
      <button className="secondary" onClick={()=>open('viewers')} data-testid="viewers"><Users size={15}/>Test with viewers</button>
      <button className="secondary" onClick={()=>open('plan')} data-testid="plan"><FlaskConical size={15}/>Plan A/B test</button>
    </div>
    {dialog==='viewers'&&<ViewerTest original={original} revised={after} close={()=>test(undefined)}/>}
    {dialog==='plan'&&<PlanTest original={original} revised={after} close={()=>test(undefined)}/>}
  </section>
}
