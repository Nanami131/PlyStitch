"use strict";
const el=id=>document.getElementById(id), clamp=(x,a,b)=>Math.min(b,Math.max(a,x));
function unpack(data,Type){
 const text=data.replaceAll("_l","a").replaceAll("_u","A").replaceAll("_s","/").replaceAll("_p","+");
 const decoded=atob(text), bytes=new Uint8Array(decoded.length);
 for(let i=0;i<bytes.length;i++)bytes[i]=decoded.charCodeAt(i);
 return new Type(bytes.buffer);
}
let page=-1,r,grid,ct,rim,current,historyStack=[],armed=false,x0,y0,z,hide=false;
const keys=["Input","main","Koiter","RimFit","Koiter+RimFit","Geometry","v0.1","Reference","PlyStitch"];
const display={"v0.1":"PlyStitch 0.1","PlyStitch":"PlyStitch 0.2","main":"VC main","Koiter":"Koiter #3090","Geometry":"Bend only","Reference":"Hidden reference"};
const drafts=new Map(), decisions=new Map();
let restoredEdit=false;
let risk=[],spots=[],spot=-1,warningCount=0,timer=null;
function stopSweep(){
 if(timer!==null)clearInterval(timer);
 timer=null;el("play").textContent="▶ Sweep";
}
function sweep(){
 if(!grid||timer!==null){stopSweep();return}
 const low=Math.max(r.origin[0],z-10), high=Math.min(r.origin[0]+r.shape[0]-1,z+10);
 let direction=1;
 el("play").textContent="Ⅱ Pause";
 timer=setInterval(()=>{
  if(z>=high)direction=-1;
  if(z<=low)direction=1;
  move(direction);
 },160);
}
function inspect(q){
 const flagged=[];
 risk=new Uint8Array(rim.length);warningCount=0;
 let dark=0, shifted=0;
 for(let j=0;j<rim.length;j++){
  if(!rim[j])continue;
  const k=j*3,x=q[k],y=q[k+1],zz=q[k+2],col=j%r.w;
  const s=read(x,y,zz);
  const gap=Math.hypot(x-grid.Geometry[k],y-grid.Geometry[k+1],zz-grid.Geometry[k+2]);
  const dim=s<r.threshold;
  let irregular=false;
  for(const neighbor of [j-r.w,j+r.w,col?j-1:-1,col<r.w-1?j+1:-1]){
   if(neighbor<0||neighbor>=rim.length)continue;
   const b=neighbor*3,len=Math.hypot(x-q[b],y-q[b+1],zz-q[b+2]);
   if(len<.75||len>4)irregular=true;
  }
  if(dim)dark++;
  if(irregular)warningCount++;
  if(gap>2)shifted++;
  if(!dim&&!irregular&&gap<=2)continue;
  risk[j]=irregular||dim?2:1;
  flagged.push({j,row:Math.floor(j/r.w),col,s,gap,irregular,dim,
   priority:(irregular?4:0)+(dim?2-s/Math.max(.001,r.threshold):0)+Math.min(1,gap/6)});
 }
 spots=[];
 for(const hit of flagged.sort((a,b)=>b.priority-a.priority)){
  if(spots.every(h=>(h.row-hit.row)**2+(h.col-hit.col)**2>=64))spots.push(hit);
  if(spots.length===24)break;
 }
 el("sum").textContent="Dark "+dark+" / "+r.n+" · "+(100*dark/r.n).toFixed(1)+"%   ·   Shifted "+shifted;
 el("warning").textContent=warningCount?warningCount+" edge alerts":r.warning?"Inspect dense faces":"";
 el("risktext").textContent=r.step===1?"":("Original proposal   "+(100*r.dark/r.n).toFixed(1)+"% dense → "+(100*r.after/r.n).toFixed(1)+"% native dark");
 el("hot").disabled=!spots.length;
}
function nextSpot(){
 if(!grid||!spots.length)return;
 stopSweep();spot=(spot+1)%spots.length;
 const h=spots[spot],q=shown(),k=3*h.j;
 x0=q[k];y0=q[k+1];z=Math.round(q[k+2]);
 el("zoom").value="2.6";el("heat").checked=true;el("lines").checked=true;
 draw();
 el("msg").textContent="Spot "+(spot+1)+" / "+spots.length+"   ·   row "+h.row+", column "+h.col+
 "   ·   CT "+h.s.toFixed(1)+" (rim P10 "+r.threshold.toFixed(1)+")   ·   shift "+h.gap.toFixed(2)+" vx"+(h.irregular?"   ·   irregular edge":"");
}
function remember(){
 if(!grid)return;
 if(restoredEdit||historyStack.length||el("mix").value!=="100"){
  drafts.set(page,{points:current,restored:restoredEdit,history:historyStack.slice(),mix:el("mix").value});
 }else drafts.delete(page);
}
function reviewStatus(){
 const state=decisions.get(page)?.decision;
 el("choices").hidden=!r.roi;
 el("decision").textContent=state==="keep"?"Kept":state==="open"?"Left open":"Unreviewed";
 el("keep").classList.toggle("on",state==="keep");
 el("open").classList.toggle("on",state==="open");
 el("clear").disabled=!state;
 const n=records.filter(a=>a.roi).length,kept=[...decisions.values()].filter(d=>d.decision==="keep").length;
 el("progress").textContent=(page+1)+" / "+records.length+(n?"    ·    "+decisions.size+" of "+n+" gaps reviewed":"");
 el("bundle").disabled=!decisions.size;
 el("bundle").textContent="Save review · "+kept+" kept ↓";
 el("pending").disabled=decisions.size>=n;
 el("triage").disabled=n===0||decisions.size===n;
}
function decide(choice){
 if(!grid||!r.roi)return;
 if(!choice)decisions.delete(page);
 else decisions.set(page,{segment:r.sid,k:r.k,decision:choice,parent:r.parent,source:r.source,
   ...(choice==="keep"?JSON.parse(recipe()):{})});
 reviewStatus();
}
function packet(){
 return JSON.stringify({format:"PlyStitch-2",decisions:[...decisions.values()]});
}
function restore(text){
 const data=JSON.parse(text),restored=new Map(),points=new Map();
 if(data.format!=="PlyStitch-2"||!Array.isArray(data.decisions)||!data.decisions.length)throw Error("Select a saved review.");
 remember();
 if(decisions.size||drafts.size)throw Error("Open a fresh copy of this page to resume. Your current work is unchanged.");
 for(const entry of data.decisions){
  const i=records.findIndex(a=>a.roi&&a.sid===entry.segment&&a.k===entry.k),item=records[i];
  if(!item||entry.source!==item.source||entry.parent!==item.parent||restored.has(i))throw Error("This review belongs to a different queue.");
  if(entry.decision==="keep"){
   if(entry.step!==item.step||JSON.stringify(entry.roi)!==JSON.stringify(item.roi)||
      entry.xyz?.length!==item.h||entry.xyz.some(row=>row.length!==item.w||row.some(p=>p.length!==3||p.some(x=>!Number.isFinite(x)||x<0))))throw Error("Check the saved grid.");
   const xyz=Float32Array.from(entry.xyz.flat(2));
   if(xyz.some((v,j)=>v<item.origin[2-j%3]||v>item.origin[2-j%3]+item.shape[2-j%3]-1))throw Error("Saved grid outside CT.");
   points.set(i,xyz);
  }else if(entry.decision!=="open")throw Error("Unknown choice.");
  restored.set(i,entry);
 }
 for(const [i,item] of restored)decisions.set(i,item);
 for(const [i,xyz] of points)drafts.set(i,{points:xyz,history:[],mix:"100",restored:true});
 grid=null;
 select(restored.keys().next().value);
}
function nextPending(flagged){
 if(!grid)return;
 const candidates=records.map((item,i)=>({item,i})).filter(a=>a.item.roi&&!decisions.has(a.i));
 if(!candidates.length){el("msg").textContent="Every gap has a decision. Save your review.";return}
 const distance=i=>(i-page+records.length)%records.length||records.length;
 const priority=a=>a.item.priority;
 candidates.sort((a,b)=>flagged?priority(b)-priority(a):distance(a.i)-distance(b.i));
 const target=candidates[0];
 if(target.i!==page)select(target.i);
 else nextSpot();
}
function select(i){
 stopSweep();remember();spot=-1;
 page=(i+records.length)%records.length;
 el("pick").value=page;
 el("note").textContent="Loading local CT…";
 grid=null;
 for(const key of ["recipe","download","nudge","reset","undo","mix","keep","open","clear","hot","play","pending"])el(key).disabled=true;
 const s=document.createElement("script");
 s.src="slices/"+page+".js";
 s.onerror=()=>el("note").textContent="Keep the slices folder beside review.html. Extract the full archive first.";
 s.onload=()=>s.remove();
 document.body.appendChild(s);
}
function openRecord(index,data){
 if(index!==page)return;
 r=records[page];
 ct=unpack(data.ct,Uint8Array);rim=unpack(data.rim,Float32Array);
 grid=Object.fromEntries(Object.entries(data.grids).map(([k,v])=>[k,unpack(v,Float32Array)]));
 el("method").replaceChildren(...keys.filter(k=>grid[k]).map(k=>new Option(display[k]||k,k)));
 el("method").value=r.first;
 el("info").textContent=r.title+"   ·   "+r.n.toLocaleString()+" proposed nodes"+(r.step>1?"  /  "+r.nodes+" native":"")+"   ·   Queue score "+(100*r.priority).toFixed(1)+"%";
 el("note").textContent=r.note;
 el("tag").textContent=r.tag;
 el("z").min=r.origin[0]; el("z").max=r.origin[0]+r.shape[0]-1;
 el("refbox").hidden=!grid.Reference;el("truth").checked=false;
 el("recipe").hidden=!r.roi;
 el("nativebox").hidden=r.step===1;el("native").checked=false;
 for(const k of ["recipe","download","nudge","reset","mix","keep","open","play"])el(k).disabled=false;
 el("mix").value=100;
 home();
 const draft=drafts.get(page);
 armed=false;
 el("mix").value=draft?.mix||"100";
 current=draft?.points||grid.PlyStitch.slice();
 restoredEdit=!!draft?.restored&&current.some((x,i)=>x!==grid.PlyStitch[i]);
 if(restoredEdit&&current.some((x,i)=>!rim[Math.floor(i/3)]&&x!==grid.Input[i])){
  decisions.delete(page);drafts.delete(page);restoredEdit=false;current=grid.PlyStitch.slice();
  el("note").textContent="Saved boundary mismatch. This repair was dropped.";
 }
 historyStack=draft?.history.slice()||[];
 draw();
}
function home(){
 if(!grid)return;
 [x0,y0]=r.center; z=r.z; el("zoom").value="1";el("z").value=z;
}
function brightness(value){
 return clamp((value-r.lo)*245/(r.hi-r.lo)+5,0,255);
}
function read(x,y,z){
 x-=r.origin[2]; y-=r.origin[1]; z-=r.origin[0];
 const [D,H,W]=r.shape, a=Math.floor(x),b=Math.floor(y),c=Math.floor(z);
 if(a<0||b<0||c<0||a+1>=W||b+1>=H||c+1>=D)return 0;
 const s=W*H, k=c*s+b*W+a, u=x-a,v=y-b,w=z-c;
 return ((ct[k]*(1-u)+ct[k+1]*u)*(1-v)+(ct[k+W]*(1-u)+ct[k+W+1]*u)*v)*(1-w)
       +((ct[k+s]*(1-u)+ct[k+s+1]*u)*(1-v)+(ct[k+s+W]*(1-u)+ct[k+s+W+1]*u)*v)*w;
}
function pixel(data,k,c){data[k]=data[k+1]=data[k+2]=c;data[k+3]=255}
function uv(id,p){
 const a=el(id),ctx=a.getContext("2d"),W=a.width,H=a.height,img=ctx.createImageData(W,H),data=img.data;
 const f=Math.min((W-6)/(r.w-1),(H-6)/(r.h-1)),x=(W-f*(r.w-1))/2,y=(H-f*(r.h-1))/2;
 a.map=[f,x,y];
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){
  let u=(i-x)/f,v=(j-y)/f;
  const c=Math.floor(u),b=Math.floor(v);
  if(c<0||b<0||c>=r.w-1||b>=r.h-1)continue;
  u-=c;v-=b;
  const q=b*r.w+c;
  let A=q*3,B=A+3,C=A+3*r.w;
  if(u+v>1){A+=3*(1+r.w);[B,C]=[C,B];u=1-u;v=1-v;}
  if(p[A]<0||p[B]<0||p[C]<0)continue;
  const t=1-u-v;
  pixel(data,4*(j*W+i),brightness(read(p[A]*t+p[B]*u+p[C]*v,p[A+1]*t+p[B+1]*u+p[C+1]*v,p[A+2]*t+p[B+2]*u+p[C+2]*v)));
 }
 ctx.putImageData(img,0,0);
 if(!el("lines").checked||hide)return;
 if(id==="ub"&&el("heat").checked){
  for(let j=0;j<risk.length;j++){
   if(!risk[j])continue;
   ctx.fillStyle=risk[j]===2?"#ff635cad":"#ffc86d99";
   ctx.fillRect(x+f*(j%r.w)-f/2,y+f*Math.floor(j/r.w)-f/2,f+.25,f+.25);
  }
 }
 ctx.fillStyle="#ffca78";
 for(let k=0;k<rim.length;k++)if(rim[k]===1&&k%3!==0)ctx.fillRect(x+f*(k%r.w)-1,y+f*Math.floor(k/r.w)-1,2.4,2.4);
 ctx.lineWidth=1.5;ctx.strokeStyle="white";ctx.beginPath();
 sections(p,(a,b)=>{ctx.moveTo(x+a.u*f,y+a.v*f);ctx.lineTo(x+b.u*f,y+b.v*f)});
 ctx.stroke();
}
function sections(p,callback){
 function edge(a,b){
  const t=(z-p[3*a+2])/(p[3*b+2]-p[3*a+2]),s=1-t;
  return {x:p[3*a]*s+p[3*b]*t,y:p[3*a+1]*s+p[3*b+1]*t,u:a%r.w*s+b%r.w*t,v:Math.floor(a/r.w)*s+Math.floor(b/r.w)*t};
 }
 function tri(a,b,c){
  if(p[3*a]<0||p[3*b]<0||p[3*c]<0)return;
  const i=p[3*a+2]>z,j=p[3*b+2]>z,k=p[3*c+2]>z;
  if(i===j&&i===k)return;
  if(i===j)callback(edge(c,a),edge(c,b));
  else if(i===k)callback(edge(b,a),edge(b,c));
  else callback(edge(a,b),edge(a,c));
 }
 for(let j=0;j<r.h-1;j++)for(let i=0;i<r.w-1;i++){
  const a=j*r.w+i;tri(a,a+1,a+r.w);tri(a+1+r.w,a+r.w,a+1);
 }
}
function xy(id,p,color){
 const a=el(id),ctx=a.getContext("2d"),W=a.width,H=a.height,img=ctx.createImageData(W,H),data=img.data;
 const f=W*Number(el("zoom").value)/Math.min(Math.max(r.shape[2],r.shape[1]*W/H),205);
 const left=x0-W/(2*f),top=y0-H/(2*f);
 a.map=[f,left,top];
 for(let j=0;j<H;j++)for(let i=0;i<W;i++){
  const x=Math.round(left+i/f)-r.origin[2],y=Math.round(top+j/f)-r.origin[1];
  if(x>=0&&x<r.shape[2]&&y>=0&&y<r.shape[1])pixel(data,4*(j*W+i),brightness(ct[((z-r.origin[0])*r.shape[1]+y)*r.shape[2]+x]));
 }
 ctx.putImageData(img,0,0);
 if(hide||!el("lines").checked)return;
 function plot(q,col,dash){
  ctx.strokeStyle=col;ctx.lineWidth=2.6;ctx.lineCap="round";ctx.beginPath();
  sections(q,(a,b)=>{if(dash&&Math.floor(a.u+a.v)%3===0)return;ctx.moveTo((a.x-left)*f,(a.y-top)*f);ctx.lineTo((b.x-left)*f,(b.y-top)*f)});
  ctx.stroke();
 }
 plot(p,color,false);
 if(id==="xb"&&el("heat").checked){
  for(let j=0;j<risk.length;j++){
   const k=3*j;
   if(!risk[j]||Math.abs(p[k+2]-z)>1.1)continue;
   ctx.fillStyle=risk[j]===2?"#ff7365":"#ffc86d";
   ctx.fillRect((p[k]-left)*f-3,(p[k+1]-top)*f-3,6,6);
  }
 }
 if(grid.Reference&&el("truth").checked)plot(grid.Reference,"#ff76ba",true);
 ctx.fillStyle="#f4f4f4";ctx.fillRect(22,H-24,10*f,3);ctx.font="18px monospace";ctx.fillText("10 vx",22,H-34);
}
function stats(method){
 if(method==="Input")return "Gap open · observed grid only";
 if(method==="Reference")return "Withheld geometry · evaluation only";
 let m=(r.metrics||{})[method];
 if(!m)return "Proposed geometry · no reference surface";
 if(m.rmse!=null)return "RMSE "+m.rmse.toFixed(3)+" vx   ·   "+m.gt4+" above 4 vx";
 return "CT below rim P10   "+m.dark.toFixed(1)+"%"+(m.m7==null?"":"   ·   m7 ≥ 128   "+m.m7.toFixed(1)+"%")+"   ·   proxies only";
}
function shown(surface=current){
 if(!el("native").checked||r.step===1)return surface;
 const q=new Float32Array(surface.length),s=r.step;
 for(let j=0;j<r.h;j++)for(let i=0;i<r.w;i++){
  const y=Math.min(j-j%s,r.h-1-s),x=Math.min(i-i%s,r.w-1-s);
  const u=(i-x)/s,v=(j-y)/s;
  for(let k=0;k<3;k++){
   const a=(y*r.w+x)*3+k,b=a+s*3,c=a+s*r.w*3,d=c+s*3;
   q[3*(j*r.w+i)+k]=(1-v)*((1-u)*surface[a]+u*surface[b])+v*((1-u)*surface[c]+u*surface[d]);
  }
 }
 return q;
}
function jump(){
 if(!grid)return;
 stopSweep();const other=shown(grid[el("method").value]),q=shown();
 let best=-1,at=0;
 for(let j=0;j<rim.length;j++){
  const i=j*3;
  if(!rim[j]||other[i]<0)continue;
  const d=Math.hypot(q[i]-other[i],q[i+1]-other[i+1],q[i+2]-other[i+2]);
  if(d>best){best=d;at=i}
 }
 if(best<0)return;
 x0=q[at];y0=q[at+1];z=Math.round(q[at+2]);
 el("zoom").value="1.6";draw();
 el("msg").textContent="Largest XYZ difference "+best.toFixed(2)+" voxels at row "+Math.floor(at/3/r.w)+", column "+(at/3%r.w)+". Inspect this point across adjacent sections."+(r.warning?" Check compressed or folded faces.":"");
}
function draw(){
 if(!grid)return;
 const method=el("method").value;
 el("depth").textContent="Z "+z;el("z").value=z;
 el("undo").disabled=!historyStack.length;
 el("nudge").classList.toggle("on",armed);
 el("nudge").textContent=armed?"Cancel correction":"Place correction";
 el("percent").textContent=el("mix").value+"%";
 el("title").textContent=restoredEdit||historyStack.length||el("mix").value!=="100"?"Edited proposal":"PlyStitch 0.2";
 el("sa").textContent=stats(method);
 el("sb").textContent=restoredEdit||historyStack.length||el("mix").value!=="100"?"Manual adjustment · inspect nearby sections":stats("PlyStitch");
 const q=shown(),native=el("native").checked;
 const comparison=method==="Input"?grid.Input:shown(grid[method]);
 inspect(q);reviewStatus();
 el("nudge").disabled=el("download").disabled=native;
 el("diff").disabled=method==="Input";
 if(native){
  el("title").textContent="Native merge preview";
  el("sa").textContent=method==="Input"?"Original opening":"Same native spacing · bilinear interpolation";
  el("sb").textContent="Bilinear through retained knots · save a merge file to keep this edit";
 }
 uv("ua",comparison);uv("ub",q);
 xy("xa",comparison,"#ffbd66");xy("xb",q,"#6dffcf");
 el("msg").textContent=armed?"Click the target within 7 voxels of the repair in the right CT panel.":r.warning?"Review carefully. An unusually short, stretched or folded face was detected.":"";
}
function reset(){
 if(!grid)return;
 decisions.delete(page);restoredEdit=false;stopSweep();spot=-1;historyStack=[];armed=false;
 const t=Number(el("mix").value)/100;
 current=grid.PlyStitch.map((v,i)=>t*v+(1-t)*grid.Geometry[i]);
 draw();
}
function pos(e){
 const c=e.currentTarget,b=c.getBoundingClientRect();
 return [(e.clientX-b.left)*c.width/b.width,(e.clientY-b.top)*c.height/b.height];
}
function centerSurface(e){
 stopSweep();
 if(!grid)return;
 const [x,y]=pos(e),[f,l,t]=e.currentTarget.map;
 const u=clamp(Math.round((x-l)/f),0,r.w-1),v=clamp(Math.round((y-t)/f),0,r.h-1);
 const k=(v*r.w+u)*3;
 const q=shown();x0=q[k];y0=q[k+1];z=Math.round(q[k+2]);draw();
}
function correct(e){
 stopSweep();
 if(!grid)return;
 const [a,b]=pos(e),[f,left,top]=e.currentTarget.map;
 const x=left+a/f,y=top+b/f;
 if(!armed){x0=x;y0=y;draw();return}
 let d=7,anchor;
 sections(current,(p,q)=>{
  const dx=q.x-p.x,dy=q.y-p.y;
  const t=clamp(((x-p.x)*dx+(y-p.y)*dy)/Math.max(1e-9,dx*dx+dy*dy),0,1);
  const u=p.u+t*(q.u-p.u),v=p.v+t*(q.v-p.v),ex=x-p.x-t*dx,ey=y-p.y-t*dy;
  const dist=Math.hypot(ex,ey);
  if(rim[Math.round(v)*r.w+Math.round(u)]>2&&dist<d){d=dist;anchor={u,v,ex,ey}}
 });
 if(!anchor){el("msg").textContent="No editable trace nearby. Click closer to the middle of the repaired trace.";return}
 const next=current.slice();
 for(let j=0;j<rim.length;j++){
  if(!rim[j])continue;
  const dist2=(anchor.u-j%r.w)**2+(anchor.v-Math.floor(j/r.w))**2;
  const w=Math.exp(-dist2/98)*Math.min(1,rim[j]/5);
  next[3*j]+=anchor.ex*w;next[3*j+1]+=anchor.ey*w;
  for(let k=0;k<2;k++)if(next[3*j+k]<r.origin[2-k]||next[3*j+k]>r.origin[2-k]+r.shape[2-k]-1){el("msg").textContent="Move outside the CT box. Try a smaller correction.";return}
 }
 decisions.delete(page);spot=-1;historyStack.push(current);current=next;armed=false;draw();
}
function tiff(channel){
 const size=4*r.h*r.w;
 const entries=[[256,4,r.w],[257,4,r.h],[258,3,32],[259,3,1],[262,3,1],[273,4,0],[277,3,1],[278,4,r.h],[279,4,size],[284,3,1],[339,3,3]];
 const start=8+2+12*entries.length+4;
 entries[5][2]=start;
 const a=new Uint8Array(start+size),d=new DataView(a.buffer);
 d.setUint16(0,0x4949,true);d.setUint16(2,42,true);d.setUint32(4,8,true);d.setUint16(8,entries.length,true);
 entries.forEach(([tag,type,val],i)=>{
  const k=10+12*i;
  d.setUint16(k,tag,true);d.setUint16(k+2,type,true);d.setUint32(k+4,1,true);d.setUint32(k+8,val,true);
 });
 for(let i=0;i<r.w*r.h;i++)d.setFloat32(start+4*i,current[3*i+channel],true);
 return a;
}
function crc(bytes){
 let c=0xffffffff;
 for(const v of bytes){c^=v;for(let i=0;i<8;i++)c=(c>>>1)^((c&1)?0xedb88320:0)}
 return (c^0xffffffff)>>>0;
}
function archive(){
 const encoder=new TextEncoder();
 const id=crypto.randomUUID?crypto.randomUUID():"ply-"+Date.now();
 const bbox=[[Infinity,Infinity,Infinity],[-Infinity,-Infinity,-Infinity]];
 current.forEach((x,i)=>{const k=i%3;bbox[0][k]=Math.min(x,bbox[0][k]);bbox[1][k]=Math.max(x,bbox[1][k])});
 const files={"x.tif":tiff(0),"y.tif":tiff(1),"z.tif":tiff(2),
 "meta.json":encoder.encode(JSON.stringify({format:"tifxyz",type:"seg",uuid:id,scale:[.5,.5],bbox},null,2))};
 const parts=[],central=[];
 let off=0,total=0;
 for(const [file,b] of Object.entries(files)){
  const name=encoder.encode("patch.tifxyz/"+file);
  const a=new Uint8Array(30),d=new DataView(a.buffer);
  d.setUint32(0,0x04034b50,true);d.setUint16(4,20,true);d.setUint16(12,0x21,true);
  d.setUint32(14,crc(b),true);d.setUint32(18,b.length,true);d.setUint32(22,b.length,true);d.setUint16(26,name.length,true);
  const h=new Uint8Array(46),cd=new DataView(h.buffer);
  cd.setUint32(0,0x02014b50,true);cd.setUint16(4,20,true);h.set(a.subarray(4),6);cd.setUint32(42,off,true);
  parts.push(a,name,b);central.push(h,name);
  off+=30+name.length+b.length;total+=46+name.length;
 }
 const e=new Uint8Array(22),end=new DataView(e.buffer);
 end.setUint32(0,0x06054b50,true);end.setUint16(8,4,true);end.setUint16(10,4,true);end.setUint32(12,total,true);end.setUint32(16,off,true);
 return new Blob([...parts,...central,e],{type:"application/zip"});
}
function recipe(){
 const xyz=Array.from({length:r.h},(_,j)=>Array.from({length:r.w},(_,i)=>Array.from(current.subarray(3*(j*r.w+i),3*(j*r.w+i+1)))));
 return JSON.stringify({source:r.source,k:r.k,roi:r.roi,step:r.step,xyz});
}
function save(blob,ext,fixed){
 const a=document.createElement("a");a.href=URL.createObjectURL(blob);a.download=fixed||r.sid.replace(/[\\/]/g,"_")+"-"+r.k+ext;
 document.body.appendChild(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(a.href),30000);
}
function move(d){
 if(!grid)return;
 z=clamp(z+d,r.origin[0],r.origin[0]+r.shape[0]-1);draw();
}
el("resume").onclick=()=>el("file").click();
el("file").onchange=async e=>{
 try{if(e.target.files[0])restore(await e.target.files[0].text())}
 catch(err){el("msg").textContent=err.message}
 finally{e.target.value=""}
};
el("heat").onchange=draw;
el("hot").onclick=nextSpot;
el("play").onclick=sweep;
el("keep").onclick=()=>decide("keep");
el("open").onclick=()=>decide("open");
el("clear").onclick=()=>decide(null);
el("pending").onclick=()=>nextPending(false);
el("triage").onclick=()=>nextPending(true);
el("bundle").onclick=()=>save(new Blob([packet()],{type:"application/json"}),".json","review.json");
records.forEach((v,i)=>el("pick").add(new Option(v.title,i)));
el("pick").onchange=e=>select(Number(e.target.value));
el("next").onclick=()=>select(page+1);el("prev").onclick=()=>select(page-1);
el("method").onchange=draw;
el("before").onclick=()=>{el("method").value="Input";draw()};
el("zoom").onchange=el("lines").onchange=el("truth").onchange=draw;
el("diff").onclick=jump;
el("native").onchange=()=>{stopSweep();spot=-1;armed=false;draw()};
el("home").onclick=()=>{stopSweep();home();draw()};
el("z").oninput=e=>{stopSweep();z=Number(e.target.value);draw()};
el("back").onclick=()=>{stopSweep();move(-1)};el("fwd").onclick=()=>{stopSweep();move(1)};
el("mix").oninput=reset;
el("reset").onclick=()=>{el("mix").value=100;reset()};
el("ua").onclick=el("ub").onclick=centerSurface;
el("xb").onclick=correct;
el("nudge").onclick=()=>{stopSweep();armed=!armed;draw()};
el("undo").onclick=()=>{if(historyStack.length){decisions.delete(page);current=historyStack.pop()}armed=false;draw()};
el("recipe").onclick=()=>save(new Blob([recipe()],{type:"application/json"}),".json");
el("download").onclick=()=>save(archive(),".zip");
document.addEventListener("keydown",e=>{
 if(e.altKey||e.ctrlKey||e.metaKey||["INPUT","SELECT","BUTTON"].includes(e.target.tagName))return;
 if(["ArrowLeft","ArrowRight"].includes(e.key)){e.preventDefault();move(e.key==="ArrowLeft"?-1:1)}
 if(e.code==="Space"){e.preventDefault();if(!hide){hide=true;draw()}}
});
document.addEventListener("keyup",e=>{if(e.code==="Space"&&hide){hide=false;draw()}});
window.addEventListener("blur",()=>{stopSweep();if(hide){hide=false;draw()}});
select(0);
