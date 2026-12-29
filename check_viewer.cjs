// Run the review logic in Node with in-memory canvas and control stubs.
const fs=require("node:fs"),vm=require("node:vm"),path=require("node:path");
const dir=process.argv[2]||'.';
const target=process.argv[3]||'check';
if(fs.existsSync(target))throw Error('Choose a fresh output directory');
fs.mkdirSync(target,{recursive:true});
let html=fs.readFileSync(dir.endsWith('.html')?dir:path.join(dir,'review.html'),'utf8');
let sources=html.split('<script>')[1].split('</script>')[0];
const objects={};
const ctx={createImageData:(w,h)=>({data:new Uint8ClampedArray(w*h*4)}),putImageData(d){if(!d.data.some(v=>v!==0))throw Error('empty');},fillRect(){},beginPath(){},stroke(){},fillText(){},moveTo(){},lineTo(){}};
for(const t of html.matchAll(/id="([^"]+)"([^>]*)/g)){
 let id=t[1],attrs=t[2];
 objects[id]={value:'1',checked:id==='lines',classList:{toggle(){}},getContext:()=>ctx,add(){},replaceChildren(){},width:id[0]==='x'?720:360,height:id[0]==='x'?560:420,getBoundingClientRect(){return {left:0,top:0,width:this.width,height:this.height}}};
}
global.document={getElementById:k=>objects[k],createElement:()=>({remove(){}}),body:{appendChild(o){if(o.src)vm.runInThisContext(fs.readFileSync(path.join(dir,o.src),'utf8'))}},addEventListener(){}};
global.window={addEventListener(){}};
global.Option=class {};
global.fs=fs;global.target=target;global.count=Number(process.argv[4]||99);
vm.runInThisContext(sources+'\n'+`
(async()=>{
for(let i=0;i<Math.min(count,records.length);i++){
 if(i)select(i);
 if(!grid||!ct||ct.length!==r.shape.reduce((a,b)=>a*b)||current.length!==r.w*r.h*3)throw Error("shape");
 if(current.some((a,j)=>a!==grid.PlyStitch[j]))throw Error("default");
 fs.writeFileSync(target+"/"+i+".zip",Buffer.from(await archive().arrayBuffer()));
 fs.writeFileSync(target+"/"+i+".json",recipe());
 console.log(r.title,r.z,r.n);
 if(!el("sum").textContent.startsWith("Dark "+r.dark+" /"))throw Error("dense count mismatch "+el("sum").textContent+" vs "+r.dark);
 if(spots.length){
  el("hot").onclick();
  if(!el("heat").checked||!el("msg").textContent.startsWith("Spot "))throw Error("hot spot");
  el("heat").checked=false;
 }
 el("diff").onclick();
 if(r.step>1){
  el("native").checked=true;el("native").onchange();
  const q=shown();
  if(!el("sum").textContent.startsWith("Dark "+r.after+" /"))throw Error("native count mismatch "+el("sum").textContent+" vs "+r.after);
  for(let y=0;y<r.h;y+=r.step)for(let x=0;x<r.w;x+=r.step)for(let c=0;c<3;c++){
   const j=3*(y*r.w+x)+c;
   if(q[j]!==current[j])throw Error("native knot changed");
  }
  fs.writeFileSync(target+"/"+i+".f32",Buffer.from(q.buffer));
  el("native").checked=false;el("native").onchange();
 }
 el("home").onclick();
 if(i===0){
   for(const k of Object.keys(grid)){el("method").value=k;draw()}
   move(1);move(-1);
   el("mix").value="0";reset();
   if(current.some((v,j)=>v!==grid.Geometry[j]))throw Error("geometry");
   el("mix").value="100";reset();
   let point; sections(current,(p,q)=>{if(!point&&rim[Math.round(p.v)*r.w+Math.round(p.u)]>5)point=p});
   if(!point)throw Error("no editable point");
   let [f,l,t]=el("xb").map;armed=true;
   correct({currentTarget:el("xb"),clientX:(point.x+1-l)*f,clientY:(point.y+1-t)*f});
   if(!historyStack.length||!current.some((x,j)=>x!==grid.PlyStitch[j]))throw Error("edit");
   fs.writeFileSync(target+"/edited.json",recipe());
   if(r.roi && records.length>1){
    const saved=recipe();
    el("keep").onclick();
    select(1);select(0);
    if(recipe()!==saved||!decisions.has(0))throw Error("draft lost");
   }
   el("undo").onclick();
   if(decisions.has(i))throw Error("stale choice");
   el("play").onclick();if(timer===null)throw Error("sweep");el("play").onclick();
   if(current.some((v,j)=>v!==grid.PlyStitch[j]))throw Error("undo");
 }
 if(r.roi){
  el(i===2?"open":"keep").onclick();
  if(!decisions.has(i))throw Error("decision missing");
 }
}
const savedPacket=packet();
fs.writeFileSync(target+"/review.json",savedPacket);
if(decisions.size){
 decisions.clear();drafts.clear();grid=null;
 const broken=JSON.parse(savedPacket);broken.decisions[0].source="other";
 let refused=false;
 try{restore(JSON.stringify(broken))}catch{refused=true}
 if(!refused||decisions.size)throw Error("invalid resume");
 restore(savedPacket);
 if(packet()!==savedPacket)throw Error("resume");
}
if(decisions.size){
 const chosen=decisions.keys().next().value;
 select(chosen);el("clear").onclick();el("pending").onclick();
 if(page!==chosen)throw Error("pending");
 el("triage").onclick();
}
})()`);
