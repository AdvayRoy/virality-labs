import {useEffect,useRef} from "react"

// A toroidal surface for the cover. The audience map in Network.tsx is separate
// and draws only agents and interactions supplied by the simulation.
export function Emblem(){
  const ref=useRef<HTMLCanvasElement>(null)
  useEffect(()=>{
    const canvas=ref.current!,ctx=canvas.getContext('2d')!
    const reduce=matchMedia('(prefers-reduced-motion: reduce)')
    let id=0,last=-100,w=0,h=0,u=0,v=0,mx=0,my=0
    const rows=260,cols=104,pi=Math.PI,cos=Math.cos,sin=Math.sin
    const lookup=Array.from({length:rows},(_,i)=>{
      const a=i/rows*2*pi
      return {a,c:cos(a),s:sin(a)}
    })
    const contour=Array.from({length:cols},(_,i)=>({c:cos(i*2*pi/cols),s:sin(i*2*pi/cols)}))
    const palette=Array.from({length:64},(_,k)=>{
      const f=k/63
      return 'rgba('+Math.min(255,95+230*f)+','+(29+53*f+155*f**5)+','+(14+32*f+175*f**5)+','+(.32+.66*f)+')'
    })
    const buckets=palette.map(()=>[] as number[])
    const draw=(now:number)=>{
      if(!reduce.matches)id=requestAnimationFrame(draw)
      if((now-last<40&&!reduce.matches)||!w||!h)return
      last=now
      u+=(mx-u)*.052;v+=(my-v)*.052
      const t=reduce.matches?0:now*.00028
      const ax=.79+.17*sin(.7*t)+v*.31,az=-.77+.11*sin(t)+u*.4
      const cx=cos(ax),sx=sin(ax),cz=cos(az),sz=sin(az),scale=Math.min(w,h)*.35
      ctx.clearRect(0,0,w,h)
      for(const bucket of buckets)bucket.length=0
      let left=Infinity,right=-Infinity,top=Infinity,bottom=-Infinity
      for(const {a,c,s} of lookup){
        const phase=a*3+t*.9,depth=.19*sin(phase)+.062*sin(a*5-t)
        const ring=1+.09*cos(phase),width=.33+.08*sin(phase),twist=a*1.5-t*.23
        const si=sin(twist),co=cos(twist)
        for(let j=0;j<cols;j++){
          const {c:b,s:d}=contour[j],r=ring+width*(1.45*co*b-.66*si*d)
          const x=r*c,y=r*s,z=depth+width*(1.45*si*b+.66*co*d)
          const yp=cx*y-sx*z,zp=sx*y+cx*z,p=scale/(1-zp*.148)
          const tx=(cz*x-sz*yp)*p+w*.49,ty=(sz*x+cz*yp)*p+h*.51
          left=Math.min(left,tx);right=Math.max(right,tx);top=Math.min(top,ty);bottom=Math.max(bottom,ty)
          const light=Math.max(0,Math.min(1,.44+.28*zp+.16*(si*b+co*d)+.13*cos(phase+.18*j)+(j%16===0?.16:0)))
          buckets[Math.floor(light*63)].push(tx,ty)
        }
      }
      // Fit the entire moving surface, including the nearest projected lobe.
      const fit=Math.min(1.05,w*.75/(right-left),h*.86/(bottom-top))
      ctx.save()
      ctx.translate(w*.49,h*.48)
      ctx.scale(fit,fit)
      ctx.translate(-(left+right)/2,-(top+bottom)/2)
      ctx.globalCompositeOperation='lighter'
      for(let k=0;k<buckets.length;k++){
        const points=buckets[k]
        ctx.fillStyle=palette[k]
        const size=Math.max(.72,scale/235)*(.6+k*.018)
        for(let j=0;j<points.length;j+=2)ctx.fillRect(points[j],points[j+1],size,size)
      }
      ctx.restore()
    }
    const resize=new ResizeObserver(()=>{
      const d=Math.min(2,devicePixelRatio||1)
      w=canvas.clientWidth;h=canvas.clientHeight
      canvas.width=w*d;canvas.height=h*d;ctx.setTransform(d,0,0,d,0,0)
      if(reduce.matches)draw(0)
    })
    resize.observe(canvas)
    const move=(e:PointerEvent)=>{mx=e.clientX/innerWidth-.5;my=e.clientY/innerHeight-.5}
    window.addEventListener('pointermove',move)
    if(!reduce.matches)id=requestAnimationFrame(draw)
    return ()=>{cancelAnimationFrame(id);resize.disconnect();window.removeEventListener('pointermove',move)}
  },[])
  return <canvas ref={ref} aria-hidden className="emblem"/>
}
