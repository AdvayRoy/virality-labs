import {Focus, Minus, Plus, X} from 'lucide-react'
import {useEffect, useMemo, useRef, useState} from 'react'
import {Audit} from './Audit'
import {n,ratio,type Action,type Population,type Tick} from './api'

const centers=[[.278,.255],[.71,.255],[.806,.628],[.497,.756],[.194,.628]]
const palette:Record<Action|'unseen',string>={unseen:'#51555d',skip:'#687799',watch:'#edece7',like:'#facc6e',save:'#98e4c4',comment:'#d5abff',share:'#d0fc38'}
const home={x:0,y:0,z:1}
type Camera = typeof home
const at=(p:number,d:number,off:number,z:number)=>d*(.5+(p-.5)*z)+off

// Identity and segment are fixed by the server. This seed only affects point
// positions inside a cluster. Position does not affect the model or peers.
function scatter(init:Population){
  let state=init.seed|0
  function random(){state=(Math.imul(state,1664525)+1013904223)>>>0;return (state+.5)/4294967296}
  return init.agents.map(([s])=>{
    const [cx,cy]=centers[s],a=random()*Math.PI*2
    const r=2.5*Math.tanh(Math.sqrt(-2*Math.log(random()))/2.5)
    const b=a+Math.sin(4*a+s)*.1+r*.45
    return [cx+.063*r*Math.cos(b),cy+.076*r*Math.sin(b)+.009*Math.cos(b*3+s)*r]
  })
}

function graph(ctx:CanvasRenderingContext2D,points:number[][],init:Population,history:Tick[],view:Camera,w:number,h:number,focus:number,selected:number){
  const {x,y,z}=view
  const xy=points.map(([a,b])=>[at(a,w,x,z),at(b,h,y,z)])
  const mid=[at(.5,w,x,z),at(.496,h,y,z)]
  const status=Array<Action|'unseen'>(xy.length).fill('unseen')
  const tick=history.at(-1)
  for(const t of history)for(const [i,a] of t.updates)status[i]=a
  ctx.clearRect(0,0,w,h)
  const visible=(id:number)=>focus<0||init.agents[id][0]===focus
  const line=(from:number,to:number)=>{
    const a=from<0?mid:xy[from],b=xy[to]
    ctx.moveTo(a[0],a[1])
    ctx.quadraticCurveTo((a[0]+b[0])*.5-(b[1]-a[1])*.12,(a[1]+b[1])*.5+(b[0]-a[0])*.12,b[0],b[1])
  }
  // Draw a sparse sample of peer links, plus every logged path for a selection.
  ctx.strokeStyle='rgba(155,175,216,.083)';ctx.lineWidth=.65;ctx.beginPath()
  const stride=Math.max(1,Math.ceil(xy.length/800))
  for(let i=0;i<xy.length;i+=stride)if(visible(i))line(init.agents[i][2],i)
  ctx.stroke()
  if(tick){
    // Keep earlier social paths visible. With large cohorts thin only the
    // background edges. All selected viewer paths are drawn separately.
    for(const step of history){
      const age=tick.tick-step.tick
      ctx.beginPath();ctx.strokeStyle='rgba(208,252,56,'+(.034+.32*Math.exp(-age*.68))+')'
      ctx.lineWidth=age===0?1.15:.78
      for(const [i,,src] of step.updates)if(src>=0&&visible(i)&&(age===0||i%Math.ceil(xy.length/12000)===0))line(src,i)
      ctx.stroke()
    }
  }
  const scale=(xy.length>20000?.66:xy.length>2500?1.1:xy.length>500?1.8:2.7)*Math.sqrt(z)*Math.min(1.2,Math.max(.63,w/910))
  const dots=new Map<string,Path2D>()
  xy.forEach(([a,b],i)=>{
    if(a<0||a>w||b<0||b>h)return
    const action=status[i]
    const r=scale*(action==='unseen'?.67:action==='skip'?.87:action==='watch'?1:action==='share'?2.05:1.45)
    const key=visible(i)?palette[action]:'#292c32'
    if(!dots.has(key))dots.set(key,new Path2D())
    const p=dots.get(key)!
    p.moveTo(a+r,b)
    p.arc(a,b,r,0,Math.PI*2)
  })
  for(const [key,path] of dots){ctx.fillStyle=key;ctx.fill(path)}
  if(selected>=0 && init.agents[selected]){
    ctx.beginPath();line(init.agents[selected][2],selected);ctx.strokeStyle='#9eb1da';ctx.lineWidth=1;ctx.stroke()
    ctx.beginPath();ctx.strokeStyle=palette.share;ctx.lineWidth=1.5
    for(const t of history) for(const [i,,src] of t.updates)if(i===selected||src===selected)line(src,i)
    ctx.stroke()
    const [a,b]=xy[selected]
    ctx.beginPath();ctx.arc(a,b,9,0,Math.PI*2);ctx.strokeStyle='white';ctx.stroke()
  }
  return {mid,xy}
}

export function Network({init,history,picture,selected,select,focus,setFocus,live,runId,complete}:{
  init:Population,history:Tick[],picture?:string,selected:number,select:(id:number)=>void,
  focus:number,setFocus:(id:number)=>void,live:boolean,runId:string,complete:boolean
}){
  const [size,setSize]=useState({w:0,h:0}),[view,setView]=useState(home)
  const {w,h}=size
  const stage=useRef<HTMLCanvasElement>(null),pulse=useRef<HTMLCanvasElement>(null)
  const points=useMemo(()=>scatter(init),[init])
  const drag=useRef<{x:number,y:number,cam:Camera}|null>(null)
  const tick=history.at(-1),agent=init.agents[selected],group=tick?.segments[focus]
  const log=selected<0?[]:history.flatMap(t=>t.updates.filter(a=>a[0]===selected).map(([,action,src])=>({action,src,tick:t.tick})))
  const detail=history.flatMap(t=>t.events).reverse().find(e=>e.agent_id===selected&&e.tick===log.at(-1)?.tick)

  function zoom(k:number){
    setView(prev=>{
      const z=Math.max(1,Math.min(6,prev.z*k))
      return z===1?home:{z,x:prev.x*z/prev.z,y:prev.y*z/prev.z}
    })
  }
  useEffect(()=>{
    const target=stage.current!,ro=new ResizeObserver(()=>setSize({w:target.clientWidth,h:target.clientHeight}))
    ro.observe(target)
    const wheel=(e:WheelEvent)=>{if(innerWidth>800){e.preventDefault();zoom(Math.exp(-.001*e.deltaY))}}
    target.addEventListener('wheel',wheel,{passive:false})
    return ()=>{ro.disconnect();target.removeEventListener('wheel',wheel)}
  },[])
  useEffect(()=>{
    if(!w||!h)return
    const d=Math.min(devicePixelRatio||1,2)
    const canvas=(el:HTMLCanvasElement)=>{
      if(el.width!==Math.round(w*d)||el.height!==Math.round(h*d)){el.width=Math.round(w*d);el.height=Math.round(h*d)}
      const ctx=el.getContext('2d')!
      ctx.setTransform(d,0,0,d,0,0)
      return ctx
    }
    const {xy,mid}=graph(canvas(stage.current!),points,init,history,view,w,h,focus,selected)
    const ctx=canvas(pulse.current!)
    ctx.clearRect(0,0,w,h)
    if(!tick||!live||matchMedia('(prefers-reduced-motion: reduce)').matches)return
    const stride=Math.max(1,Math.ceil(tick.updates.length/85))
    const updates=tick.updates.filter(([i,,src],j)=>(focus<0||init.agents[i][0]===focus)&&(j%stride===0||src>=0)).slice(0,160)
    const start=performance.now()
    let id=0
    const animate=(now:number)=>{
      const u=Math.min((now-start)/350,1)
      ctx.clearRect(0,0,w,h)
      if(u>=1)return
      for(const [i,,src] of updates){
        const a=src<0?mid:xy[src],b=xy[i],bend=u*(1-u)*.24
        const x=a[0]+(b[0]-a[0])*u-(b[1]-a[1])*bend,y=a[1]+(b[1]-a[1])*u+(b[0]-a[0])*bend
        ctx.globalAlpha=.14*(1-u)
        ctx.beginPath();ctx.moveTo(a[0],a[1]);ctx.lineTo(x,y);ctx.strokeStyle=palette.share;ctx.stroke()
        ctx.globalAlpha=.86
        ctx.beginPath();ctx.arc(x,y,src<0?1:2.2,0,Math.PI*2);ctx.fillStyle=src<0?'#dcb1f4':'#d0fc38';ctx.fill()
      }
      id=requestAnimationFrame(animate)
    }
    id=requestAnimationFrame(animate)
    return ()=>cancelAnimationFrame(id)
  },[points,init,view,w,h,focus,selected,history,live,tick])
  const locate=(i:number)=>{
    const [a,b]=points[i],{z}=view
    if(Math.abs((a-.5)*w*z+view.x)>w*.42||Math.abs((b-.5)*h*z+view.y)>h*.42)setView({...view,x:(.5-a)*w*z,y:(.5-b)*h*z})
    select(i)
  }
  const position=([a,b]:number[])=>({left:at(a,w,view.x,view.z),top:at(b,h,view.y,view.z)})
  return <div className="network" data-testid="network">
    <canvas ref={stage} aria-label="Audience map. Select a point to inspect an agent. The trace tab also lists sample agents."
      onPointerDown={e=>{drag.current={x:e.clientX,y:e.clientY,cam:view};e.currentTarget.setPointerCapture(e.pointerId)}}
      onPointerMove={e=>{
        if(!drag.current)return
        const {x,y,cam}=drag.current
        const clamp=(v:number,span:number)=>Math.max(-span*.45*cam.z,Math.min(v,span*.45*cam.z))
        if(Math.hypot(e.clientX-x,e.clientY-y)>4)setView({...cam,x:clamp(cam.x+e.clientX-x,w),y:clamp(cam.y+e.clientY-y,h)})
      }}
      onPointerCancel={()=>drag.current=null}
      onPointerUp={e=>{
        const start=drag.current;drag.current=null
        if(!start||Math.hypot(e.clientX-start.x,e.clientY-start.y)>4)return
        const rect=e.currentTarget.getBoundingClientRect()
        let nearest=-1,dist=18**2
        points.forEach((p,i)=>{
          const {left,top}=position(p),d=(left+rect.left-e.clientX)**2+(top+rect.top-e.clientY)**2
          if(d<dist){dist=d;nearest=i}
        })
        select(nearest)
      }}/>
    <canvas ref={pulse} className="pulse" aria-hidden/>
    <div className="origin" style={position([.5,.496])}>{picture?<img src={picture} alt="Source frame"/>:<img src="/mark.svg" alt="Source"/>}</div>
    {init.labels.map((s,i)=><button key={s} className={'group-label '+(focus===i?'active':'')}
      onClick={()=>{select(-1);setFocus(i===focus?-1:i)}} style={position([centers[i][0],centers[i][1]+(i<2?-.185:i===3?.182:.185)])}>
      {s}{tick?.segments[i]&&<span>{n(tick.segments[i].reached)}</span>}
    </button>)}
    <div className="map-tools">
      <button className="icon" aria-label="Zoom in" onClick={()=>zoom(1.4)}><Plus/></button>
      <button className="icon" aria-label="Zoom out" onClick={()=>zoom(1/1.4)}><Minus/></button>
      <button className="icon" aria-label="Reset view" onClick={()=>{setView(home);setFocus(-1);select(-1)}}><Focus/></button>
    </div>
    {agent ? <Audit key={runId+'-'+selected+'-'+complete} init={init} runId={runId} complete={complete}
      selected={selected} locate={locate} log={log} detail={detail} colors={palette} through={tick?.tick??0}
      left={position(points[selected]).left>w*.54} close={()=>{select(-1);setFocus(-1)}}/> :
      group&&<div className="inspector">
      <div className="line space"><strong>{group.name}</strong>
        <button className="icon" aria-label="Close inspection" onClick={()=>{select(-1);setFocus(-1)}}><X/></button></div>
      <p>{n(group.population)} viewers</p><dl>
        <dt>Reached</dt><dd>{n(group.reached)}</dd><dt>Exposures</dt><dd>{n(group.exposures)}</dd>
        <dt>Watch rate</dt><dd>{ratio(group.watches,group.exposures)}</dd>
        <dt>Shares</dt><dd>{n(group.shares)}</dd>
      </dl>
    </div>}
  </div>
}

export function Legend(){
  return <div className="legend">{Object.entries(palette).map(([action,c])=><span key={action}><i style={{background:c}}/>{action}</span>)}</div>
}
