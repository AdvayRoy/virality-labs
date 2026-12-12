const el=id=>document.getElementById(id),fmt=n=>n.toLocaleString('en-US'),rate=x=>(100*x).toFixed(2)+'%'
const read=url=>fetch(url).then(r=>r.json())
function choices(id,fn,start){
 const buttons=Array.from(el(id).children)
 buttons.forEach((b,i)=>b.onclick=()=>{buttons.forEach(c=>{c.classList.toggle('active',c===b);c.setAttribute('aria-pressed',String(c===b))});fn(i)})
 buttons[start].click()
}
read('runs.json').then(data=>{
 let mode=1,post,interval,hero=0
 const tick=el('tick'),pick=el('pick'),play=el('play')
 const row=(i)=>{const r=post.runs[mode===2?'double':'off'][i];return mode===1?r.base:r.test}
 function draw(){
 const i=+tick.value-1, r=row(i),base=post.runs.off[i].base,shift=r.reached-base.reached
 el('figures').innerHTML=[[r.reached,'Reached'],[r.social,'Peer views'],[shift,'vs standard']].map(([v,k])=>'<div><b>'+fmt(v)+'</b><small>'+k+'</small></div>').join('')
 el('chart').innerHTML=post.runs.off.map((s,j)=>'<i style="height:'+row(j).reached/100+'%;opacity:'+(j<=i?1:.15)+'"></i>').join('')
 el('progress').textContent='Step '+tick.value+' / 24 · Seed 42'
 el('trace').textContent=fmt(r.watches)+' watches + '+fmt(r.skips)+' skips across '+fmt(r.exposures)+' exposures, including repeats. '+fmt(r.shares)+' shares.'
 }
 function stop(){clearInterval(interval);interval=null;play.textContent='Replay'}
 play.onclick=()=>{if(interval)return stop();tick.value=1;draw();play.textContent='Pause';interval=setInterval(()=>{tick.value=+tick.value+1;draw();if(+tick.value===24)stop()},225)}
 tick.oninput=()=>{stop();draw()}
 function update(){const r=row(hero);el('reach').textContent=fmt(r.reached);el('watched').textContent=fmt(r.watches)+' watches'}
 data.clips.forEach((p,i)=>pick.add(new Option('@'+p.creator,i)))
 pick.onchange=()=>{post=data.clips[+pick.value];stop();tick.value=24;hero=0;el('source').href=post.url;el('who').textContent='Simulation · @'+post.creator;el('counts').textContent=fmt(post.views)+' views   ·   '+fmt(post.likes)+' likes   ·   '+fmt(post.shares)+' shares';draw();update()}
 pick.value=Math.floor(Math.random()*data.clips.length);pick.onchange()
 choices('modes',i=>{mode=i;draw();update()},1)
 if(!matchMedia('(prefers-reduced-motion: reduce)').matches)setInterval(()=>{hero=(hero+1)%24;update()},315)
 else {hero=23;update()}
})
const a=el('a'),b=el('b')
el('sync').onclick=()=>{a.currentTime=b.currentTime=0;b.muted=true;Promise.all([a.play(),b.play()]).catch(()=>{el('sync').textContent='Use video controls'})}
read('research/launch-edit.json').then(({results})=>choices('tests',i=>{
 const s=results.cases.find(c=>c.id===['baseline','no_opening','reverse_opening'][i]).target
 el('delta').textContent=(s.delta_pp>0?'+':'')+s.delta_pp.toFixed(2)+' pp'
 el('outcome').textContent=rate(s.original)+' → '+rate(s.revised)+' · Edit ahead in '+s.wins+' of '+s.seeds+' pairs'
},0))
