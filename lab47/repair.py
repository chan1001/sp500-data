"""Fixed SLOOS original-report audit, historical condition diagnostics only."""
import re,json,time,datetime as dt,hashlib,urllib.request,urllib.error,urllib.parse,io
from pathlib import Path
from bs4 import BeautifulSoup
import pandas as pd,numpy as np
out=Path("lab47/repair");out.mkdir(parents=True,exist_ok=True);rawdir=out/"raw";rawdir.mkdir(exist_ok=True)
index="https://www.federalreserve.gov/data/sloos.htm"
res={"sources":[],"years":[],"status":"not_admitted"}
blocked=False
def fetch(url,name):
    global blocked
    if blocked:raise RuntimeError("access guard")
    assert urllib.parse.urlparse(url).hostname=="www.federalreserve.gov"
    z=dict(url=url,file=name,utc=dt.datetime.now(dt.timezone.utc).isoformat());res["sources"].append(z)
    try:
        time.sleep(1.2)
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public research data"}),timeout=15) as f:b=f.read(5_000_001)
        assert 0<len(b)<=5_000_000
        (rawdir/name).write_bytes(b);z.update(status="ok",sha256=hashlib.sha256(b).hexdigest(),size=len(b))
        return BeautifulSoup(b,"lxml")
    except urllib.error.HTTPError as e:
        z.update(status="error",error=repr(e));blocked=e.code in (401,403,429);raise
    except Exception as e:z.update(status="error",error=repr(e));raise
def chart(soup,year,quarter,latest):
    candidates=[]
    for tab in soup.find_all("table"):
        text=" ".join(tab.stripped_strings).lower()
        if not all(w in text for w in ("tightening standards","stronger demand","c&i loans")):continue
        rows={}
        for tr in tab.find_all("tr"):
            cells=[" ".join(c.stripped_strings) for c in tr.find_all(["td","th"],recursive=False)]
            if not cells:continue
            m=re.fullmatch(r"(\d{4})\s*[:\-]\s*([1-4])",cells[0])
            if not m:continue
            key=tuple(map(int,m.groups()))
            assert key not in rows and len(cells)==7,(key,cells)
            rows[key]=cells[1:]
        if (year,quarter) in rows:candidates.append(rows)
    assert len(candidates)==1,("ambiguous table",year,quarter,len(candidates))
    rows=candidates[0]
    assert max(rows)<=latest,(max(rows),latest)
    return rows
def parse(cells):
    a=float(cells[0].replace("−","-"));b=float(cells[4].replace("−","-"))
    assert -100<=a<=100 and -100<=b<=100
    return a,b

# Reuse all archived bytes. No repeated requests for acquired pages.
old=Path("lab47/results")
old_summary=json.loads((old/"summary.json").read_text())
records={x["file"]:x for x in old_summary["sources"]}
def cached(name):
    r=records[name];b=(old/"raw"/name).read_bytes()
    assert hashlib.sha256(b).hexdigest()==r["sha256"]
    return BeautifulSoup(b,"lxml")
def norm(t):return " ".join(t.split())
for y in range(2009,2024):
    z={"survey_year":y};res["years"].append(z)
    try:
        prev=next(x for x in old_summary["years"] if x["survey_year"]==y)
        if prev["status"]=="ok":
            cached(f"{y}_report.html");cached(f"{y}_chart.html");z.update(prev);continue
        name=f"{y}_report.html";s=cached(name);base=records[name]["url"]
        txt=norm(" ".join(s.stripped_strings))
        assert re.search(r"October\s+"+str(y)+r"\s+Senior Loan Officer",txt,re.I),("title",y)
        m=re.search(r"(?:Last\s+Update[d]?|Release\s+Date)\s*:\s*((?:October|November|December)\s+\d{1,2},\s*"+str(y)+r")",txt,re.I)
        assert m,("release",y)
        release=dt.datetime.strptime(m[1].title(),"%B %d, %Y").date()
        if y==2017:
            # Official chart link is mislabeled July and lacks Q4. Same issue Table1, Q1A/Q4A counts.
            links={urllib.parse.urljoin(base,a["href"]) for a in s.find_all("a",href=True) if norm(a.get_text()).lower()=="table 1"}
            assert len(links)==1
            c=fetch(links.pop(),"2017_table1.html")
            assert "October 2017" in c.title.get_text() and "Status of policy as of October 2017" in norm(c.get_text())
            def counts(labels,expected):
                for tab in c.find_all("table"):
                    cells=[[norm(x.get_text()) for x in tr.find_all(["td","th"],recursive=False)] for tr in tab.find_all("tr")]
                    found={a[0].lower():a[1:] for a in cells if a}
                    if all(k in found for k in labels+["total"]):
                        vals=[int(found[k][0]) for k in labels+["total"]]
                        # First matching question is large/middle-market; validate exact published counts.
                        assert vals==expected,(labels,vals)
                        assert sum(vals[:-1])==vals[-1]
                        return vals
                raise ValueError("missing table1")
            v=counts(["tightened considerably","tightened somewhat","remained basically unchanged","eased somewhat","eased considerably"],[0,0,65,6,0,71])
            d=counts(["substantially stronger","moderately stronger","about the same","moderately weaker","substantially weaker"],[0,10,43,18,0,71])
            z.update(status="ok",release_or_update=str(release),tight=round(100*(v[0]+v[1]-v[3]-v[4])/v[5],1),demand=round(100*(d[0]+d[1]-d[3]-d[4])/d[5],1),source_counts={"Q1A":v,"Q4A":d},source_note="October Table1, chart link incorrectly July")
        else:
            links={urllib.parse.urljoin(base,a["href"]) for a in s.find_all("a",href=True) if norm(a.get_text()).lower()=="chart data"}
            assert len(links)==1,("chart links",links)
            c=fetch(links.pop(),f"{y}_chart.html")
            rows=chart(c,y,4,(y,4));v,d=parse(rows[y,4])
            z.update(status="ok",release_or_update=str(release),tight=v,demand=d,source_cells=rows[y,4])
    except Exception as e:z.update(status="error",error=repr(e))
    print("YEAR",json.dumps(z),flush=True)
# Archived July 2024 compilation, retrospective long context only.
try:
    s=cached("2024_july_chart.html")
    rows=chart(s,2023,4,(2024,3))
    long=[]
    for y in range(1990,2024):
        cells=rows[y,4];v=float(cells[0].replace("−","-"));assert -100<=v<=100
        long.append(dict(year=y+1,tight=v))
    b=pd.DataFrame(long).merge(pd.read_csv("lab28/common.csv"),on="year",validate="one_to_one");assert len(b)==34
    b["stock_cash"]=b.sp500_tr-b.bill3m_proxy;b["gold_cash"]=b.gold_price-b.bill3m_proxy;b["bond_cash"]=b.ust10_model-b.bill3m_proxy
    def stats(z,cols):
        r={"n":len(z),"years":z.year.tolist()}
        for c in cols:
            x=z[c];r[c]=dict(mean=float(x.mean()) if len(x) else None,drop_abs1=float(x.drop(x.abs().idxmax()).mean()) if len(x)>1 else None)
        return r
    def groups(a,key,cols):
        return {period:{str(flag):stats(z.loc[cond],cols) for flag,cond in [(True,z[key]),(False,~z[key])]} for period,z in [("full",a),("early",a[a.year<=2007]),("late",a[a.year>=2008])]}
    b["tight_flag"]=b.tight>0
    res["retrospective_long"]=groups(b,"tight_flag",["stock_cash","gold_cash","bond_cash"])
    b.to_csv(out/"long.csv",index=False)
    ok=[z for z in res["years"] if z["status"]=="ok"]
    res["vintage_comparison"]=[dict(year=z["survey_year"],original=z["tight"],later=float(b.loc[b.year==z["survey_year"]+1,"tight"].item())) for z in ok]
except Exception as e:res["long_error"]=repr(e)
try:
    assert len(res["years"])==15 and all(z["status"]=="ok" for z in res["years"]),"incomplete original report coverage"
    a=pd.DataFrame(res["years"]);a["year"]=a.survey_year+1
    a=a.merge(pd.read_csv("lab28/common.csv"),on="year",validate="one_to_one")
    a=a.merge(pd.read_csv("lab42/results/annual_log.csv").rename(columns={"date":"year"}),on="year",validate="one_to_one")
    assert len(a)==15
    a["stock_cash"]=a.sp500_tr-a.bill3m_proxy;a["gold_cash"]=a.gold_price-a.bill3m_proxy;a["bond_cash"]=a.ust10_model-a.bill3m_proxy
    a["mom_edge"]=a.mom__primary-a.SPY__primary;a["r35_edge"]=a.old_R35__primary-a.SPY__primary;a["cashflow_edge"]=a.old_margin_broad__primary-a.old_margin_mom_broad__primary
    cols=["stock_cash","gold_cash","bond_cash","mom_edge","r35_edge","cashflow_edge"]
    a["tight_flag"]=a.tight>0;a["weak_demand"]=a.demand<0
    res["conditions"]={}
    for k in ("tight_flag","weak_demand"):
        res["conditions"][k]={period:{str(v):stats(z[z[k]==v],cols) for v in (False,True)} for period,z in [("full",a),("early",a[a.year<=2016]),("late",a[a.year>=2017])]}
    res["corr_tight"]={k:float(a.tight.corr(a[k])) for k in cols}
    for src,path in (("spf","lab45/results/annual.csv"),("curve","lab46/results/annual.csv")):
        q=pd.read_csv(path)[["year","flag"]].rename(columns={"flag":src})
        a=a.merge(q,on="year",validate="one_to_one")
    res["overlap"]={k:dict(n=int(a[k].sum()),both=int((a[k]&a.tight_flag).sum())) for k in ("spf","curve")}
    a[["year","release_or_update","tight","demand","tight_flag","weak_demand","spf","curve"]+cols].to_csv(out/"conditions.csv",index=False)
    res["status"]="historical_diagnostic"
    # Frozen original eligibility: formation 2020–23 active for these outcomes.
    cv=json.loads(Path("lab19/results/result.json").read_text())["coverage"]
    active={r["year"]+1 for r in cv if r["margin_broad"]["active"]}
    aa=a[a.year.isin(active)]
    res["cashflow_active_only"]={k:{str(v):stats(aa[aa[k]==v],["cashflow_edge"]) for v in (False,True)} for k in ("tight_flag","weak_demand")}
    res["cashflow_active_years"]=aa.year.tolist()
except Exception as e:res["primary_error"]=repr(e)
res["limits"]=["No trading rule. Original archived report pages may be corrected; Last Update is conservative availability bound, not certified first release. Later compilation is retrospective only.","Annual outcome horizon; survey refers previous three months. Cashflow proxy includes fallback years, not verified active-only. Small overlapping economic regimes, no causal or significance claim.","No production changes, no promotion or future validation."]
(out/"summary.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
print("SLX47",json.dumps(res),flush=True)
