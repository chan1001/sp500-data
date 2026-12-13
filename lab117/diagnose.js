function diagnose(C,S,F){
const dates=C.rows.map(x=>x.date);if(dates.length!==4025||S.rows.length!==dates.length||dates.some((x,i)=>x!==S.rows[i].date||(i&&x<=dates[i-1])))throw Error("dates");
const ds=dates.slice(1),idx=ds.map((_,i)=>i),event=ds.indexOf("2012-05-25");if(event<0)throw Error("event absent");
const ret=(r,k)=>r.slice(1).map((x,i)=>{let a=+x[k],b=+r[i][k];if(!Number.isFinite(a)||!Number.isFinite(b)||a<=0||b<=0)throw Error(k);return a/b-1});
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
const cov=(a,b)=>{let x=mean(a),y=mean(b);return a.reduce((s,v,i)=>s+(v-x)*(b[i]-y),0)/(a.length-1)};
const corr=(a,b)=>cov(a,b)/Math.sqrt(cov(a,a)*cov(b,b));
const vol=a=>Math.sqrt(cov(a,a)*252);
const blend=(a,b,w,bp)=>{let ca=10000*w,cb=10000*(1-w),v=[ca+cb];for(let i=0;i<a.length;i++){ca*=1+a[i];cb*=1+b[i];if(dates[i+1].slice(0,4)!==dates[i].slice(0,4)){let g=ca+cb,fee=bp/10000*(Math.abs(ca-g*w)+Math.abs(cb-g*(1-w)));ca=(g-fee)*w;cb=(g-fee)*(1-w)}v.push(ca+cb);}return v;};
const met=v=>{let peak=v[0],mdd=0;for(const n of v){peak=Math.max(peak,n);mdd=Math.min(mdd,n/peak-1)}return {cagr:(v.at(-1)/v[0])**(252/(v.length-1))-1,mdd}};
const vr=v=>v.slice(1).map((x,i)=>x/v[i]-1);
const annual=(a,b)=>{let yrs={};ds.forEach((d,i)=>{let y=d.slice(0,4);yrs[y]=(yrs[y]??0)+Math.log1p(a[i])-Math.log1p(b[i])});let vals=Object.values(yrs),sorted=[...vals].sort((a,b)=>b-a);return {years:yrs,positive:vals.filter(x=>x>0).length,sum:vals.reduce((s,x)=>s+x,0),sumDropBest2:sorted.slice(2).reduce((s,x)=>s+x,0)}};
const output=[];
for(const mode of ["cash","dynamic_vote"])for(const sc of ["primary","cost30","unresolved_zero"]){
const a=ret(C.rows,`RSI70_candidate_missing_defer__${mode}__${sc}`),b=ret(S.rows,`dual_res__${sc}`),p=ret(C.rows,`SPY__${sc}`),fee=sc==="cost30"?30:10;
const cv=blend(a,p,1,fee),dv=blend(a,b,.8,fee),pv=blend(a,p,.8,fee);let d=vr(dv),sp=vr(pv),co=vr(cv);
for(const [name,v] of [["core",cv],["dual20",dv],["SPY20",pv]]){const expected=F.rows.find(x=>x.mode===mode&&x.scenario===sc&&x.arm===name).periods.full,m=met(v);if(Math.abs(m.cagr-expected.cagr)>1e-9||Math.abs(m.mdd-expected.mdd)>1e-9)throw Error("replay "+mode+" "+sc+" "+name)}
const corrSet={};for(const [k,ii] of Object.entries({full:idx,excludeEvent:idx.filter(i=>i!==event),early:idx.filter(i=>ds[i]<"2018"),late:idx.filter(i=>ds[i]>="2018"),negativeCore:idx.filter(i=>a[i]<0),negativeCoreExcludeEvent:idx.filter(i=>a[i]<0&&i!==event)})){let aa=ii.map(i=>a[i]),bb=ii.map(i=>b[i]),pp=ii.map(i=>p[i]);let neg=ii.filter(i=>a[i]<0);let bd=mean(neg.map(i=>+(b[i]<0))),pd=mean(neg.map(i=>+(p[i]<0)));corrSet[k]={n:ii.length,negativeN:neg.length,dual:corr(aa,bb),spy:corr(aa,pp),dualCoLoss:bd,spyCoLoss:pd,passes:corr(aa,bb)-corr(aa,pp)>=.10&&bd-pd>=.10}}
const risk={};for(const [k,ii] of Object.entries({full:idx,excludeEvent:idx.filter(i=>i!==event)})){let tail=[...ii].sort((i,j)=>co[i]-co[j]).slice(0,Math.ceil(ii.length*.05));risk[k]={n:ii.length,tailN:tail.length,coreVol:vol(ii.map(i=>co[i])),dualVol:vol(ii.map(i=>d[i])),spyVol:vol(ii.map(i=>sp[i])),coreTail:mean(tail.map(i=>co[i])),dualTail:mean(tail.map(i=>d[i])),spyTail:mean(tail.map(i=>sp[i]))}}
output.push({mode,scenario:sc,correlations:corrSet,risk,annualVsCore:annual(d,co),annualVsSPY:annual(d,sp)});
}
return {dates:[dates[0],dates.at(-1)],n:dates.length,event:ds[event],replayVerified:18,output};
}
(diagnose)
