"""SPF source and fixed annual diagnostic. No retries or optimization."""
import json,hashlib,datetime as dt,urllib.request,urllib.error,re,io
from pathlib import Path
import numpy as np,pandas as pd
o=Path("lab45/results");o.mkdir(parents=True,exist_ok=True)
urls={"mean.xlsx":"https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/data-files/files/Mean_RECESS_Level.xlsx?hash=177B473A08F05FE5EF62292B36352526&sc_lang=en","dates.txt":"https://www.philadelphiafed.org/-/media/FRBP/Assets/Surveys-And-Data/survey-of-professional-forecasters/spf-release-dates.txt?hash=673DDAC864F629E70FEF0DCB88934863&la=en&sc_lang=en"}
res={"sources":{},"status":"not_admitted"}
blocked=False
for name,url in urls.items():
    r=dict(url=url,utc=dt.datetime.now(dt.timezone.utc).isoformat());res["sources"][name]=r
    if blocked:r["status"]="not_attempted";continue
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public research data"}),timeout=25) as f:b=f.read(5000001)
        assert 0<len(b)<=5000000
        (o/name).write_bytes(b);r.update(status="ok",sha256=hashlib.sha256(b).hexdigest(),bytes=len(b))
    except urllib.error.HTTPError as e:
        r.update(status="error",error=repr(e));blocked=e.code in (401,403,429)
    except Exception as e:r.update(status="error",error=repr(e))
    print(name,r,flush=True)
try:
    assert all(r["status"]=="ok" for r in res["sources"].values())
    book=pd.ExcelFile(o/"mean.xlsx")
    res["sheets"]=book.sheet_names
    tables=[]
    for sheet in book.sheet_names:
        t=pd.read_excel(book,sheet_name=sheet,header=None)
        for i,row in t.head(12).iterrows():
            cols=[str(x).strip().upper() for x in row]
            if {"YEAR","QUARTER","RECESS2"}<=set(cols):
                a=t.iloc[i+1:].copy();a.columns=cols;tables.append(a[["YEAR","QUARTER","RECESS2"]])
    assert len(tables)==1,"no unique expected table"
    q=tables[0].apply(pd.to_numeric,errors="coerce").dropna(subset=["YEAR","QUARTER"])
    assert (q.YEAR%1==0).all() and q.QUARTER.isin([1,2,3,4]).all()
    q=q[q.QUARTER.eq(4)&q.YEAR.between(1990,2023)].copy()
    assert len(q)==34 and q.YEAR.is_unique and q.RECESS2.between(0,100).all()
    dates={};year=None
    for line in (o/"dates.txt").read_text(encoding="utf-8-sig").splitlines():
        m=re.match(r"^\s*(?:(\d{4})\s+)?Q([1-4])\s+(\d+/\d+/\d+)\**\s+(\d+/\d+/\d+)\**\s*$",line)
        if not m:continue
        if m[1]:year=int(m[1])
        assert year is not None
        t=dt.datetime.strptime(m[4],"%m/%d/%y").date()
        assert t.year==year
        dates[year,int(m[2])]=t
    q["release"]=[str(dates[int(y),4]) for y in q.YEAR]
    assert all(dt.date.fromisoformat(t)<dt.date(int(y),12,31) for y,t in zip(q.YEAR,q.release))
    # Original report print precision anchors, fixed before outcomes.
    anchors={2008:(74.78,.0051),2022:(47.2,.0501)}
    res["anchor_checks"]={str(y):dict(archived=float(q.loc[q.YEAR.eq(y),"RECESS2"].item()),published=v,tolerance=tol) for y,(v,tol) in anchors.items()}
    assert all(abs(x["archived"]-x["published"])<=x["tolerance"] for x in res["anchor_checks"].values()),"anchor mismatch"
    q["year"]=q.YEAR.astype(int)+1
    a=pd.read_csv("lab28/common.csv").merge(q[["year","release","RECESS2"]],on="year",validate="one_to_one").sort_values("year")
    assert list(a.year)==list(range(1991,2025))
    a["flag"]=a.RECESS2>=30
    a["stock_weight"]=np.where(a.flag,.3,.6)
    s=a.sp500_tr;b=a.ust10_model;g=a.gold_price;c=a.bill3m_proxy;w=a.stock_weight
    a["dynamic"]=w*s+.3*b+.1*g+(.6-w)*c
    a["static"]=.6*s+.3*b+.1*g
    a["matched"]=w.mean()*s+.3*b+.1*g+(.6-w.mean())*c
    a["cash_reserve"]=.6*s+.3*b+.1*c
    a["stock_cash"]=s-c;a["stock_bond"]=s-b;a["gold_cash"]=g-c
    a.to_csv(o/"annual.csv",index=False)
    def metric(x):
        v=np.r_[1,np.cumprod(1+x)]
        return dict(cagr=float(v[-1]**(1/len(x))-1),mdd=float((v/np.maximum.accumulate(v)-1).min()),vol=float(x.std(ddof=1)))
    res["metrics"]={};res["pairs"]={}
    for name,z in [("full",a),("early",a[a.year<=2007]),("late",a[a.year>=2008])]:
        res["metrics"][name]={k:metric(z[k]) for k in ("dynamic","static","matched","cash_reserve")}
        res["pairs"][name]={}
        for k in ("static","matched"):
            x=np.log1p(z.dynamic)-np.log1p(z[k])
            res["pairs"][name][k]=dict(mean=float(x.mean()),wins=int((x>1e-12).sum()),dropbest2=float(x.sort_values().iloc[:-2].mean()))
    res["conditions"]={str(v):dict(n=len(z),years=z.year.tolist(),means={k:float(z[k].mean()) for k in ("stock_cash","stock_bond","gold_cash")}) for v,z in a.groupby("flag")}
    prior=pd.read_csv("lab42/results/annual_log.csv").rename(columns={"date":"year"})
    m=a.merge(prior,on="year",validate="one_to_one")
    assert len(m)==15
    m["cashflow_edge"]=m.old_margin_broad__primary-m.old_margin_mom_broad__primary
    m["momentum_edge"]=m.mom__primary-m.SPY__primary
    m["r35_edge"]=m.old_R35__primary-m.SPY__primary
    m["survey_edge"]=np.log1p(m.dynamic)-np.log1p(m.static)
    res["correlations_2010_24"]={k:float(m.survey_edge.corr(m[k])) if m.survey_edge.std()>0 else None for k in ("cashflow_edge","momentum_edge","r35_edge","gold_cash")}
    res["mean_stock"]=float(w.mean());res["status"]="historical_diagnostic"
except Exception as e:res["error"]=repr(e)
res["limits"]=["All seen history. Survey table current historical compilation, two contemporary anchor checks not full vintage audit.","Next-quarter GDP decline probability not NBER recession. Annual holding mismatched horizon, fixed proxy asset returns and no costs, year-end drawdowns only.","No new promotion, no threshold search. Conditional results descriptive; historical correlation only."]
(o/"summary.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
print("SLX45",json.dumps(res),flush=True)
