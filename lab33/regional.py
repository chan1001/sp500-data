"""Regional long-only economic diagnostics. Not PQM and not confirmation."""
import csv,io,json,zipfile,urllib.request,hashlib,statistics,math,re,datetime
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
root="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
regions=["North_America","Europe","Japan","Asia_Pacific_ex_Japan"]
spec={"value":("BE-ME",2,("LO","HI")),"profit":("OP",2,("LO","HI")),"investment":("INV",0,("LO","HI")),"momentum":("Prior_12_2",2,("LO","HI"))}
years=list(range(1991,2026));periods=[(1991,2025),(1991,2007),(2008,2025)]
def load(reg,key):
    suffix,idx,_=spec[key];url=f"{root}{reg}_6_Portfolios_ME_{suffix}_CSV.zip"
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public historical research"}),timeout=25) as f:raw=f.read()
    z=zipfile.ZipFile(io.BytesIO(raw));name,=z.namelist()
    lines=z.read(name).decode("latin1").splitlines()
    starts=[i for i,l in enumerate(lines) if "value weighted" in l.lower().replace("-"," ") and "annual" in l.lower()]
    assert len(starts)==1,(name,starts)
    header=None;a={}
    for l in lines[starts[0]+1:]:
        c=next(csv.reader([l]))
        if not c or not any(x.strip() for x in c):
            if a:break
            continue
        if not re.fullmatch(r"\d{4}",c[0].strip()):
            if a:break
            if len(c)==7 and not c[0].strip():header=[x.strip() for x in c[1:]]
            elif len(c)==6:header=[x.strip() for x in c]
            continue
        assert header and len(header)==6 and len(c)==7,(name,l,header)
        y=int(c[0])
        if y in years:
            assert y not in a;a[y]=[float(x)/100 for x in c[1:]]
    assert sorted(a)==years,(name,sorted(a))
    assert all(math.isfinite(v) and v>-.99 for r in a.values() for v in r)
    h=header[3:];assert "BIG" in h[0].upper() and "BIG" in h[2].upper(),(name,h)
    # Accept only explicit economic-direction endpoints, no inferred column order.
    lo,hi=h[0].upper(),h[2].upper()
    assert (any(s in lo for s in ("LO","LOW","WEAK","CONSERVATIVE","GROWTH")) and any(s in hi for s in ("HI","HIGH","ROBUST","AGGRESSIVE","VALUE"))),(name,h)
    return {"source":{"url":url,"sha256":hashlib.sha256(raw).hexdigest(),"member":name,"header":header,"description":lines[:4]},"annual":{str(y):{"fav":a[y][3+idx],"mid":a[y][4],"opp":a[y][3+2-idx]} for y in years}}
def stats(a,lo,hi):
    x=[a[str(y)] for y in range(lo,hi+1)]
    d=[r["fav"]-r["mid"] for r in x];d2=[r["fav"]-r["opp"] for r in x]
    return dict(n=len(x),mean=statistics.mean(d),opposite=statistics.mean(d2),wins=sum(v>0 for v in d),drop_best2=statistics.mean(sorted(d)[:-2]))
def metric(a):
    v=1;peak=1;dd=0
    for r in a:v*=1+r;peak=max(peak,v);dd=min(dd,v/peak-1)
    return dict(cagr=v**(1/len(a))-1,year_end_mdd=dd,vol=statistics.stdev(a),mean=statistics.mean(a))
results={};errors={}
def safe(r,k):
    try:return (r,k,load(r,k),None)
    except Exception as e:return(r,k,None,repr(e))
with ThreadPoolExecutor(max_workers=4) as pool:
    fs=[pool.submit(safe,r,k) for r in regions for k in spec]
    for f in fs:
        r,k,v,e=f.result()
        if e:errors[f"{r}/{k}"]=e;print("FAIL",r,k,e,flush=True)
        else:
            v["periods"]={f"{lo}-{hi}":stats(v["annual"],lo,hi) for lo,hi in periods}
            results[f"{r}/{k}"]=v;print("OK",r,k,v["source"]["header"],flush=True)
aggregate={}
for k in spec:
    if all(f"{r}/{k}" in results for r in regions):
        a={str(y):{c:statistics.mean(results[f"{r}/{k}"]["annual"][str(y)][c] for r in regions) for c in ("fav","mid","opp")} for y in years}
        aggregate[k]={"annual":a,"periods":{f"{lo}-{hi}":stats(a,lo,hi) for lo,hi in periods},"regional_positive":sum(results[f"{r}/{k}"]["periods"]["1991-2025"]["mean"]>0 for r in regions)}
if all(k in aggregate for k in ("value","momentum")):
    v,m=aggregate["value"]["annual"],aggregate["momentum"]["annual"]
    arms={"value":[v[str(y)]["fav"] for y in years],"value_neutral":[v[str(y)]["mid"] for y in years],"momentum":[m[str(y)]["fav"] for y in years],"momentum_neutral":[m[str(y)]["mid"] for y in years]}
    arms["value_mom"]=[.5*a+.5*b for a,b in zip(arms["value"],arms["momentum"])]
    arms["neutral_mom"]=[.5*a+.5*b for a,b in zip(arms["value_neutral"],arms["momentum"])]
    arms["neutral_both"]=[.5*a+.5*b for a,b in zip(arms["value_neutral"],arms["momentum_neutral"])]
    portfolio={f"{lo}-{hi}":{k:metric(a[lo-1991:hi-1991+1]) for k,a in arms.items()} for lo,hi in periods}
    corr=statistics.correlation([v[str(y)]["fav"]-v[str(y)]["mid"] for y in years],[m[str(y)]["fav"]-m[str(y)]["mid"] for y in years])
else:portfolio={};corr=None
out=dict(mode="external_seen_history",retrieved=datetime.datetime.now(datetime.timezone.utc).isoformat(),results=results,errors=errors,aggregate=aggregate,portfolio=portfolio,value_mom_spread_corr=corr,limits=["Annual USD academic value-weighted returns, not actual execution; different characteristic universes.","Equal region and sleeve weights rebalanced annually, no costs. Drawdown annual end only.","Regions share global shocks; not independent samples. No future confirmation or PQM incremental alpha."])
Path("lab33/regional.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
print("SLX33_REGIONAL",json.dumps({"errors":errors,"aggregate":{k:{x:y for x,y in a.items() if x!="annual"} for k,a in aggregate.items()},"portfolio":portfolio,"corr":corr}),flush=True)
