function test(U,V,C,L,T){
let d=C.map(x=>x.date),n=d.length,states={},results={}
if(n!==4025||d.some((x,i)=>x!==U[i].date||x!==V[i].date||i&&x<=d[i-1]))throw Error('dates')
for(let {year:y,picks:p} of T.coverage.filter(x=>x.year<2025)){
let raw=p.raw,dual=p.dual_res,counts={},known=0
if(raw.length!==6||dual.length!==6)throw Error('count')
for(let k of raw){let z=L.find(x=>x[0].startsWith(String(y))&&x[1]===k)?.[4];if(z&&/^\d{4}$/.test(z[1])&&z[0]<=y+'1231'){let s=z[1].slice(0,2);known++;counts[s]=(counts[s]||0)+1}}
let overlap=raw.filter(x=>dual.includes(x)).length,max=Math.max(0,...Object.values(counts))
states[y+1]={overlap,known,max,agree:overlap>=4?6:20,sector:max>=3?20:6}}
for(let sc of ['primary','cost30','unresolved_zero']){
let R=results[sc]={},bp=sc==='cost30'?.003:.001
for(let name of ['F','A','raw6','raw20','dual6','dual20','raw_agree','dual_agree','raw_sector','dual_sector']){
let base=name==='F'||name==='A',key=(base?'RSI70_candidate_missing_defer__'+(name==='F'?'cash':'dynamic_vote'):name.startsWith('raw')?'raw':'dual_res')+'__'+sc
let rule=name.split('_')[1],size=y=>rule?states[y][rule]:name.endsWith('6')?6:20
let cur=size(2010),v=1,p=1,dd=0,sw=0,annual={},returns=[]
for(let i=1;i<n;i++){let yr=+d[i].slice(0,4),B=base?C:cur===6?U:V,prev=v;v*=B[i][key]/B[i-1][key]
if(yr!==+d[i-1].slice(0,4)&&size(yr)!==cur){cur=size(yr);v*=1-2*bp;sw++}
if(!(v>0))throw Error(key);p=Math.max(p,v);dd=Math.min(dd,100*(v/p-1));annual[yr]=(annual[yr]||0)+100*Math.log(v/prev);returns.push(v/prev-1)}
let m=returns.reduce((a,b)=>a+b)/returns.length
R[name]={g:100*(v**(252/(n-1))-1),dd,sw,vol:100*Math.sqrt(252*returns.reduce((s,x)=>s+(x-m)**2,0)/(n-2)),annual}}
}return {states,results}}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
let T=require('../lab24/results/path_6/result.json'),r=test(read('lab24/results/path_6/nav.csv.gz'),read('lab24/results/path_20/nav.csv.gz'),read('lab83/results/benchmark_nav.csv.gz'),JSON.parse(z.gunzipSync(fs.readFileSync('lab18/results/ledger.json.gz'))),T)
r.control=require('../lab23/results/neutral_6/result.json').coverage.slice(0,16).map((x,i)=>{let k=x.picks,y=x.year+1,c=T.coverage;return [y,k.dual.filter(t=>c[i].picks.raw.includes(t)).length,k.dual_res.filter(t=>c[i].picks.dual_res.includes(t)).length,+(r.results.primary.raw6.annual[y]-r.results.primary.raw20.annual[y]).toFixed(3)]})
console.log(JSON.stringify(r))