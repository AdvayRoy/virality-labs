import {useRef} from 'react'
import {Upload} from 'lucide-react'
export function AddCut({attach,busy}:{attach:(f:File)=>void,busy:boolean}){
  const input=useRef<HTMLInputElement>(null)
  return <>
    <input type="file" accept=".mp4,.mov,video/mp4,video/quicktime" hidden ref={input} data-testid="manual-file" onChange={event=>{
      const f=event.target.files?.[0]
      event.target.value=''
      if(f)attach(f)
    }}/>
    <button className="ghost stretch" title="Compare your own MP4 or MOV against the original" disabled={busy} onClick={()=>input.current?.click()}><Upload size={14}/>Upload cut B</button>
  </>
}
