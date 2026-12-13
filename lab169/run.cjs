function run(X,C,D,M,old){
let sum=x=>x.reduce((s,v)=>s+v,0),avg=x=>sum(x)/x.length,targets=new Map(X.date.map((t,i)=>[t,X.lock_target_exposure[i]])),out=[]
function test(d,A,B,j,fee,k,sc){
let n=d.length;if(A.concat(B).some(x=>!(x>0))||d.some((t,i)=>!targets.has(t)||i&&t<=d[i-1]))throw Error('input')
let signals=new Map(),w=0,on=[],first=0
for(let i=j+1;i<n;i++){
if(i>=253&&d[i].slice(0,7)!==d[i-1].slice(0,7)){
let x=[],y=[];for(let h=i-252;h<i;h++){x.push(A[h]/A[h-1]-1);y.push(B[h]/B[h-1]-1)}
let a=avg(x),b=avg(y),v=0,u=0,c=0
for(let h=0;h<252;h++){v+=(x[h]-a)**2;u+=(y[h]-b)**2;c+=(x[h]-a)*(y[h]-b)}
w=Math.min(.2,Math.max(0,.2*(1-c/Math.sqrt(u*v))));if(!first)first=i;signals.set(i,w)}
if(first&&targets.get(d[i])>0)on.push(w)}
let match=avg(on)
function sim(mode){
let u=1,v=0,pk=1,dd=0,turn=0,prev=0,y={},off=0,days=0,rs=[],saved=0
for(let i=j+1;i<n;i++){
let prior=u+v;u*=A[i]/A[i-1];v*=B[i]/B[i-1]
if(signals.has(i))saved=signals.get(i)
let q=mode==='base'||i<first?0:mode==='free'?saved:targets.get(d[i])===0?0:mode==='ten'?.1:mode==='fixed'?match:saved
if(signals.has(i)||prev!==q){let g=u+v,t=2*Math.abs(v/g-q);turn+=t;g*=1-t*fee;u=g*(1-q);v=g*q;prev=q}
if(!targets.get(d[i])&&v>0)off++
let g=u+v;pk=Math.max(pk,g);dd=Math.min(dd,100*(g/pk-1));if(g/pk<=.85)days++
let yr=d[i].slice(0,4);y[yr]=(y[yr]||0)+100*Math.log(g/prior);rs.push(g/prior-1)}
let m=avg(rs);if(!(u+v>0))throw Error('nav')
return {g:100*((u+v)**(252/rs.length)-1),dd,days,off,turn,vol:100*Math.sqrt(252*sum(rs.map(t=>(t-m)**2))/(rs.length-1)),y}}
let [base,free,gated,fixed]=['base','free','gated','fixed'].map(sim)
if(gated.off||fixed.off)throw Error('gate')
if(k!=='fixture'){let ref=old.find(x=>x.sc===sc&&x.k===k).R.corr;if(Math.abs(free.g-ref.g)>1e-8||Math.abs(free.dd-ref.dd)>1e-8)throw Error('parity')}
out.push({ten:sim("ten"),k,sc,first:d[first],match,base,free,gated,fixed})}
let d=C.map(x=>x.date);if(d.some((x,i)=>x!==D[i].date||x!==M[i].date))throw Error('axis')
for(let sc of ['primary','cost30','unresolved_zero']){
let p=(r,k)=>r.map(x=>+x[k+'__'+sc]),fee=sc==='cost30'?.003:.001
for(let [r,k,y] of [[C,'SPY','2011'],[D,'dual_res','2011'],[M,'margin_prior365','2022']])test(d,p(C,'RSI70_candidate_missing_defer__dynamic_vote'),p(r,k),d.findIndex(t=>t.startsWith(y))-1,fee,k,sc)
if(sc!=='unresolved_zero')test(X.date,X.lock_nav,X.spy,0,fee,'fixture',sc)}
return out}
const fs=require('fs'),z=require('zlib'),read=p=>{let [h,...r]=z.gunzipSync(fs.readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
const X=JSON.parse(z.gunzipSync(Buffer.from(require('../evidence/sl02b_frozen_state_bridge.json').base64,'base64')))
console.log(JSON.stringify(run(X,read('lab83/results/benchmark_nav.csv.gz'),read('lab24/results/path_20/nav.csv.gz'),read('lab19/results/nav.csv.gz'),require('../lab166/results.json'))))