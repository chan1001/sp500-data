function run(C,S,F,T){
let dates=C.map(r=>r.date),n=C.length-1;if(n!==4024||dates.some((d,i)=>S[i].date!==d||i&&d<=dates[i-1]))throw Error("axis")
const sum=a=>a.reduce((x,y)=>x+y,0),avg=a=>sum(a)/a.length,ret=(a,k)=>a.slice(1).map((r,i)=>{if(!(r[k]>0&&a[i][k]>0))throw Error(k);return r[k]/a[i][k]-1})
function metrics(r){let v=1,p=1,m=0,y=Array(16).fill(0);r.forEach((x,i)=>{v*=1+x;p=Math.max(v,p);m=Math.min(m,v/p-1);y[+dates[i+1].slice(0,4)-2010]+=Math.log1p(x)*100});return {g:100*(v**(252/n)-1),m:m*100,vol:100*Math.sqrt(252*(sum(r.map(x=>x*x))-sum(r)**2/n)/(n-1)),y}}
let rows={},checks=0,edges={}
for(let sc of ['primary','cost30','unresolved_zero']){
let b=ret(S,'dual_res__'+sc),o=rows[sc]={},fee=sc==='cost30'?.003:.001
for(let i=0;i<8;i++){
let mode=i&2?'dynamic_vote':'cash',k=(i&1?'RSI70_candidate_missing_defer':'LOCK')+'__'+mode+'__'+sc
let a=ret(C,k),u=.8,v=.2
let r=i&4?a.map((x,j)=>{let t=u+v;u*=1+x;v*=1+b[j];if(dates[j].slice(0,4)!==dates[j+1].slice(0,4)){let g=u+v,h=g-fee*(Math.abs(u-.8*g)+Math.abs(v-.2*g));u=.8*h;v=.2*h}return (u+v)/t-1}):a
let z=o[i]=metrics(r)
if(i&1){let f=F.rows.find(x=>x.scenario===sc&&x.mode===mode&&x.arm===(i&4?'dual20':'core')).periods.full;if(Math.abs(z.g/100-f.cagr)>1e-9||Math.abs(z.m/100-f.mdd)>1e-9)throw Error('check');checks++}}
edges[sc]={};for(let bit of [1,2,4])for(let i=0;i<8;i++)if(!(i&bit)){let a=o[i],b=o[i+bit],d=b.y.map((x,j)=>x-a.y[j]);edges[sc][i+'>'+ (i+bit)]=[b.g-a.g,b.m-a.m,b.vol-a.vol,avg(d.slice(0,8)),avg(d.slice(8)),avg(d.slice().sort((x,y)=>x-y).slice(0,-2)),d.filter(x=>x>0).length]}}
let cal={};for(let period of ['common','early','late','pre2024'])for(let size of [12,20,24]){
let dif=[];for(let a of T.records.filter(x=>x.arm==='stagger4')){
let group=T.records.filter(x=>x.model===a.model&&x.scenario===a.scenario&&(size===24?x.arm.startsWith('single24'):x.arm.startsWith('single'+size+'_')))
if(group.length!==4)throw Error('group')
let med=k=>avg(group.map(x=>x.periods[period][k]).sort((a,b)=>a-b).slice(1,3))
dif.push(['cagr','mdd'].map(k=>100*(a.periods[period][k]-med(k))))}
cal[period+size]=[avg(dif.map(x=>x[0])),avg(dif.map(x=>x[1])),dif.filter(x=>x[0]>0).length,dif.filter(x=>x.every(v=>v>0)).length,dif.length]}
let mix={}
for(let p of ['common','early','late','pre2024'])for(let k of ['mix_single6_12','mix_single12_12','mix_single20_12','mix_single24','mix_quarterly24','mix_stagger4_drift']){
let a=T.records.filter(x=>x.arm==='mix_stagger4').map(x=>{let b=T.records.find(y=>y.model===x.model&&y.scenario===x.scenario&&y.arm===k);return ['cagr','mdd','vol'].map(j=>100*(x.periods[p][j]-b.periods[p][j]))})
mix[p+k]=[...a[0].map((_,j)=>avg(a.map(v=>v[j]))),a.filter(v=>v[0]>0).length,a.filter(v=>v[0]>0&&v[1]>0).length]}
return {rows,edges,cal,checks,mix}}
const fs=require('fs'),z=require('zlib'),read=p=>fs.readFileSync(p),json=p=>JSON.parse(read(p))
function nav(p){const [h,...r]=z.gunzipSync(read(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
console.log(JSON.stringify(run(nav('lab83/results/benchmark_nav.csv.gz'),nav('lab24/results/path_6/nav.csv.gz'),json('lab92/results/fixed.json'),json('lab27/results/stagger/result.json')),null,2))