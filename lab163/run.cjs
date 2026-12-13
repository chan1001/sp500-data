function run(C,D,H){let M=D,breadth=Object.fromEntries(H.coverage.map(x=>[x.date,x.b200]));
const d=C.map(x=>x.date),N=d.length,sum=a=>a.reduce((s,x)=>s+x,0),out=[]
if(N!==4025||d.some((x,i)=>x!==D[i].date||x!==M[i].date||i&&x<=d[i-1]))throw Error('axis')
for(let sc of ['primary','cost30','unresolved_zero'])for(let [family,B,k,l,year] of [['residual',D,'raw','dual_res',2011]]){
const path=(a,key)=>a.map(x=>+x[key+'__'+sc]),core='RSI70_candidate_missing_defer__',P=[path(C,core+'cash'),path(C,core+'dynamic_vote'),path(B,k),path(B,l)],fee=sc==='cost30'?.003:.001
let j=d.findIndex(t=>+t.slice(0,4)===year)-1
if(j<252||+d[j-252].slice(0,4)<year-2||P.some(a=>a.slice(j-252).some(x=>!(x>0))))throw Error('inputs')
let sig=[]
for(let i=j;i<N-1;i++)if(d[i].slice(0,7)!==d[i+1].slice(0,7))sig.push([i+1,(breadth[d[i]]??(()=>{throw Error('missing')})())<.5?1:0])
let votes=sig.map(([i,s],h)=>{let e=sig[h+1]?.[0]??N-1;return [d[i],s,100*(Math.log(P[3][e]/P[3][i])-Math.log(P[2][e]/P[2][i]))]})
let results={}
for(let name of ['F','A','price','factor','equal','dynamic']){
let w=name==='F'?[1,0,0,0]:[0,1,0,0],u=w.slice(),v=1,pk=1,dd=0,turn=0,y={},sw=0,h=0
for(let i=j+1;i<N;i++){
let prev=v,t=d[i].slice(0,4);u=u.map((x,k)=>x*P[k][i]/P[k][i-1]);v=sum(u)
if(sig[h]?.[0]===i){
let q=({price:0,factor:1,equal:.5,dynamic:sig[h][1]})[name]
if(q!==undefined&&(h===0||w[3]!==.2*q||d[i].slice(5,7)==='01')){
if(h&&w[3]!==.2*q)sw++
w=[0,.8,.2*(1-q),.2*q];let gross=sum(w.map((x,k)=>Math.abs(x-u[k]/v)));turn+=gross;v*=1-gross*fee;u=w.map(x=>x*v)}
h++}
pk=Math.max(pk,v);dd=Math.min(dd,100*(v/pk-1));y[t]=(y[t]||0)+100*Math.log(v/prev)}
results[name]={g:100*(v**(252/(N-1-j))-1),dd,turn,sw,y}}
let edge=Object.keys(results.A.y).map(t=>results.dynamic.y[t]-results.A.y[t])
out.push({family,sc,start:d[j],n:votes.length,hits:votes.filter(([t,s,x])=>s?x>0:x<0).length,selected:sum(votes.map(x=>x[1])),edge,results,votes})}
return out}

function diagnose(T,F,raw,delta,D){
let mean=a=>a.reduce((s,x)=>s+x,0)/a.length,rank=a=>a.map(x=>a.filter(y=>y<x).length+.5*a.filter(y=>y===x).length)
function corr(a,b){let x=a.map(v=>v-mean(a)),y=b.map(v=>v-mean(b));return mean(x.map((v,i)=>v*y[i]))/Math.sqrt(mean(x.map(v=>v*v))*mean(y.map(v=>v*v)))}
function audit(rows){let x=rows.map(a=>a[1]),y=rows.map(a=>a[2]);return {rows,pearson:corr(x,y),spearman:corr(rank(x),rank(y)),loo:x.map((_,i)=>corr(x.filter((v,j)=>j!==i),y.filter((v,j)=>j!==i)))}}
let p=y=>T.coverage.find(x=>x.year===y).picks.raw,last=y=>D.filter(x=>+x[0].slice(0,4)===y).at(-1)
let leader=audit(Array.from({length:15},(_,i)=>{let y=2010+i,a=last(y),b=last(y+1);return [y+1,p(y).filter(t=>!p(y-1).includes(t)).length/20,100*Math.log(b[2]/a[2]*a[1]/b[1])]}))
let margin=audit(delta.map(([y,v])=>{let p=F.coverage.find(x=>x.year===y-1).picks.margin_mom_prior365,a=raw.filter(x=>x.year===y-1&&p.includes(x.ticker)).map(x=>x.f);if(a.length!==20||a.some(x=>!Number.isFinite(x)))throw Error('inputs');return [y,Math.sqrt(mean(a.map(x=>(x-mean(a))**2))),v]}))
return {leader,margin}}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}

let D=read('lab24/results/path_20/nav.csv.gz'),raw=Array.from({length:8},(_,i)=>JSON.parse(require('child_process').execFileSync('unzip',['-p','lab18/v1/slx17a-'+i+'.zip','panel.json'],{maxBuffer:1e8})).rows.map(x=>({year:x.year,ticker:x.ticker,f:x.change.cash_ttm_margin_change}))).flat()
console.log(JSON.stringify({r:run(read('lab83/results/benchmark_nav.csv.gz'),D,require('../lab26/results/breadth/result.json')),o:diagnose(require('../lab24/results/path_20/result.json'),require('../lab19/results/result.json'),raw,require('../lab138/diagnostic.json').delta,D.map(x=>[x.date,x.raw__primary,x.dual_res__primary]))}))