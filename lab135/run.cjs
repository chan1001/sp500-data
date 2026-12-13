function match(C,S,D,F,T,O,n){
let j=C.findIndex(x=>x.date==='2020-12-31'),out=[],overlap=[],max=0
if(j<0||C.length!==4025||C.some((x,i)=>x.date!==S[i].date||x.date!==D[i].date||i&&x.date<=C[i-1].date))throw Error('axis')
for(let y=2020;y<=2024;y++){let f=F.coverage.find(x=>x.year===y).picks.margin_prior365,d=T.coverage.find(x=>x.year===y).picks.dual_res;if(f.length!==20||d.length!==n)throw Error('picks');overlap.push(d.filter(k=>f.includes(k)))}
const sum=a=>a.reduce((s,x)=>s+x,0),mean=a=>sum(a)/a.length
for(let sc of ['primary','cost30','unresolved_zero'])for(let mode of ['cash','dynamic_vote']){
let A=[C,S,D],K=['RSI70_candidate_missing_defer__'+mode,'margin_prior365','dual_res'].map(k=>k+'__'+sc),cost=sc==='cost30'?.003:.001
let R=C.slice(j+1).map((x,h)=>{let i=j+1+h;return A.map((a,l)=>{let k=K[l];if(!(a[i][k]>0&&a[i-1][k]>0))throw Error(k);return a[i][k]/a[i-1][k]-1})})
let tail=R.map(x=>x[0]).sort((a,b)=>a-b)[Math.ceil(.05*R.length)-1]
for(let [name,w] of Object.entries({core:[1,0,0],margin:[.8,.2,0],dual:[.8,0,.2],both:[.8,.1,.1]})){
let u=w.slice(),p=1,dd=0,y={},bad=[],rets=[],days=0
R.forEach((r,h)=>{let i=j+h+1,t=C[i].date.slice(0,4),prev=sum(u);u=u.map((x,l)=>x*(1+r[l]));if(t!==C[i-1].date.slice(0,4)){let v=sum(u),n=v-cost*sum(u.map((x,l)=>Math.abs(x-w[l]*v)));u=w.map(x=>x*n)}
let v=sum(u),q=v/prev-1;p=Math.max(p,v);dd=Math.min(dd,100*(v/p-1));if(v<p)days++;rets.push(q);if(r[0]<=tail)bad.push(q);y[t]=(y[t]||0)+Math.log1p(q)*100})
let m=mean(rets),vol=100*Math.sqrt(252*sum(rets.map(x=>(x-m)**2))/(rets.length-1)),g=100*(sum(u)**(252/rets.length)-1)
if(name==='core'||name==='margin'){let o=O.rows.find(x=>x.mode===mode&&x.sc===sc&&x.name===(name==='core'?'core':'margin_prior365'));max=Math.max(max,Math.abs(o.dd-dd),Math.abs(o.g-g),Math.abs(o.vol-vol))}
out.push({sc,mode,name,g,dd,vol,tail:mean(bad)*100,days,y})
}}
if(!(max<1e-8))throw Error(max)
return {out,overlap,max}}
const read=p=>{let [h,...r]=require('zlib').gunzipSync(require('fs').readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
let C=read('lab83/results/benchmark_nav.csv.gz'),S=read('lab19/results/nav.csv.gz'),F=require('../lab19/results/result.json'),O=require('../lab128/results.json')
for(let n of [6,20]){let p='lab24/results/path_'+n;console.log(JSON.stringify(match(C,S,read(p+'/nav.csv.gz'),F,require('../'+p+'/result.json'),O,n)))}