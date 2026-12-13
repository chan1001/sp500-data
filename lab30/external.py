"""SLX30 external factor diagnostic, no trading simulation."""
import csv,io,json,zipfile,urllib.request,hashlib,math,statistics,re,datetime
from pathlib import Path
root="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
spec={"issuance":("25_Portfolios_ME_NI_5x5",0),"investment":("25_Portfolios_ME_INV_5x5",0),"accrual":("25_Portfolios_ME_AC_5x5",0),"profitability":("25_Portfolios_ME_OP_5x5",4),"momentum":("25_Portfolios_ME_Prior_12_2",4)}
years=list(range(1964,2026))
periods=[(1964,2025),(1964,1979),(1980,1999),(2000,2009),(2010,2025)]
def load(stem):
    url=root+stem+"_CSV.zip"
    with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM Research (noncommercial historical study)"}),timeout=25) as f:
        raw=f.read()
    z=zipfile.ZipFile(io.BytesIO(raw))
    name,=z.namelist()
    lines=z.read(name).decode("latin1").splitlines()
    starts=[i for i,l in enumerate(lines) if "value weighted" in l.lower().replace("-"," ") and "annual" in l.lower()]
    if len(starts)!=1:raise ValueError((stem,"annual value weighted section",starts))
    start=starts[0]
    header=None; a={}
    for line in lines[start+1:]:
        cols=next(csv.reader([line]))
        if not cols or not any(c.strip() for c in cols):
            if a:break
            continue
        if not re.fullmatch(r"\d{4}",cols[0].strip()):
            if a:break
            if len(cols)==26 and not cols[0].strip():header=[c.strip() for c in cols[1:]]
            elif len(cols)==25:header=[c.strip() for c in cols]
            elif len(cols)>1:print("HEADER_CANDIDATE",stem,len(cols),repr(line[:400]),flush=True)
            continue
        assert header and len(header)==25 and len(cols)==26,(stem,line)
        y=int(cols[0])
        if y in years:
            assert y not in a
            a[y]=[float(c)/100 for c in cols[1:]]
    assert sorted(a)==years,(stem,sorted(a))
    assert all(v> -0.99 and math.isfinite(v) for r in a.values() for v in r),stem
    # The five rightmost columns must be the biggest-size row with increasing characteristic.
    h=header[-5:]
    assert "BIG" in h[0].upper() and "BIG" in h[-1].upper(),(stem,h)
    print(stem,h,flush=True)
    return a,{"url":url,"sha256":hashlib.sha256(raw).hexdigest(),"member":name,"header":header,"description":lines[:3]}
def stats(a,ix,lo,hi):
    fav=[a[y][20+ix] for y in range(lo,hi+1)]
    mid=[a[y][22] for y in range(lo,hi+1)]
    opp=[a[y][20+4-ix] for y in range(lo,hi+1)]
    d=[f-m for f,m in zip(fav,mid)]
    x=[f-o for f,o in zip(fav,opp)]
    cagr=lambda r:math.prod(1+v for v in r)**(1/len(r))-1
    return dict(n=len(d),fav_cagr=cagr(fav),mid_cagr=cagr(mid),opp_cagr=cagr(opp),fav_minus_mid=statistics.mean(d),fav_minus_opp=statistics.mean(x),wins_mid=sum(v>0 for v in d),drop_best2_mid=statistics.mean(sorted(d)[:-2]))
out={"mode":"external_seen_history_descriptive","retrieved_utc":datetime.datetime.now(datetime.timezone.utc).isoformat(),"results":{},"errors":{}}
for key,(stem,ix) in spec.items():
    try:
        a,meta=load(stem)
        out["results"][key]={"source":meta,"periods":{f"{lo}-{hi}":stats(a,ix,lo,hi) for lo,hi in periods},"annual_spreads":{str(y):a[y][20+ix]-a[y][22] for y in years}}
    except Exception as e:
        out["errors"][key]=repr(e)
        print(key,repr(e),flush=True)
if "momentum" in out["results"]:
    m=out["results"]["momentum"]["annual_spreads"]
    for k,r in out["results"].items():
        r["correlation_with_momentum_spread"]=statistics.correlation([r["annual_spreads"][str(y)] for y in years],[m[str(y)] for y in years])
out["limits"]=["External revised research portfolios, not PQM universe, not PIT holdings, no trade costs.","Largest size quintile only; not SP500. Net share issuance is not shareholder yield; asset growth is not ROI. All history is retrospective.","No confirmatory hypothesis tests or parameter search. Annual correlations do not establish incremental return."]
Path("lab30/external.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n")
print(json.dumps({k:v["periods"] for k,v in out["results"].items()},indent=2),flush=True)
