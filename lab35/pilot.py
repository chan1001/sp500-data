"""Fixed Form345 source pilot, no returns, no new data beyond two quarters."""
import io,zipfile,hashlib,urllib.request,urllib.error,json,datetime
from pathlib import Path
import pandas as pd,numpy as np
out=Path("lab35/results");out.mkdir(parents=True,exist_ok=True)
panel=pd.read_csv("lab31/results/panel.csv.gz",dtype={"cik":str})
summ={};stop=False
for y in (2018,2024):
    k=f"{y}q4";url=f"https://www.sec.gov/files/structureddata/data/insider-transactions-data-sets/{k}_form345.zip"
    z={"url":url,"utc":datetime.datetime.now(datetime.timezone.utc).isoformat()};summ[k]=z
    if stop:z["status"]="not_attempted_access_guard";continue
    try:
        with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM public-data research","Accept-Encoding":"identity"}),timeout=45) as r:b=r.read(80_000_001)
        assert 0<len(b)<=80_000_000
        (out/(k+".zip")).write_bytes(b);z["sha256"]=hashlib.sha256(b).hexdigest();z["size"]=len(b)
        ar=zipfile.ZipFile(io.BytesIO(b));assert ar.testzip() is None
        tables={Path(n).stem.upper():n for n in ar.namelist() if n.lower().endswith(".tsv")}
        z["tables"]={}
        def get(t):
            df=pd.read_csv(ar.open(tables[t]),sep="\t",dtype=str,keep_default_na=False,low_memory=False)
            z["tables"][t]={"n":len(df),"headers":list(df.columns)}
            return df
        s=get("SUBMISSION");o=get("REPORTINGOWNER");a=get("NONDERIV_TRANS");f=get("FOOTNOTES")
        key="ACCESSION_NUMBER";cik="ISSUERCIK";owner="RPTOWNERCIK";tk="NONDERIV_TRANS_SK"
        assert set([key,cik,"FILING_DATE","DOCUMENT_TYPE","ISSUERTRADINGSYMBOL"])<=set(s) or set([key,cik,"FILING_DATE","FORM_TYPE","ISSUERTRADINGSYMBOL"])<=set(s)
        assert set([key,owner,"RPTOWNER_RELATIONSHIP"])<=set(o)
        assert set([key,tk,"TRANS_DATE","TRANS_CODE","TRANS_SHARES","TRANS_PRICEPERSHARE","TRANS_ACQUIRED_DISP_CD","SECURITY_TITLE","DIRECT_INDIRECT_OWNERSHIP"])<=set(a)
        assert s[key].is_unique and not a.duplicated([key,tk]).any()
        assert a[key].isin(s[key]).all() and o[key].isin(s[key]).all()
        p=panel[panel.year==y];cut=pd.Timestamp(p.date.unique().item())
        u=p[p.prior&p.unique].copy();assert u.cik.is_unique
        ids=set(u.cik);z.update(full_universe=len(p),identity_eligible=len(u))
        s[cik]=s[cik].str.zfill(10)
        s["filed"]=pd.to_datetime(s.FILING_DATE,format="mixed",errors="coerce")
        form="DOCUMENT_TYPE" if "DOCUMENT_TYPE" in s else "FORM_TYPE"
        z["invalid_filing_date"]=int(s.filed.isna().sum());assert z["invalid_filing_date"]==0
        window=s[(s.filed>=pd.Timestamp(f"{y}-10-01"))&(s.filed<cut)]
        m=window[window[cik].isin(ids)]
        z["mapped_filing_issuers"]=int(m[cik].nunique());z["mapped_form4_amendments"]=int((m[form]=="4/A").sum())
        m=m[m[form]=="4"]
        t=a[(a.TRANS_CODE=="P")&(a.TRANS_ACQUIRED_DISP_CD=="A")].merge(m,on=key,validate="many_to_one")
        t["shares_num"]=pd.to_numeric(t.TRANS_SHARES,errors="coerce");t["price_num"]=pd.to_numeric(t.TRANS_PRICEPERSHARE,errors="coerce")
        t["trans_day"]=pd.to_datetime(t.TRANS_DATE,format="mixed",errors="coerce")
        good=(t.shares_num>0)&(t.price_num>0)&np.isfinite(t.shares_num)&np.isfinite(t.price_num)&(t.trans_day<=t.filed)&t.trans_day.notna()
        z["candidate_rows"]=len(t);z["invalid_amount_or_date"]=int((~good).sum())
        t=t[good].copy();t["dollars"]=t.shares_num*t.price_num
        # Keep all nonderivative P rows for review; do not certify class or open-market semantics.
        og=o[o[key].isin(t[key])].copy()
        owner_sets=og.groupby(key)[owner].agg(lambda x:sorted(set(v for v in x if v.strip() and v.isdigit() and int(v)>0)))
        t["owner_count"]=t[key].map(owner_sets.map(len)).fillna(0).astype(int)
        t["single_owner"]=t[key].map(owner_sets.map(lambda x:x[0] if len(x)==1 else ""))
        one=t[t.owner_count==1]
        clusters=one.groupby(cik).single_owner.nunique()
        z.update(purchase_rows=len(t),purchase_issuers=int(t[cik].nunique()),multi_owner_rows=int((t.owner_count>1).sum()),no_owner_rows=int((t.owner_count==0).sum()),single_owner_rows=len(one),cluster_issuers=int((clusters>=2).sum()),titles={str(k):int(v) for k,v in t.SECURITY_TITLE.value_counts().items()},status="ok")
        t.to_csv(out/(k+"_events.csv"),index=False)
        og.to_csv(out/(k+"_owners.csv"),index=False)
        f[f[key].isin(t[key])].to_csv(out/(k+"_footnotes.csv"),index=False)
        z["cluster_candidates"]=[{"cik":c,"ticker":u.set_index("cik").loc[c,"ticker"],"owners":int(n)} for c,n in clusters.items() if n>=2]
    except urllib.error.HTTPError as e:
        z.update(status="blocked",error=str(e));stop=e.code in (403,429)
    except Exception as e:z.update(status="failed",error=repr(e))
    print("PILOT",k,json.dumps(z),flush=True)
(out/"summary.json").write_text(json.dumps({"mode":"source_feasibility_no_returns","quarters":summ,"limits":["Current archived structured extract, not original filing completeness or historical vintage proof.","Year-end issuer mapping is diagnostic only and not event-date membership.","Code P may be private purchase; security class and amendment reconciliation not verified.","Cluster counts are candidates only. No missing-as-zero, no return test."]},indent=2)+"\n")
