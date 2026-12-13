function audit(C,U,V,T,P,R){
let n=C.length,d=C.map(x=>x.date),sum=x=>x.reduce((s,x)=>s+x,0),avg=x=>sum(x)/x.length,states=R.states,hold={},out={}
if(n!==4025||d.some((t,i)=>t!==U[i].date||t!==V[i].date||i&&t<=d[i-1]))throw Error('axis')
for(let [s,t,w] of T){let y=+t.slice(0,4);if(!states[y])continue
let p=P.coverage.find(c=>c.year===y-1).picks,h=hold[y]??={both:0,raw:0,dual:0,other:0}
for(let [k,v] of w){let r=p.raw.includes(k),b=p.dual_res.includes(k);h[r&&b?'both':r?'raw':b?'dual':'other']+=v}}
for(let sc of ['primary','cost30','unresolved_zero']){
let Y={},v=1,pk=1,dd=0,cur=states[2010].agree,loss={}
for(let i=1;i<n;i++){let y=+d[i].slice(0,4),z=Y[y]??={LOCK:0,F:0,A:0,spy:0,gap:0,uniqueSpread:0},r=(a,k)=>Math.log(a[i][k+'__'+sc]/a[i-1][k+'__'+sc])*100
let f=r(C,'RSI70_candidate_missing_defer__cash'),a=r(C,'RSI70_candidate_missing_defer__dynamic_vote'),u=r(U,'raw'),b=r(V,'raw')
z.LOCK+=r(C,'LOCK__cash');z.F+=f;z.A+=a;z.spy+=r(C,'SPY');z.gap+=u-b;z.uniqueSpread+=r(U,'dual_res')-u
if(y<=2011)(loss[y]??=[]).push([d[i],u-b,u,b])
v*=Math.exp((cur===6?a:b)/100);if(cur!==states[y].agree){v*=1-(sc==='cost30'?.006:.002);cur=states[y].agree}
pk=Math.max(pk,v);dd=Math.min(dd,100*(v/pk-1))}
for(let y in Y)if(Math.abs(Y[y].gap-R.results[sc].raw6.annual[y]+R.results[sc].raw20.annual[y])>1e-7)throw Error('gap')
let groups=[6,20,0].map(g=>{let years=Object.keys(Y).filter(y=>g?states[y].agree===g:states[y].agree===20&&y>2011),q=years.map(y=>Y[y]),h=years.map(y=>hold[y])
return {years,means:Object.fromEntries(Object.keys(q[0]).map(k=>[k,avg(q.map(x=>x[k]))])),share:sum(h.map(x=>x.both))/sum(h.flatMap(Object.values)),wins:q.filter(x=>x.A>x.spy).length}})
out[sc]={Y,groups,hybrid:[100*(v**(252/(n-1))-1),dd],loss:Object.values(loss).map(x=>x.sort((a,b)=>a[1]-b[1]).slice(0,5))}}
return {hold,out}}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
let t=JSON.parse(z.gunzipSync(Buffer.from(require('../evidence/sl03b2_frozen_target_bridge.json').base64,'base64'))).rows
console.log(JSON.stringify(audit(read('lab83/results/benchmark_nav.csv.gz'),read('lab24/results/path_6/nav.csv.gz'),read('lab24/results/path_20/nav.csv.gz'),t,require('../lab24/results/path_6/result.json'),require('../lab172/results.json'))))