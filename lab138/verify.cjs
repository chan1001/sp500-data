function screen(rows,L,P,Q){
let proof=new Set(P.filter(x=>x.agrees&&x.stable).map(x=>x.date+x.ticker)),bad=new Set(L.filter(x=>x.at(-1).some(t=>t.startsWith('cash_ttm_margin_change')||t==='different_end')).map(x=>x[0]+x[1]))
return Q.coverage.filter(x=>x.year>=2020&&x.year<=2024).map(q=>{let ids=new Set(),a=rows.filter(x=>x.year===q.year&&x.cik&&Number.isFinite(x.f)&&proof.has(x.date+x.ticker)&&!bad.has(x.date+x.ticker)).sort((a,b)=>a.ticker<b.ticker?-1:1).filter(x=>!ids.has(x.cik)&&ids.add(x.cik)),low=new Set(a.slice().sort((a,b)=>a.f-b.f).slice(0,Math.floor(a.length/5))),m=a.sort((a,b)=>a.rank-b.rank),base=q.picks.margin_mom_prior365
return [q.year,a.length,q.margin_prior365.n,m.slice(0,20).filter(x=>base.includes(x.ticker)).length,m.slice(0,20).filter(x=>low.has(x)).map(x=>x.ticker),m.filter(x=>!low.has(x)).slice(0,20).filter(x=>!base.includes(x.ticker)).map(x=>x.ticker)]})}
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
let rolling={};for(let n of [252,756]){let v=1,values=[];rets.forEach((x,i)=>{v*=1+x;if(i>=n)v/=1+rets[i-n];if(i>=n-1)values.push(100*(v**(252/n)-1))});rolling[n]=values}
let m=mean(rets),vol=100*Math.sqrt(252*sum(rets.map(x=>(x-m)**2))/(rets.length-1)),g=100*(sum(u)**(252/rets.length)-1)
if(name==='core'||name==='margin'){let o=O.rows.find(x=>x.mode===mode&&x.sc===sc&&x.name===(name==='core'?'core':'margin_prior365'));max=Math.max(max,Math.abs(o.dd-dd),Math.abs(o.g-g),Math.abs(o.vol-vol))}
out.push({rolling,sc,mode,name,g,dd,vol,tail:mean(bad)*100,days,y})
}}
if(!(max<1e-8))throw Error(max)
return out.filter(x=>x.name==='core').map(a=>{let b=out.find(x=>x.mode===a.mode&&x.sc===a.sc&&x.name==='margin');return {sc:a.sc,mode:a.mode,days:[a.days,b.days],stats:[252,756].map(n=>{let x=a.rolling[n],y=b.rolling[n];return [n,x.length,Math.min(...x),Math.min(...y),y.filter((v,i)=>v>x[i]).length]})}})}
const {execFileSync}=require('child_process'),fs=require('fs'),z=require('zlib')
const json=p=>JSON.parse(fs.readFileSync(p)),gz=p=>z.gunzipSync(fs.readFileSync(p)).toString()
const rows=Array.from({length:8},(_,i)=>JSON.parse(execFileSync('unzip',['-p','lab18/v1/slx17a-'+i+'.zip','panel.json'],{maxBuffer:1e8})).rows.map(x=>({...x,f:x.change.cash_ttm_margin_change}))).flat()
const F=json('lab19/results/result.json'),s=screen(rows,JSON.parse(gz('lab18/results/ledger.json.gz')),JSON.parse(gz('lab19/results/identity_proofs.json.gz')),F)
const data=json('lab138/diagnostic.json')
if(JSON.stringify(s)!==JSON.stringify(data.screen))throw Error('screen mismatch')
const read=p=>{let [h,...r]=gz(p).trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
console.log(match(read('lab83/results/benchmark_nav.csv.gz'),read('lab19/results/nav.csv.gz'),read('lab24/results/path_6/nav.csv.gz'),F,json('lab24/results/path_6/result.json'),json('lab128/results.json'),6))
console.log(data.returns.map(([y,a,b])=>[y,(b.reduce((s,x)=>s+parseFloat(x[1]),0)-a.reduce((s,x)=>s+parseFloat(x[1]),0))/20]))