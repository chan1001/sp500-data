function audit(C,D,M,T){
let d=C.map(x=>x.date),N=d.length,targets=new Map(T.map(([s,e,w])=>[s,w.map(x=>x[1])])),out=[]
if(N!==4025||d.some((x,i)=>D[i].date!==x||M[i].date!==x||i&&x<=d[i-1]))throw Error('alignment')
let sum=x=>x.reduce((a,b)=>a+b,0),avg=x=>sum(x)/x.length,clip=x=>Math.max(0,Math.min(.2,x)),rank=x=>x.map(a=>x.filter(b=>b<a).length+.5*x.filter(b=>b===a).length)
function stats(x,y){let a=avg(x),b=avg(y),v=0,u=0,c=0;for(let i=0;i<x.length;i++){v+=(x[i]-a)**2;u+=(y[i]-b)**2;c+=(x[i]-a)*(y[i]-b)}return [c/Math.sqrt(v*u),clip((v-c)/(v+u-2*c))]}
for(let sc of ['primary','cost30','unresolved_zero'])for(let [S,k,year] of [[D,'dual_res',2011],[C,'SPY',2011],[M,'margin_prior365',2022]]){
let start=d.findIndex(t=>+t.slice(0,4)===year)-1,bp=sc==='cost30'?.003:.001
function ret(B,key){let v=B.map(r=>+r[key+'__'+sc]);if(v.some(x=>!(x>0)))throw Error(key);return v.map((x,i)=>i?x/v[i-1]-1:0)}
let a=ret(C,'RSI70_candidate_missing_defer__dynamic_vote'),f=ret(C,'RSI70_candidate_missing_defer__cash'),b=ret(S,k),cut=a.slice(start+1).sort((x,y)=>x-y)[Math.ceil(.05*(N-start-1))-1],sig=[]
for(let i=start;i<N-1;i++)if(d[i].slice(0,7)!==d[i+1].slice(0,7)){
let x=a.slice(i-251,i+1),y=b.slice(i-251,i+1),[c,mv]=stats(x,y),down=stats(x.filter(t=>t<0),y.filter((t,j)=>x[j]<0))[0],w=targets.get(d[i])
sig.push({i:i+1,c,down,mv,corr:clip(.2*(1-c)),neg:clip(.2*(1-down)),h:sum(w)?sum(w.map(t=>(t/sum(w))**2)):null})}
function sim(key,r,weights){
let u=1,v=0,p=1,dd=0,h=0,turn=0,x=[],tail=[],annual={}
for(let i=start+1;i<N;i++){let prev=u+v;u*=1+r[i];v*=1+b[i]
if(i===sig[h]?.i){let w=weights[h++],g=u+v,t=2*Math.abs(v/g-w);turn+=t;g*=1-bp*t;u=g*(1-w);v=g*w}
let g=u+v,z=g/prev-1;p=Math.max(p,g);dd=Math.min(dd,100*(g/p-1));x.push(z);if(a[i]<=cut)tail.push(z);let t=d[i].slice(0,4);annual[t]=(annual[t]||0)+100*Math.log1p(z)}
let mean=avg(x);if(!(u+v>0))throw Error(key)
return {g:100*((u+v)**(252/x.length)-1),dd,vol:100*Math.sqrt(252*sum(x.map(t=>(t-mean)**2))/(x.length-1)),tail:100*avg(tail),turn,w:100*avg(weights),annual}}
let flat=w=>sig.map(()=>w),R={F:sim('F',f,flat(0)),A:sim('A',a,flat(0)),fixed:sim('fixed',a,flat(.2))}
for(let key of ['corr','neg','mv']){let w=sig.map(s=>s[key]);R[key]=sim(key,a,w);R[key+'Matched']=sim(key,a,flat(avg(w)))}
let pairs=[]
sig.forEach((s,h)=>{let e=sig[h+1]?.i??N-1,x=a.slice(s.i+1,e+1),y=b.slice(s.i+1,e+1);if(x.length>=15)pairs.push({...s,next:stats(x,y)[0],risk:Math.sqrt(avg(x.map(t=>t*t))),loss:sum(x.map(Math.log1p))})})
function rho(k,l){let q=pairs.filter(s=>s[k]!=null);return stats(rank(q.map(s=>s[k])),rank(q.map(s=>s[l])))[0]}
out.push({sc,k,R,predict:[rho('c','next'),rho('down','next'),rho('h','risk'),rho('h','loss')],allocation:[true,false].map(on=>avg(sig.filter(s=>(s.h!=null)===on).map(s=>s.corr))*100),months:pairs.filter(s=>s.h!=null).length})}
return out}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
const t=JSON.parse(z.gunzipSync(Buffer.from(require('../evidence/sl03b2_frozen_target_bridge.json').base64,'base64'))).rows
console.log(JSON.stringify(audit(read('lab83/results/benchmark_nav.csv.gz'),read('lab24/results/path_20/nav.csv.gz'),read('lab19/results/nav.csv.gz'),t)))