// A rotatable anatomical reference. Geometry and folds only. No functional map.
function renderer(canvas,bytes){
 const count=20484, vertices=new Int16Array(bytes,0,count*7),indices=new Uint16Array(bytes,count*14)
 const gl=canvas.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:false})
 if(!gl){
   const c=canvas.getContext('2d')
   return (a,b)=>{
     c.clearRect(0,0,canvas.width,canvas.height)
     let s=Math.min(canvas.width*.51,canvas.height*.63)/28000
     c.fillStyle='#ede1ff'
     for(let i=0;i<vertices.length;i+=7){
       const z=vertices[i]*Math.cos(a)-vertices[i+1]*Math.sin(a)
       const x=vertices[i]*Math.sin(a)+vertices[i+1]*Math.cos(a)
       const y=vertices[i+2]*Math.cos(b)-z*Math.sin(b)
       c.globalAlpha=Math.max(.05,vertices[i+6]/28000*(.52+z/50000))
       c.fillRect(canvas.width/2-x*s,canvas.height/2-y*s,Math.max(1,s*270),Math.max(1,s*270))
     }
   }
 }
 const program=gl.createProgram()
 function shader(type,source){
   const s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s)
   if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s))
   gl.attachShader(program,s)
 }
 shader(gl.VERTEX_SHADER,`
 attribute vec3 pos,norm;
 attribute float depth;
 uniform vec2 angle,scale;
 varying vec3 normal;
 varying float sulcus,dist;
 vec3 camera(vec3 v){
   float a=angle.x,b=angle.y;
   float x=-v.y*cos(a)-v.x*sin(a),z=v.x*cos(a)-v.y*sin(a);
   return vec3(x,v.z*cos(b)-z*sin(b),z*cos(b)+v.z*sin(b));
 }
 void main(){
   vec3 p=camera(pos/28000.);
   normal=camera(norm/28000.);sulcus=depth/28000.;dist=p.z;
   gl_Position=vec4(p.xy*scale,-p.z*.64,1.-.115*p.z);
   gl_PointSize=1.7;
 }`)
 shader(gl.FRAGMENT_SHADER,`
 precision mediump float;
 varying vec3 normal;
 varying float sulcus,dist;
 uniform float points;
 void main(){
   vec3 n=normalize(normal);
   float facing=max(.0,n.z);
   float light=max(0.,dot(n,normalize(vec3(-.43,.74,.45))));
   float rim=pow(1.-abs(n.z),2.2);
   float occ=smoothstep(.13,.9,sulcus);
   vec3 col=mix(vec3(.044,.035,.076),vec3(.71,.52,.93),(.16+.85*light)*(.13+.87*occ));
   col+=vec3(.37,.4,.51)*rim*(.48+occ*.62)+vec3(.5,.55,.67)*pow(light,7.)*occ;
   col+=vec3(.17,.16,.27)*max(n.x,0.)*occ;
   col*=.72+.48*dist;
   if(points>.5)col=mix(col,vec3(.94,.94,1.),.45*occ+.1);
   gl_FragColor=vec4(col,1.);
 }`)
 gl.linkProgram(program);gl.useProgram(program)
 gl.bindBuffer(gl.ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ARRAY_BUFFER,vertices,gl.STATIC_DRAW)
 for(const [name,size,offset] of [['pos',3,0],['norm',3,6],['depth',1,12]]){
   const id=gl.getAttribLocation(program,name);gl.enableVertexAttribArray(id);gl.vertexAttribPointer(id,size,gl.SHORT,false,14,offset)
 }
 gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,indices,gl.STATIC_DRAW)
 gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL)
 const loc=name=>gl.getUniformLocation(program,name),angle=loc('angle'),scale=loc('scale'),points=loc('points')
 return (a,b)=>{
   const w=canvas.width,h=canvas.height,s=Math.min(w*.52,h*.64)
   gl.viewport(0,0,w,h);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT)
   gl.uniform2f(angle,a,b);gl.uniform2f(scale,2*s/w,2*s/h)
   gl.uniform1f(points,0);gl.enable(gl.POLYGON_OFFSET_FILL);gl.polygonOffset(1,1)
   gl.drawElements(gl.TRIANGLES,indices.length,gl.UNSIGNED_SHORT,0)
   gl.disable(gl.POLYGON_OFFSET_FILL);gl.uniform1f(points,1);gl.drawArrays(gl.POINTS,0,count)
 }
}
customElements.define('cortex-view',class extends HTMLElement{
 connectedCallback(){
   const canvas=document.createElement('canvas')
   this.replaceChildren(canvas)
   this.tabIndex=0;this.setAttribute('role','group')
   this.setAttribute('aria-label','Cortical surface model. Drag or use arrow keys to rotate. Double click to reset.')
   let a=-.45,b=.38,grab=null,id,last=0,visible=true,render,manual=false,dirty=true
   const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
   const draw=now=>{
     if(!visible||!render)return
     const anim=!reduced&&!manual&&!this.hasAttribute('paused')
     if(anim)id=requestAnimationFrame(draw)
     if(!dirty&&now-last<38)return
     if(anim&&last)a+=Math.min(80,now-last)*.00028
     last=now;dirty=false;render(a,b)
   }
   const update=()=>{dirty=true;cancelAnimationFrame(id);draw(performance.now())}
   const resize=()=>{
     const d=Math.min(2,devicePixelRatio||1)
     canvas.width=Math.max(1,this.clientWidth*d);canvas.height=Math.max(1,this.clientHeight*d);update()
   }
   const reset=()=>{a=-.45;b=.38;manual=false;update()}
   const adjust=(x,y)=>{manual=true;a+=x;b=Math.min(1.55,Math.max(-1.55,b+y));update()}
   this.onpointerdown=e=>{grab=[e.clientX,e.clientY];this.setPointerCapture(e.pointerId)}
   this.onpointermove=e=>{if(!grab)return;adjust((grab[0]-e.clientX)*.01,(e.clientY-grab[1])*.009);grab=[e.clientX,e.clientY]}
   this.onpointerup=this.onpointercancel=()=>grab=null
   this.ondblclick=reset
   this.onkeydown=e=>{
     if(e.key==='Home')reset()
     else if(e.key.startsWith('Arrow'))adjust(({ArrowRight:-.18,ArrowLeft:.18})[e.key]||0,({ArrowUp:-.18,ArrowDown:.18})[e.key]||0)
     else return
     e.preventDefault()
   }
   const ro=new ResizeObserver(resize),io=new IntersectionObserver(([e])=>{visible=e.isIntersecting;last=0;update()}),mo=new MutationObserver(update)
   ro.observe(this);io.observe(this);mo.observe(this,{attributes:true,attributeFilter:['paused']})
   this.cleanup=()=>{visible=false;cancelAnimationFrame(id);io.disconnect();ro.disconnect();mo.disconnect()}
   fetch('/cortex.bin').then(r=>r.arrayBuffer()).then(bytes=>{
     if(!this.isConnected||canvas!==this.firstChild)return
     render=renderer(canvas,bytes);resize()
   }).catch(()=>{this.textContent='Anatomical view unavailable'})
 }
 disconnectedCallback(){this.cleanup?.()}
})
