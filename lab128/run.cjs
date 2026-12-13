function run(C,S,rates){
if(C.length!==4025||C.some((x,i)=>x.date!==S[i].date||i&&x.date<=C[i-1].date))throw Error('dates')
let j=C.findIndex(x=>x.date==='2020-12-31'),out=[]
if(j<0)throw Error('start')
for(let sc of ['primary','cost30','unresolved_zero'])for(let mode of ['cash','dynamic_vote'])for(let name of ['core','bill','zero','margin_prior365','margin_mom_prior365','SPY']){
let a='RSI70_candidate_missing_defer__'+mode+'__'+sc,b=name+'__'+sc,w=name==='core'?1:.8,u=w,v=1-w,p=1,dd=0,r=[],y={},fee=sc==='cost30'?.003:.001
for(let i=j+1;i<C.length;i++){
let d=C[i].date,e=C[i-1].date,t=d.slice(0,4),m=new Date(e);m.setUTCDate(1);m.setUTCMonth(m.getUTCMonth()-2)
let z=rates[m.toISOString().slice(0,7)]/100,prev=u+v
u*=C[i][a]/C[i-1][a]
if(w<1)v*=name==='bill'?1+z*(Date.parse(d)-Date.parse(e))/86400000/365:name==='zero'?1:S[i][b]/S[i-1][b]
if(t!==e.slice(0,4)){let g=u+v,h=g-fee*(Math.abs(u-g*w)+Math.abs(v-g*(1-w)));u=h*w;v=h*(1-w)}
let n=u+v;if(!(n>0))throw Error(d);p=Math.max(p,n);dd=Math.min(dd,100*(n/p-1));r.push(n/prev-1);y[t]=(y[t]||0)+100*Math.log(n/prev)}
let mean=r.reduce((a,b)=>a+b)/r.length,vol=100*Math.sqrt(252*r.reduce((s,x)=>s+(x-mean)**2,0)/(r.length-1))
out.push({sc,mode,name,g:100*((u+v)**(252/r.length)-1),dd,vol,y})}
return out}
const read=p=>{let [h,...r]=require('zlib').gunzipSync(require('fs').readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
let rates={"2020-11":0.09,"2020-12":0.09,"2021-01":0.08,"2021-02":0.04,"2021-03":0.03,"2021-04":0.02,"2021-05":0.02,"2021-06":0.04,"2021-07":0.05,"2021-08":0.05,"2021-09":0.04,"2021-10":0.05,"2021-11":0.05,"2021-12":0.06,"2022-01":0.15,"2022-02":0.33,"2022-03":0.44,"2022-04":0.76,"2022-05":0.98,"2022-06":1.49,"2022-07":2.23,"2022-08":2.63,"2022-09":3.13,"2022-10":3.72,"2022-11":4.15,"2022-12":4.25,"2023-01":4.54,"2023-02":4.65,"2023-03":4.69,"2023-04":4.92,"2023-05":5.14,"2023-06":5.16,"2023-07":5.25,"2023-08":5.3,"2023-09":5.32,"2023-10":5.34,"2023-11":5.27,"2023-12":5.24,"2024-01":5.22,"2024-02":5.24,"2024-03":5.24,"2024-04":5.24,"2024-05":5.25,"2024-06":5.24,"2024-07":5.2,"2024-08":5.05,"2024-09":4.72,"2024-10":4.51,"2024-11":4.42,"2024-12":4.27,"2025-01":4.21,"2025-02":4.22,"2025-03":4.2,"2025-04":4.21,"2025-05":4.25,"2025-06":4.23,"2025-07":4.25,"2025-08":4.12,"2025-09":3.92,"2025-10":3.82,"2020-10":0.1}
let overlap=require('../lab19/results/result.json').coverage.filter(x=>x.year>=2020&&x.year<=2024).map(({picks:p})=>p.margin_mom_prior365.filter(i=>p.margin_blend_prior365.includes(i)).length)
console.log(JSON.stringify({overlap,rows:run(read('lab83/results/benchmark_nav.csv.gz'),read('lab19/results/nav.csv.gz'),rates)}))