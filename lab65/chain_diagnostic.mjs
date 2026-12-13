// Synthetic fixtures only. No raw filings or performance observations.
function classifyChain(rows, scope) {
  const out=[];
  if (!scope || !scope.indexComplete || !scope.identityVerified || !scope.priorHistoryVerified) return {status:"HOLD_SCOPE",events:out};
  if (!rows.length) return {status:"EMPTY_VERIFIED_SCOPE",events:out};
  const key=rows[0].key;
  const norm=s=>String(s||"").toUpperCase().trim().replace(/^(SC|SCHEDULE)\s+/,"").replace(/\s+/g,"");
  const seen=new Map();
  for(const r of rows){
    if(!key || r.key!==key || !r.accession || !r.publicTimeVerified || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(r.publicTime||"") || !Number.isFinite(Date.parse(r.publicTime)) || new Date(r.publicTime).toISOString().replace(".000","")!==r.publicTime || !["13G","13G/A","13D","13D/A"].includes(norm(r.form))) return {status:"HOLD_ROW",events:[]};
    const x={key:r.key,accession:r.accession,publicTime:r.publicTime,form:norm(r.form),amendmentLinked:r.amendmentLinked===true,conversionDeclared:r.conversionDeclared===true,intent:r.intent||"UNKNOWN",intentVerified:r.intentVerified===true,priorPublicCampaign:r.priorPublicCampaign??null,priorCampaignAudit:r.priorCampaignAudit===true,mechanical:r.mechanical??null};
    const prior=seen.get(x.accession);
    if(prior && JSON.stringify(prior)!==JSON.stringify(x)) return {status:"HOLD_CONFLICT",events:[]};
    seen.set(x.accession,x);
  }
  const sorted=[...seen.values()].sort((a,b)=>a.publicTime.localeCompare(b.publicTime));
  if(sorted.some((x,i)=>i>0&&x.publicTime===sorted[i-1].publicTime)) return {status:"HOLD_TIME_TIE",events:[]};
  let g=false,d=false,uncertain=false;
  for(const r of sorted){
    if(r.form==="13G"){g=true;continue;}
    if(r.form==="13G/A"){if(!g||!r.amendmentLinked)uncertain=true;continue;}
    if(r.form==="13D/A"){if(!d||!r.amendmentLinked)uncertain=true;d=true;continue;}
    let label;
    if(uncertain)label="HOLD_PRIOR_CHAIN";
    else if(d)label="REPEAT_D_NOT_FIRST";
    else if(!g)label="NO_PRIOR_ORIGINAL_G";
    else if(!r.conversionDeclared)label="HOLD_CONVERSION_UNVERIFIED";
    else if(r.priorCampaignAudit!==true||r.priorPublicCampaign===null)label="HOLD_PRIOR_PUBLIC";
    else if(r.priorPublicCampaign)label="ALREADY_PUBLIC_CAMPAIGN";
    else if(r.mechanical===true)label="MECHANICAL_EXCLUDE";
    else if(r.mechanical!==false||!r.intentVerified||r.intent==="UNKNOWN")label="HOLD_INTENT";
    else if(r.intent!=="EXPLICIT_ACTION")label="NON_ACTIONABLE_INTENT";
    else label="FIRST_EXPLICIT_SWITCH_CANDIDATE";
    out.push({accession:r.accession,publicTime:r.publicTime,label});
    d=true;
  }
  return {status:"DIAGNOSTIC_ONLY",events:out};
}
function runTests(classifyChain){
  const scope={indexComplete:true,identityVerified:true,priorHistoryVerified:true};
  const base={key:"issuer|class|group",publicTimeVerified:true};
  const g={...base,accession:"g",form:"SC 13G",publicTime:"2018-08-01T12:00:00Z"};
  const d={...base,accession:"d",form:"SCHEDULE 13D",publicTime:"2018-11-01T12:00:00Z",conversionDeclared:true,intent:"EXPLICIT_ACTION",intentVerified:true,priorPublicCampaign:false,priorCampaignAudit:true,mechanical:false};
  const a={...base,accession:"a",form:"SC 13G/A",publicTime:"2018-09-01T12:00:00Z",amendmentLinked:true};
  const da={...base,accession:"da",form:"SC 13D/A",publicTime:"2018-10-01T12:00:00Z",amendmentLinked:false};
  const d2={...d,accession:"d2",publicTime:"2024-11-01T12:00:00Z"};
  const tests=[
    ["unordered clean switch",[d,g],scope,"FIRST_EXPLICIT_SWITCH_CANDIDATE"],
    ["identical mirrored rows",[g,g,d,d],scope,"FIRST_EXPLICIT_SWITCH_CANDIDATE"],
    ["conflicting accession",[g,d,{...d,intent:"UNKNOWN"}],scope,"HOLD_CONFLICT"],
    ["missing public time",[g,{...d,publicTimeVerified:false}],scope,"HOLD_ROW"],
    ["different share class",[g,{...d,key:"issuer|otherclass|group"}],scope,"HOLD_ROW"],
    ["same timestamp",[g,{...d,publicTime:g.publicTime}],scope,"HOLD_TIME_TIE"],
    ["unverified coverage",[g,d],{...scope,indexComplete:false},"HOLD_SCOPE"],
    ["unverified identity",[g,d],{...scope,identityVerified:false},"HOLD_SCOPE"],
    ["left censored G amendment",[a,d],scope,"HOLD_PRIOR_CHAIN"],
    ["orphan D amendment",[g,da,d],scope,"HOLD_PRIOR_CHAIN"],
    ["linked G amendment",[g,a,d],scope,"FIRST_EXPLICIT_SWITCH_CANDIDATE"],
    ["repeat D",[g,d,d2],scope,"REPEAT_D_NOT_FIRST"],
    ["first D without G",[d],scope,"NO_PRIOR_ORIGINAL_G"],
    ["checkbox unknown",[g,{...d,conversionDeclared:false}],scope,"HOLD_CONVERSION_UNVERIFIED"],
    ["previously public",[g,{...d,priorPublicCampaign:true}],scope,"ALREADY_PUBLIC_CAMPAIGN"],
    ["prior news unknown",[g,{...d,priorCampaignAudit:false}],scope,"HOLD_PRIOR_PUBLIC"],
    ["mandatory mechanical conversion",[g,{...d,mechanical:true}],scope,"MECHANICAL_EXCLUDE"],
    ["unverified intent",[g,{...d,intentVerified:false}],scope,"HOLD_INTENT"],
    ["boilerplate only",[g,{...d,intent:"BOILERPLATE"}],scope,"NON_ACTIONABLE_INTENT"],
    ["invalid calendar date",[g,{...d,publicTime:"2018-11-31T12:00:00Z"}],scope,"HOLD_ROW"],
    ["unlinked G amendment",[g,{...a,amendmentLinked:false},d],scope,"HOLD_PRIOR_CHAIN"]
  ];
  return tests.map(([name,rows,s,want])=>{const result=classifyChain(rows,s);const got=result.events.at(-1)?.label||result.status;return {name,want,got,pass:want===got}});
}
const results=runTests(classifyChain); console.log(JSON.stringify(results,null,2)); if(results.some(x=>!x.pass)) process.exitCode=1;
export { classifyChain, runTests };
