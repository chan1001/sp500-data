function run(X,T,C){
const sum=x=>x.reduce((s,v)=>s+v,0),mean=x=>sum(x)/x.length,weights=new Map(T.map(([s,d,w])=>[d,w])),round=x=>+x.toFixed(6)
function cap(w){
let u=w.slice(),left=sum(w),pool=u.map((_,i)=>i)
while(pool.length){let total=sum(pool.map(i=>w[i])),over=pool.filter(i=>left*w[i]/total>.25+1e-10)
if(!over.length){for(let i of pool)u[i]=left*w[i]/total;break}
for(let i of over){u[i]=.25;left-=.25}pool=pool.filter(i=>!over.includes(i))}
return u}
let rows=T.filter(x=>x[2].length).map(([s,d,v])=>{let w=v.map(x=>x[1]),u=cap(w),a=sum(w),eff=x=>sum(x)**2/sum(x.map(t=>t*t))
return {d,n:w.length,a,max:Math.max(...w),eff:eff(w),after:Math.max(...u),eff2:eff(u),cash:a-sum(u),move:sum(w.map((t,i)=>Math.max(0,t-u[i])))}})
let summary=r=>({n:r.length,affected:r.filter(x=>x.max>.25).length,infeasible:r.filter(x=>x.cash>1e-8).length,full:r.filter(x=>x.a>.99999).length,fullMax:r.filter(x=>x.a>.99999&&x.max>.25).length,means:Object.fromEntries(['a','max','eff','after','eff2','cash','move'].map(k=>[k,mean(r.map(x=>x[k]))]))})
function neutral(r){
let a=r.map(x=>Math.max(.25,x.a/x.n)),mx=r.map((x,i)=>Math.min(x.max,a[i]))
return {affected:r.filter((x,i)=>mx[i]<x.max-1e-8).length,unchangedCapBinding:r.filter((x,i)=>x.max>.25&&mx[i]>=x.max-1e-8).length,maxMean:mean(mx),singleShockPct:30*mean(mx),strictShockPct:30*mean(r.map(x=>x.after)),originalShockPct:30*mean(r.map(x=>x.max)),fullThree:r.filter(x=>x.n===3&&x.a>.9999).length}}
let result={neutral:neutral(rows),fullNeutral:neutral(rows.filter(x=>x.a>.9999)),all:summary(rows),recent:summary(rows.filter(x=>x.d>='2010')),tiers:[...new Set(T.flatMap(x=>x[2].map(v=>round(v[1]))))]}
function analyze(d,a){
let m=[],days=[],stable=[]
for(let i=1;i<d.length;i++){
let w=weights.get(d[i]).map(x=>x[1]),ret=100*(a[i]/a[i-1]-1)
if(i>1&&sum(w)>.99999&&JSON.stringify(weights.get(d[i]))===JSON.stringify(weights.get(d[i-1])))stable.push([Math.round(100/sum(w.map(t=>t*t)))/100,ret])
days.push([d[i],ret,sum(w),Math.max(0,...w)])
if(d[i].slice(0,7)===d[i-1].slice(0,7)||sum(w)<.99999)continue
let u=i;while(u+1<d.length&&d[u+1].slice(0,7)===d[i].slice(0,7))u++
let x=a.slice(i,u+1).map((v,h)=>100*(v/a[i+h-1]-1))
m.push({date:d[i],eff:1/sum(w.map(t=>t*t)),rms:Math.sqrt(mean(x.map(v=>v*v))),down:Math.sqrt(mean(x.map(v=>Math.min(0,v)**2))),worst:Math.min(...x),ret:100*Math.log(a[u]/a[i-1])})}
function rho(k){let x=m.map(t=>t.eff),y=m.map(t=>t[k]),b=mean(x),c=mean(y);return sum(x.map((t,i)=>(t-b)*(y[i]-c)))/Math.sqrt(sum(x.map(t=>(t-b)**2))*sum(y.map(t=>(t-c)**2)))}
return {stable:[...new Set(stable.map(x=>x[0]))].map(k=>{let z=stable.filter(x=>x[0]===k).map(x=>x[1]).sort((a,b)=>a-b);return [k,z.length,z[0],mean(z.slice(0,Math.ceil(z.length*.05)))]}),n:m.length,levels:[...new Set(m.map(x=>round(x.eff)))],corr:['rms','down','worst','ret'].map(rho),worst:days.sort((a,b)=>a[1]-b[1]).slice(0,10),months:m}}
result.lock=analyze(X.date,X.lock_nav)
for(let mode of ['cash','dynamic_vote'])result[mode]=analyze(C.map(x=>x.date),C.map(x=>+x['RSI70_candidate_missing_defer__'+mode+'__primary']))
return result}
const fs=require('fs'),z=require('zlib'),bridge=p=>JSON.parse(z.gunzipSync(Buffer.from(JSON.parse(fs.readFileSync(p)).base64,'base64'))),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
console.log(JSON.stringify(run(bridge('evidence/sl02b_frozen_state_bridge.json'),bridge('evidence/sl03b2_frozen_target_bridge.json').rows,read('lab83/results/benchmark_nav.csv.gz'))))