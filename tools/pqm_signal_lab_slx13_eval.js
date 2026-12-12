// SLX13 matched annual outcome experiment. Run on four archived JSON shard files.
// Node.js: node tools/pqm_signal_lab_slx13_eval.js evidence/slx13_panel_shard*.json
function evaluate(shards) {
 const rows=shards.flatMap(x=>x.rows), access=shards.flatMap(x=>x.access);
 if(rows.length!==510||new Set(rows.map(x=>x.date+"/"+x.ticker)).size!==510) throw Error("panel coverage failure");
 if(new Set(access.map(x=>x.cik)).size!==access.length)throw Error("duplicate issuer downloads");
 const years=Array.from({length:17},(_,i)=>2009+i), factors=["roa","roe","revenue_growth","ocf_assets","accrual_quality","asset_growth","fcf_assets","gross_assets","quality4"];
 const good=(r,f)=>f==="quality4"?["roa","revenue_growth","ocf_assets","asset_growth"].every(k=>Number.isFinite(r.factors?.[k])):Number.isFinite(r.factors?.[f]);
 const sort=(a,f)=>[...a].sort((x,y)=>f(y)-f(x)||x.ticker.localeCompare(y.ticker));
 const ranks=(a,f)=>{let v=sort(a,f),m=new Map();for(let i=0;i<v.length;){let j=i+1;while(j<v.length&&f(v[j])===f(v[i]))j++;for(let k=i;k<j;k++)m.set(v[k].ticker,1-(i+j-1)/2/(v.length-1));i=j}return m};
 const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
 const score=(x,k)=>x.factors[k]*(k==="asset_growth"?-1:1);
 const ret=(a,k)=>mean(a.map(x=>x[k]??0));
 const cagr=a=>Math.pow(a.reduce((s,x)=>s*(1+x),1),1/a.length)-1;
 const coverage=years.map(year=>{let a=rows.filter(x=>x.year===year);if(a.length!==30)throw Error("year row count");return {year,identified:a.filter(x=>x.cik).length,strict:a.filter(x=>["primary","two_source"].includes(x.level)).length,snapshot:a.filter(x=>x.factors).length,factors:Object.fromEntries(factors.map(k=>[k,a.filter(x=>good(x,k)).length])),strict_factors:Object.fromEntries(factors.map(k=>[k,a.filter(x=>["primary","two_source"].includes(x.level)&&good(x,k)).length])),missing_exit:a.filter(x=>x.missing_exit).length,missing_entry:year<2025?a.filter(x=>x.ret===null).length:null}});
 const results=[],annual=[];
 for(const tier of ["broad","strict"])for(const gate of [24,18])for(const f of factors){
  const out=[];
  for(const y of years.slice(0,-1)){
   const all=rows.filter(x=>x.year===y), pool=all.filter(x=>good(x,f)&&(tier==="broad"||["primary","two_source"].includes(x.level)));
   if(pool.length<gate)continue;
   const momentum=ranks(pool,x=>x.mom);
   let fs;
   if(f==="quality4"){const rs=["roa","revenue_growth","ocf_assets","asset_growth"].map(k=>ranks(pool,x=>score(x,k)));fs=new Map(pool.map(x=>[x.ticker,mean(rs.map(m=>m.get(x.ticker)))]))}
   else fs=ranks(pool,x=>score(x,f));
   const raw=sort(pool,x=>x.mom).slice(0,6),full=sort(all,x=>x.mom).slice(0,6),qual=sort(pool,x=>fs.get(x.ticker)).slice(0,6),blend=sort(pool,x=>.5*fs.get(x.ticker)+.5*momentum.get(x.ticker)).slice(0,6);
   const r={year:y,n:pool.length,spy:all[0].spy,raw:raw.map(x=>x.ticker),full:full.map(x=>x.ticker),quality:qual.map(x=>x.ticker),blend:blend.map(x=>x.ticker)};
   for(const k of ["ret","ret_stress"]){r[k]={raw:ret(raw,k),full:ret(full,k),quality:ret(qual,k),blend:ret(blend,k),top30:ret(pool,k)}}
   out.push(r);
  }
  for(const method of ["quality","blend"])for(const scenario of ["ret","ret_stress"]){
   const p=out.map(x=>x[scenario]),delta=p.map(x=>x[method]-x.raw),deltaFull=p.map(x=>x[method]-x.full);
   const part=(lo,hi)=>{let q=out.filter(x=>lo<=x.year&&x.year<=hi);return {n:q.length,delta:q.length?mean(q.map(x=>x[scenario][method]-x[scenario].raw)):null}};
   // deterministic circular moving block bootstrap; selected years may be non-contiguous.
   let seed=20261212;const rng=()=>{seed=(Math.imul(1664525,seed)+1013904223)>>>0;return seed/4294967296};
   function boot(a){if(a.length<5)return null;let v=[];for(let k=0;k<3000;k++){let z=[];while(z.length<a.length){let i=Math.floor(rng()*a.length);z.push(a[i],a[(i+1)%a.length])}v.push(mean(z.slice(0,a.length)))}v.sort((a,b)=>a-b);return [v[75],v[2925]]}
   results.push({tier,gate,factor:f,method,scenario,n:p.length,years:out.map(x=>x.year),mean_delta:p.length?mean(delta):null,delta_full:p.length?mean(deltaFull):null,win:delta.filter(x=>x>0).length,compound:p.length?cagr(p.map(x=>x[method])):null,matched_compound:p.length?cagr(p.map(x=>x.raw)):null,full_compound:p.length?cagr(p.map(x=>x.full)):null,ci:boot(delta),early:part(2009,2016),late:part(2017,2024)});
  }
  annual.push({tier,gate,factor:f,rows:out});
 }
 return {status:"EXPLORATORY_CANDIDATE_IDENTITY",access:{total:access.length,ok:access.filter(x=>x.status==="OK").length,blocked:access.filter(x=>x.status!=="OK")},coverage,results,annual,limits:["16 possible annual outcomes; 2025 anchor only for coverage. Retrospectively reconstructed issuer candidates, strict tier still not fully independently certified. 24/30 primary gate, 18/30 sensitivity. No individual stops, fees, sector adjustment, gold or market overlay; annual snapshots not continuous NAV. Unavailable entry treated as cash with zero return. Missing quote first event: last valid price or zero recovery; no interest. Multiple tests; bootstrap descriptive, blocks may bridge noncontiguous admitted years. No tuning or independent OOS."]};
}
if(typeof module!=="undefined")module.exports=evaluate;
if(typeof require!=="undefined"&&require.main===module){const fs=require("fs");let q=process.argv.slice(2).map(p=>JSON.parse(fs.readFileSync(p,"utf8")));console.log(JSON.stringify(evaluate(q.map(x=>x.result??x)),null,2))}
