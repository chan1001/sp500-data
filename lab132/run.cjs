function simulate(C,S,old,{gold,yr,rates}){
let max=0,out=[],long=[]
for(const [year,a] of Object.entries(gold))if(a.length!==12||Math.abs(100*(a.reduce((p,x)=>p*(1+x/100),1)-1)-yr[year])>.03)throw Error(year)
for(let {sc,mode,name,g,dd,vol,y} of old){
let key='RSI70_candidate_missing_defer__'+mode+'__'+sc,fee=sc==='cost30'?.003:.001,w=name==='core'?0:.2
let u=1-w,v=w,peak=1,draw=0,months=[],prev=1,bill=1,rr=[],annual={}
for(let i=C.findIndex(x=>x.date==='2021-01-04');i<C.length;i++){
let d=C[i].date,e=C[i-1].date,t=d.slice(0,4),q=+e.slice(5,7)-2,k=(+e.slice(0,4)-(q<=0))+'-'+String(q<=0?q+12:q).padStart(2,'0')
let cash=1+rates[k]*(Date.parse(d)-Date.parse(e))/86400000/36500
bill*=cash
let before=u+v;u*=C[i][key]/C[i-1][key]
if(w)v*=name==='bill'?cash:name==='zero'?1:S[i][name+'__'+sc]/S[i-1][name+'__'+sc]
if(t!==e.slice(0,4)){let value=u+v-2*fee*Math.abs(v-w*(u+v));v=value*w;u=value-v}
let n=u+v;peak=Math.max(peak,n);draw=Math.min(draw,n/peak-1);rr.push(n/before-1);annual[t]=(annual[t]||0)+Math.log(n/before)*100
if(C[i+1]?.date.slice(0,7)!==d.slice(0,7)){months.push([t,n/prev,1+gold[t][+d.slice(5,7)-1]/100,bill]);prev=n;bill=1}
}
let mean=rr.reduce((s,x)=>s+x,0)/rr.length
max=Math.max(max,Math.abs(draw*100-dd),Math.abs(100*(prev**(252/rr.length)-1)-g),Math.abs(100*Math.sqrt(rr.reduce((s,x)=>s+(x-mean)**2,0)*252/(rr.length-1))-vol),...Object.keys(y).map(t=>Math.abs(y[t]-annual[t])))
if(!['core','margin_prior365'].includes(name))continue
for(let alt of [0,2,3]){
let z=1,pk=1,mdd=0,logs={},r=[]
for(let [i,a] of months.entries()){let m=a[1];if(alt){let b=a[alt];m=.9*m+.1*b-.18*fee*Math.abs(m-b);if(!i)m*=1-.2*fee}z*=m;pk=Math.max(pk,z);mdd=Math.min(mdd,z/pk-1);logs[a[0]]=(logs[a[0]]||0)+100*Math.log(m);r.push(m-1)}
let avg=r.reduce((s,x)=>s+x)/60
if(months.length!==60||!(z>0))throw Error('months')
out.push({sc,mode,name,alt,g:100*(z**.2-1),mdd:100*mdd,vol:100*Math.sqrt(12*r.reduce((s,x)=>s+(x-avg)**2,0)/59),logs})
}
if(name==='core'){
let l={}
for(let t=2010;t<=2025;t++){let a=C.filter(x=>+x.date.slice(0,4)===t).at(-1)[key]/C.filter(x=>+x.date.slice(0,4)===t-1).at(-1)[key],b=1+yr[t]/100;l[t]=100*Math.log((.9*a+.1*b-.18*fee*Math.abs(a-b))*(t===2010?1-.2*fee:1)/a)}
long.push({sc,mode,l})}
}
if(!(max<1e-8&&old.length===36))throw Error(max);return {max,out,long}
}
const read=p=>{let [h,...r]=require('zlib').gunzipSync(require('fs').readFileSync(p)).toString().trim().split(/\r?\n/),keys=h.split(',');return r.map(l=>Object.fromEntries(l.split(',').map((v,i)=>[keys[i],v])))}
console.log(JSON.stringify(simulate(read('lab83/results/benchmark_nav.csv.gz'),read('lab19/results/nav.csv.gz'),require('../lab128/results.json').rows,{"gold":{"2021":[-3.22,-6.26,-1.14,3.56,7.68,-7.15,2.53,-0.08,-3.22,1.48,-0.69,3.3],"2022":[-1.68,6.12,1.27,-2.07,-3.26,-1.57,-2.59,-2.94,-2.89,-1.78,8.49,2.93],"2023":[5.76,-5.37,7.92,0.86,-1.34,-2.22,2.29,-1.28,-4.76,7.37,2.53,1.28],"2024":[-1.42,0.46,8.67,2.99,1.62,-0.13,5.37,2.09,5.09,4.3,-3.12,-1.41],"2025":[6.79,1.82,9.45,5.42,-0.06,0.41,-0.61,4.99,11.76,3.56,5.37,2.17]},"yr":{"2010":29.27,"2011":9.57,"2012":6.6,"2013":-28.33,"2014":-2.19,"2015":-10.67,"2016":8.03,"2017":12.81,"2018":-1.94,"2019":17.86,"2020":24.81,"2021":-4.15,"2022":-0.77,"2023":12.69,"2024":26.66,"2025":63.68},"rates":{"2020-11":0.09,"2020-12":0.09,"2021-01":0.08,"2021-02":0.04,"2021-03":0.03,"2021-04":0.02,"2021-05":0.02,"2021-06":0.04,"2021-07":0.05,"2021-08":0.05,"2021-09":0.04,"2021-10":0.05,"2021-11":0.05,"2021-12":0.06,"2022-01":0.15,"2022-02":0.33,"2022-03":0.44,"2022-04":0.76,"2022-05":0.98,"2022-06":1.49,"2022-07":2.23,"2022-08":2.63,"2022-09":3.13,"2022-10":3.72,"2022-11":4.15,"2022-12":4.25,"2023-01":4.54,"2023-02":4.65,"2023-03":4.69,"2023-04":4.92,"2023-05":5.14,"2023-06":5.16,"2023-07":5.25,"2023-08":5.3,"2023-09":5.32,"2023-10":5.34,"2023-11":5.27,"2023-12":5.24,"2024-01":5.22,"2024-02":5.24,"2024-03":5.24,"2024-04":5.24,"2024-05":5.25,"2024-06":5.24,"2024-07":5.2,"2024-08":5.05,"2024-09":4.72,"2024-10":4.51,"2024-11":4.42,"2024-12":4.27,"2025-01":4.21,"2025-02":4.22,"2025-03":4.2,"2025-04":4.21,"2025-05":4.25,"2025-06":4.23,"2025-07":4.25,"2025-08":4.12,"2025-09":3.92,"2025-10":3.82,"2020-10":0.1}})))