function run(C,D,M){
let out=[],d=C.map(x=>x.date),j=d.findIndex(t=>t.startsWith('2022'))-1,N=d.length
if(N!==4025||d.some((t,i)=>t!==M[i].date||t!==D[i].date||i&&t<=d[i-1]))throw Error('axis')
for(let sc of ['primary','cost30','unresolved_zero']){
let get=(a,k)=>a.map(x=>+x[k+'__'+sc]),core='RSI70_candidate_missing_defer__',F=get(C,core+'cash'),A=get(C,core+'dynamic_vote'),fee=sc==='cost30'?.003:.001
let paths=[F,A,get(M,'margin_mom_prior365'),get(M,'margin_prior365'),get(C,'SPY'),d.map(()=>1)].map((b,k)=>{
let u=1,w=0,p=[];p[j]=1
for(let i=j+1;i<N;i++){
u*=A[i]/A[i-1];w*=b[i]/b[i-1];let v=u+w
if(k>=2&&d[i].slice(0,4)!==d[i-1].slice(0,4)){v*=1-2*fee*Math.abs(.2-w/v);u=.8*v;w=.2*v}
p[i]=k<2?b[i]/b[j]:v;if(!(p[i]>0))throw Error('path')}
return p})
let ret=(p,a,b)=>100*(p[b]/p[a]-1),stats=(p,keep=()=>true,start=j)=>{
let v=1,h=1,dd=0,n=0,a=start,b=start,t=start
for(let i=start+1;i<N;i++)if(keep(d[i].slice(0,4))){n++;v*=p[i]/p[i-1];if(v>=h){h=v;t=i}if(v/h-1<dd){dd=v/h-1;a=t;b=i}}
return [100*(v**(252/n)-1),100*dd,d[a],d[b],100*(v-1)]}
let episodes=[],a=j,b=j
for(let i=j+1;i<=N;i++){if(i===N||A[i]>=A[a]){if(ret(A,a,b)<=-5)episodes.push([d[a],d[b],...paths.map(p=>ret(p,a,b))]);a=b=i}else if(A[i]<A[b])b=i}
let years=['2022','2023','2024','2025'],L=d.findIndex(t=>t.startsWith('2011'))-1
let long=[F,A].map(p=>stats(p,()=>true,L)),edge=[]
for(let y=2011;y<=2025;y++){let t=d.findIndex(x=>x.startsWith(String(y)))-1,e=y===2025?N-1:d.findIndex(x=>x.startsWith(String(y+1)))-1;edge.push(100*Math.log(A[e]/A[t]*F[t]/F[e]))}
out.push({sc,full:paths.map(p=>stats(p)),episodes,annual:years.map(y=>paths.map(p=>stats(p,z=>z===y)).map(r=>[r[4],r[1]])),omit:years.map(y=>paths.map(p=>stats(p,z=>z!==y).slice(0,2))),long,edge})}
return out}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
const r=run(...["lab83/results/benchmark_nav.csv.gz","lab24/results/path_20/nav.csv.gz","lab19/results/nav.csv.gz"].map(read))
console.log(JSON.stringify(r))