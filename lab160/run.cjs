function run(C,D,M){
const d=C.map(x=>x.date),N=d.length,sum=a=>a.reduce((s,x)=>s+x,0),out=[]
if(N!==4025||d.some((x,i)=>x!==D[i].date||x!==M[i].date||i&&x<=d[i-1]))throw Error('axis')
for(let sc of ['primary','cost30','unresolved_zero'])for(let [family,B,k,l,year] of [['residual',D,'raw','dual_res',2011],['margin',M,'margin_mom_prior365','margin_prior365',2022]]){
const path=(a,key)=>a.map(x=>+x[key+'__'+sc]),core='RSI70_candidate_missing_defer__',P=[path(C,core+'cash'),path(C,core+'dynamic_vote'),path(B,k),path(B,l)],fee=sc==='cost30'?.003:.001
let j=d.findIndex(t=>+t.slice(0,4)===year)-1
if(j<252||+d[j-252].slice(0,4)<year-2||P.some(a=>a.slice(j-252).some(x=>!(x>0))))throw Error('inputs')
let sig=[]
for(let i=j;i<N-1;i++)if(d[i].slice(0,7)!==d[i+1].slice(0,7))sig.push([i+1,P[3][i]/P[3][i-252]>P[2][i]/P[2][i-252]?1:0])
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
function state(r,t){
let m=new Map(t.map(([signal,trade,w])=>[trade,w.length>0?'on':'off']))
return r.map(z=>{let out={};for(let mode of ['on','off']){
let v=z.votes.filter(x=>m.get(x[0])===mode);if(!v.length)throw Error('axis')
let a=v.map(x=>x[2]),mean=a=>a.reduce((s,x)=>s+x,0)/a.length;out[mode]=[a.length,mean(a),a.filter(x=>x>0).length,mean(a.slice().sort((a,b)=>a-b).slice(0,-2))]}
if(out.on[0]+out.off[0]!==z.n)throw Error('missing')
let n=Math.floor(z.edge.length/2),avg=a=>a.reduce((s,x)=>s+x)/a.length
return {...out,early:avg(z.edge.slice(0,n)),late:avg(z.edge.slice(n)),vsEqual:z.results.dynamic.g-z.results.equal.g}})}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
const r=run(...["lab83/results/benchmark_nav.csv.gz","lab24/results/path_20/nav.csv.gz","lab19/results/nav.csv.gz"].map(read)),t=JSON.parse(z.gunzipSync(Buffer.from(require('../evidence/sl03b2_frozen_target_bridge.json').base64,'base64'))).rows
console.log(JSON.stringify({r,stat:state(r,t)}))