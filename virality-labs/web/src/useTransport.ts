import {useEffect,useRef,useState} from 'react'
import {duration,total,type Clip} from './sequence'

const origin='https://www.tiktok.com'
export function useTransport(items:Clip[],remote:boolean,loop=false){
  const looping=useRef(loop)
  looping.current=loop
  const video=useRef<HTMLVideoElement>(null),frame=useRef<HTMLIFrameElement>(null)
  const ready=useRef(false),pending=useRef<number|null>(null),playing=useRef(false)
  const [mounted,mount]=useState(false),[message,report]=useState('')
  const [state,set]=useState({i:0,time:items[0].start,play:false})
  const current=useRef(state),sequence=useRef(items)
  sequence.current=items
  const update=(s:typeof state)=>{current.current=s;set(s)}
  const send=(type:string,value?:number)=>frame.current?.contentWindow?.postMessage({'x-tiktok-player':true,type,value},origin)
  function cue(index:number,at:number,play=false,list=sequence.current){
    const item=list[index]
    if(!item)return
    const t=Math.min(item.end,Math.max(at,item.start))
    update({i:index,time:t,play})
    report('')
    if(remote){
      pending.current=t
      if(!ready.current){if(play)mount(true);return}
      send('seekTo',t);send(play?'play':'pause')
    }else if(video.current){
      const v=video.current
      v.currentTime=t;v.playbackRate=item.speed
      if(play)void v.play().catch(e=>{if(e.name!=='AbortError'){report('Press play again to resume playback.');pause()}})
      else v.pause()
    }
  }
  function pause(){
    update({...current.current,play:false})
    video.current?.pause()
    send('pause')
  }
  function toggle(){
    const {i,time,play}=current.current
    if(play)return pause()
    if(time>=sequence.current[i].end-.005){
      const next=(i+1)%sequence.current.length
      return cue(next,sequence.current[next].start,true)
    }
    cue(i,time,true)
  }
  function seek(t:number){
    const list=sequence.current
    for(let i=0;i<list.length;i++){
      if(t<duration(list[i])||i===list.length-1)return cue(i,list[i].start+t*list[i].speed)
      t-=duration(list[i])
    }
  }
  useEffect(()=>{
    let raf=0,stopAt=0
    function advance(){
      const {i,play}=current.current,list=sequence.current
      if(!play)return
      if(i+1<list.length)cue(i+1,list[i+1].start,true)
      else if(looping.current)cue(0,list[0].start,true)
      else{
        update({i,time:list[i].end,play:false})
        video.current?.pause();send('pause')
      }
    }
    function follow(t:number){
      const {i,play}=current.current,clip=sequence.current[i]
      if(!play||!clip||!Number.isFinite(t))return
      if(t>=clip.end-.006)return advance()
      update({i,time:Math.max(clip.start,t),play:true})
      if(remote&&playing.current&&clip.end-t<.8){
        window.clearTimeout(stopAt)
        stopAt=window.setTimeout(()=>{if(current.current.i===i&&playing.current&&pending.current===null)advance()},(clip.end-t)*1000)
      }
    }
    function tick(){
      const v=video.current
      if(v&&!v.seeking&&current.current.play){
        if(v.ended)advance()
        else if(!v.paused)follow(v.currentTime)
      }
      raf=requestAnimationFrame(tick)
    }
    function onMessage(e:MessageEvent){
      if(e.origin!==origin||e.source!==frame.current?.contentWindow||e.data?.['x-tiktok-player']!==true)return
      const {type,value}=e.data
      if(type==='onPlayerReady'){
        ready.current=true
        const {i,time,play}=current.current
        cue(i,time,play)
      }
      if(type==='onPlayerError'||type==='onError'){pause();report('Player unavailable. Use the indexed text or open the original.')}
      if(!ready.current)return
      if(type==='onStateChange'){
        playing.current=value===1
        if(!playing.current)window.clearTimeout(stopAt)
        if(value===0&&pending.current===null)advance()
        else if(value===2&&pending.current===null)update({...current.current,play:false})
        else if(value===1&&pending.current===null)update({...current.current,play:true})
      }
      if(type==='onCurrentTime'&&Number.isFinite(value?.currentTime)){
        const t=value.currentTime
        if(pending.current!==null&&Math.abs(t-pending.current)>1.1)return
        pending.current=null
        window.clearTimeout(stopAt)
        follow(t)
      }
    }
    if(remote)window.addEventListener('message',onMessage)
    else tick()
    return ()=>{cancelAnimationFrame(raf);window.clearTimeout(stopAt);window.removeEventListener('message',onMessage)}
  },[])
  useEffect(()=>{
    if(mounted){
      const timer=setTimeout(()=>{if(!ready.current)report('Press play inside TikTok, or open the original post.')},9000)
      return ()=>clearTimeout(timer)
    }
  },[mounted])
  const {i,time,play}=state
  const pos=total(items.slice(0,i))+(time-items[i].start)/items[i].speed
  return {video,frame,mounted,play,message,i,time,pos,toggle,cue,seek}
}
