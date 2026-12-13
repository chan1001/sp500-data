// node lab76/replay.mjs lab42/results/picks.json
import fs from 'node:fs';
const p=JSON.parse(fs.readFileSync(process.argv[2],'utf8')).picks;
const weights={mom:{mom:1},dual:{dual:1},res:{res:1},A:{mom:.75,dual:.25},B:{mom:.5,dual:.5},C:{mom:.5,dual:.25,res:.25},ind_res:{mom:.75,res:.25}};
const years=Object.keys(p),overlap=[],rows=[],prev={},keys=Object.keys(weights);
for(const y of years){const a=p[y];for(const k of ['mom','dual','res'])if(a[k].length!==12||new Set(a[k]).size!==12)throw Error('invalid list');
for(const [x,z] of [['mom','dual'],['mom','res'],['dual','res']]){let n=a[x].filter(k=>a[z].includes(k)).length;overlap.push({year:y,pair:x+'/'+z,n,jaccard:n/(24-n)})}
for(const k of keys){let w={};for(const [m,f] of Object.entries(weights[k]))for(const s of a[m])w[s]=(w[s]||0)+f/12;let v=Object.values(w);if(Math.abs(v.reduce((a,b)=>a+b,0)-1)>1e-9)throw Error('weights');let turn=prev[k]?Object.keys({...w,...prev[k]}).reduce((a,s)=>a+Math.abs((w[s]||0)-(prev[k][s]||0)),0)/2:null;rows.push({year:y,arm:k,unique:v.length,max:Math.max(...v),effective:1/v.reduce((a,b)=>a+b*b,0),turn});prev[k]=w}}
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length;
const summary=keys.map(k=>{let r=rows.filter(a=>a.arm===k);return {arm:k,meanUnique:mean(r.map(a=>a.unique)),minUnique:Math.min(...r.map(a=>a.unique)),maxUnique:Math.max(...r.map(a=>a.unique)),meanMax:mean(r.map(a=>a.max)),maxMax:Math.max(...r.map(a=>a.max)),meanEffective:mean(r.map(a=>a.effective)),meanTurn:mean(r.filter(a=>a.turn!==null).map(a=>a.turn)),earlyTurn:mean(r.slice(1,8).map(a=>a.turn)),lateTurn:mean(r.slice(8).map(a=>a.turn))}});
const pairs=[...new Set(overlap.map(x=>x.pair))].map(pair=>{let r=overlap.filter(a=>a.pair===pair);return {pair,meanOverlap:mean(r.map(a=>a.n)),min:Math.min(...r.map(a=>a.n)),max:Math.max(...r.map(a=>a.n)),meanJaccard:mean(r.map(a=>a.jaccard))}});
console.log(JSON.stringify({years,summary,pairs,rows,overlap},null,2));
