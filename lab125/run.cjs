function test(rows){
let o=[]
for(let f of ['margin','profit'])for(let year of f==='margin'?[2021]:[2021,2015])for(let sc of ['primary','cost30','unresolved_zero'])for(let mix of ['','mix_']){
let start=rows.findIndex(x=>+x.date.slice(0,4)===year)-1, r=rows.slice(start)
if(start<0||r.at(-1).date!=='2025-12-31'||r.some((x,i)=>i&&x.date<=r[i-1].date))throw Error('dates')
let paths=['_mom','','_blend'].map(t=>r.map(x=>+x[mix+f+t+'_prior365__'+sc]))
if(paths.flat().some(v=>!(v>0)))throw Error('bad nav')
let rets=paths.map(a=>a.slice(1).map((v,i)=>Math.log(v/a[i])*100))
let sorted=rets[0].slice().sort((a,b)=>a-b),tail=sorted[Math.ceil(sorted.length*.05)-1]
paths.forEach((a,k)=>{let p=a[0],dd=0,up=0,down=0,worst=0,n=0,y={}
rets[k].forEach((v,i)=>{p=Math.max(p,a[i+1]);dd=Math.min(dd,100*(a[i+1]/p-1));let b=rets[0][i],d=v-b,t=r[i+1].date.slice(0,4);y[t]=(y[t]||0)+d;if(b<0)down+=d;else up+=d;if(b<=tail){worst+=v;n++}})
let z=Object.values(y),h=z.length
o.push({f,year,sc,mix,k,cagr:100*((a.at(-1)/a[0])**(252/(a.length-1))-1),dd,up:up/h,down:down/h,tail:worst/n,wins:z.filter(x=>x>0).length,drop:z.slice().sort((a,b)=>a-b).slice(0,-2).reduce((a,b)=>a+b,0)/(h-2),y})})
}return o}
function compare(C,S){
if(C.length!==4025||C.some((x,i)=>x.date!==S[i].date))throw Error('dates')
let out=[]
for(let sc of ['primary','cost30','unresolved_zero'])for(let name of ['core','SPY','margin_mom_prior365','margin_prior365','margin_blend_prior365']){
let a='RSI70_candidate_missing_defer__dynamic_vote__'+sc,b=name==='core'?null:name+'__'+sc,w=b?.8:1,u=w,v=1-w,nav=[1],fee=sc==='cost30'?.003:.001
for(let i=1;i<C.length;i++){u*=C[i][a]/C[i-1][a];if(b)v*=S[i][b]/S[i-1][b];if(C[i].date.slice(0,4)!==C[i-1].date.slice(0,4)){let g=u+v,h=g-fee*(Math.abs(u-g*w)+Math.abs(v-g*(1-w)));u=h*w;v=h*(1-w)}nav.push(u+v)}
let j=C.findIndex(x=>x.date==='2020-12-31'),p=nav[j],dd=0,y={}
for(let i=j+1;i<C.length;i++){p=Math.max(p,nav[i]);dd=Math.min(dd,100*(nav[i]/p-1));let t=C[i].date.slice(0,4);y[t]=(y[t]||0)+100*Math.log(nav[i]/nav[i-1])}
if(!(nav.at(-1)>0&&j>0))throw Error('nav')
out.push({sc,name,g:100*((nav.at(-1)/nav[j])**(252/(nav.length-j-1))-1),dd,y,multiple:nav.at(-1)/nav[j]})}
return out}
const read=p=>{let [h,...r]=require('zlib').gunzipSync(require('fs').readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((x,i)=>[keys[i],x])))}
let S=read('lab19/results/nav.csv.gz'),C=read('lab83/results/benchmark_nav.csv.gz')
console.log(JSON.stringify({pairs:test(S),portfolio:compare(C,S)}))