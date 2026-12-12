import {useEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import {ArrowRight,ArrowUpRight,Minus,Plus,X} from 'lucide-react'
import './menu.css'

type Command=()=>void
type Props={close:Command,projects:Command,boards:Command,research:Command,atlas:Command,showcase:Command,upload:Command,sample:Command}
type Item=[string,Command|string]
export function Menu({close,projects,boards,research,atlas,showcase,upload,sample}:Props) {
  const ref=useRef<HTMLDialogElement>(null)
  const [expanded,setExpanded]=useState(-1)
  const sections:{label:string,items:Item[]}[]=[
    {label:'Product',items:[['Overview','#product'],['Live demo','#workflow'],['Campaign research','#use-cases'],['Edit a real example','/#edit'],['Render our film','/#film'],['Try a real video',showcase]]},
    {label:'Workspace',items:[['Projects',projects],['Reference boards',boards],['Import client feedback',()=>document.querySelector<HTMLButtonElement>('[aria-label="Import feedback"]')?.click()]]},
    {label:'Research',items:[['Research Lab',research],['Explore the data',atlas],['Search Oriane',sample],['Science and methods','/science']]},
    {label:'For agencies',items:[['Studio access','/agency'],['Free pricing','#pricing'],['Frequently asked questions','#faq']]}
  ]
  useEffect(()=>{
    const d=ref.current!
    d.showModal()
    return ()=>d.close()
  },[])
  function dismiss() {
    ref.current?.close()
    close()
  }
  function run(fn:Command){dismiss();fn()}
  return createPortal(<dialog className="vl-menu" ref={ref} aria-label="Main menu" data-testid="site-menu"
    onCancel={e=>{e.preventDefault();dismiss()}} onKeyDown={e=>e.stopPropagation()}>
    <div className="vm-shell">
      <div className="vm-top">
        <div className="identity"><img src="/mark.svg" alt=""/>VIRALITY LABS</div>
        <button className="vm-close" onClick={dismiss} aria-label="Close menu" autoFocus><X size={30}/></button>
      </div>
      <div className="vm-inner" role="navigation" aria-label="Main">
        {sections.map(({label,items},i)=>{
          const active=expanded===i
          return <section key={label}>
            <h2><button aria-expanded={active} aria-controls={'vm-links-'+i} onClick={()=>setExpanded(active?-1:i)}>
              {label}{active?<Minus/>:<Plus/>}
            </button></h2>
            <div className="vm-links" hidden={!active} id={'vm-links-'+i}>
              {items.map(([name,target])=>typeof target==='string'?
                <a key={name} href={target} onClick={()=>{dismiss();if(target==='/#edit'||target==='/#film')setTimeout(()=>window.dispatchEvent(new Event('start-trial')),0)}}>{name}{target.startsWith('/')?<ArrowUpRight/>:<ArrowRight/>}</a>:
                <button key={name} onClick={()=>run(target)}>{name}<ArrowRight/></button>)}
            </div>
          </section>
        })}
      </div>
      <div className="vm-end">
        <button className="vm-start" onClick={()=>run(upload)}>Upload video <ArrowUpRight size={20}/></button>
        <a href="#pricing" onClick={dismiss}>Pricing <span>Free</span></a>
        <a href="#faq" onClick={dismiss}>FAQ</a>
      </div>
    </div>
  </dialog>,document.body)
}
