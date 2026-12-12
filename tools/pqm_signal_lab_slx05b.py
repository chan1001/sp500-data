"""SLX05B: long-only public research style portfolios, independent capital sleeves.
Sources: official Ken French monthly value-weighted research portfolios.
No security-level selection, no daily MDD, no actual ETF investability or
trading cost model. Initial fixed 75/25 capital blend, reset at each January
start, using only previous month end NAV. Report uniform 50bp annual style
drag sensitivity, not actual turnover. Official source acquisition fails closed.
"""
import argparse,csv,io,json,re,hashlib,urllib.request,zipfile
from pathlib import Path
import duckdb,numpy as np,pandas as pd
from pqm_signal_lab_sl04a import load
from pqm_signal_lab_sl02b import load_bridge
from pqm_signal_lab_sl03b2 import decode_targets
from pqm_signal_lab_slx03e import allocate
from pqm_signal_lab_slx03c2 import cash_series
from pqm_signal_lab_sl04b3b4 import bootstrap
URL="https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/ftp/"
FILES={"value":"6_Portfolios_2x3_CSV.zip","profit":"6_Portfolios_ME_OP_2x3_CSV.zip","conservative":"6_Portfolios_ME_INV_2x3_CSV.zip","momentum":"6_Portfolios_ME_Prior_12_2_CSV.zip","market":"F-F_Research_Data_Factors_CSV.zip"}
def parse(raw,key):
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        files=[n for n in z.namelist() if n.lower().endswith(".csv")];assert len(files)==1
        text=z.read(files[0]).decode("utf-8-sig",errors="replace")
    lines=text.splitlines();rows=[];header=None;started=False
    for i,line in enumerate(lines):
        v=next(csv.reader([line]));tag=v[0].strip() if v else ""
        if re.fullmatch(r"\d{6}",tag):
            if not started:
                header=[x.strip() for x in next(csv.reader([lines[i-1]]))]
                # Verify first monthly block is value-weighted unless market factor file.
                if key!="market":assert "value weight" in " ".join(lines[max(0,i-5):i]).lower().replace("-"," "),lines[max(0,i-5):i]
                started=True
            rows.append([tag]+[float(x.strip()) for x in v[1:]])
        elif started:break
    assert rows and header and len(header)==len(rows[0]),(key,header)
    df=pd.DataFrame(rows,columns=["date"]+header[1:]);df.index=pd.PeriodIndex(df.pop("date"),freq="M")
    assert df.index.is_unique and df.index.is_monotonic_increasing
    if key=="market":
        assert "Mkt-RF" in df and "RF" in df;series=df["Mkt-RF"]+df["RF"]
    else:
        assert len(df.columns)==6,(key,header)
        col=df.columns[3 if key=="conservative" else 5]
        assert "BIG" in col.upper() or "ME2" in col.upper(),(key,col)
        if key=="conservative":assert any(v in col.lower() for v in ("loinv","conservative","lo inv")),(key,col)
        else:assert any(v in col.lower() for v in ("hi","robust","high")),(key,col)
        series=df[col]
    series=series.loc["1963-07":"2025-12"]/100
    assert len(series)==750 and series.notna().all() and (series>-.99).all() and (series<2).all(),(key,len(series))
    return series,header
def metrics(r):
    r=np.array(r,float);nav=np.r_[1,np.cumprod(1+r)]
    return dict(cagr=float(nav[-1]**(12/len(r))-1),monthly_mdd=float(np.min(nav/np.maximum.accumulate(nav)-1)),vol=float(r.std(ddof=1)*np.sqrt(12)),terminal=float(nav[-1]))
def mix(r,s,drag=0):
    w=np.array([.75,.25]);nav=[];turn=0
    for i,t in enumerate(r.index):
        if t.month==1:
            turn+=float(np.abs(w/w.sum()-[.75,.25]).sum());w=w.sum()*np.array([.75,.25])
        prior=w.sum();w*=1+np.array([r.loc[t],(1+s.loc[t])*(1-drag)**(1/12)-1])
        nav.append(w.sum()/prior-1)
    return pd.Series(nav,index=r.index),turn
def main():
    a=argparse.ArgumentParser()
    for k in ("root","bridge","targets","out"):a.add_argument("--"+k)
    a.add_argument("--selftest",action="store_true");a=a.parse_args()
    d=pd.period_range("2006-01",periods=12,freq="M")
    z=pd.Series(.01,index=d);q,t=mix(z,z);np.testing.assert_allclose(q,z)
    print("PASS separate capital annual rebalance parity")
    if a.selftest:return
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    data={};sources={};errs={}
    for k,name in FILES.items():
        try:
            req=urllib.request.Request(URL+name,headers={"User-Agent":"PQM-Signal-Lab research"})
            raw=urllib.request.urlopen(req,timeout=15).read();s,head=parse(raw,k)
            (out/name).write_bytes(raw);data[k]=s;sources[k]=dict(url=URL+name,sha256=hashlib.sha256(raw).hexdigest(),header=head,months=len(s))
        except Exception as e:errs[k]=str(e)
    result=dict(status="OK" if len(data)==len(FILES) else "BLOCKED_SOURCE",sources=sources,errors=errs,standalone=[],mixed=[],limits=["Research portfolio total returns, not actual funds; no security level costs. Monthly drawdown understates intramonth risk. 25% sleeve annual reset, no transfer fee; 50bp annual sleeve drag sensitivity.","US large-size portfolios use NYSE size breakpoint, not S&P500 only. Data retrospectively updated, not vintage PIT individual statements. No production changes."])
    if result["status"]=="OK":
        q=pd.DataFrame(data)
        q["style_equal"]=q[["value","profit","conservative","momentum"]].mean(axis=1)
        q["profit_momentum"]=q[["profit","momentum"]].mean(axis=1)
        q["value_profit"]=q[["value","profit"]].mean(axis=1)
        periods={"full":("1963-07","2025-12"),"early":("1963-07","1979-12"),"gold_bear":("1980-01","1999-12"),"2000s":("2000-01","2009-12"),"2010s":("2010-01","2019-12"),"recent":("2020-01","2025-12"),"paired":("2006-01","2025-12")}
        for k in q:
            result["standalone"].append(dict(model=k,periods={lab:metrics(q[k].loc[lo:hi]) for lab,(lo,hi) in periods.items()}))
        result["excess_correlations"]=q.drop(columns="market").sub(q.market,axis=0).corr().to_dict()
        dates,names,px,spy,m,hashes=load(a.root);f,meta=load_bridge(a.bridge);t,tm=decode_targets(a.targets,a.bridge)
        ds=dates[dates>=pd.Timestamp("1999-12-31")]
        assert len(ds)==6540 and np.array_equal(ds.to_numpy(dtype="datetime64[ns]"),f.index.to_numpy(dtype="datetime64[ns]"))
        with duckdb.connect(":memory:") as c:
            c.read_parquet(str(Path(a.root)/"data/prices.parquet")).create_view("p")
            zz=c.execute("SELECT date,adj_close FROM p WHERE ticker='GLD' AND isfinite(adj_close) AND adj_close>0 AND coalesce(source,'')<>'carried-patch' ORDER BY date").df()
        zz.date=pd.to_datetime(zz.date);assert zz.date.is_unique
        gp=zz.set_index("date").adj_close.reindex(dates).to_numpy()
        start=dates.get_loc(pd.Timestamp("2005-12-30"));d=dates[start:];assert np.isfinite(gp[start:]).all()
        cr,cm=cash_series(dates,out);assert cr is not None and np.isfinite(cr[start:]).all()
        ix={k:i for i,k in enumerate(names)};cols=sorted(set(ix[k] for k in t.ticker));ii={names[j]:i for i,j in enumerate(cols)}
        champ=np.zeros((len(ds),len(cols)))
        for r in t.itertuples(index=False):champ[ds.get_loc(pd.Timestamp(r.date))+1,ii[r.ticker]]=r.w
        np.testing.assert_allclose(champ[1:].sum(axis=1),f.lock_target_exposure.to_numpy()[1:],atol=1e-12,rtol=0)
        cw=champ[ds.get_loc(d[0]):].copy();cw[0]=0
        mo=d.to_period("M");monthly=np.r_[False,mo[1:]!=mo[:-1]];annual=monthly & np.r_[False,d.month[:-1]==12]
        zero=np.zeros(len(d));one=np.r_[0.,np.ones(len(d)-1)]
        gold={"G0":(1,0,zero,1),"G1":(.9,.1,zero,.1),"G2":(1,0,.5*one,.2),"G3":(.95,.05,.25*one,.2),"G4":(1,0,.5*one,1),"G5":(.9,.1,.25*one,.2)}
        for g,(scale,floor,frac,cap) in gold.items():
            nav,st,_,_=allocate(px[start:,cols],gp[start:],cw*scale,frac,annual,monthly,10,1.,cr[start:],floor,cap)
            r=pd.Series(nav,index=d.to_period("M")).groupby(level=0).last().pct_change().dropna()
            assert r.index.equals(q.loc["2006-01":"2025-12"].index)
            result["mixed"].append(dict(gold=g,style="none",drag=0,metrics=metrics(r),pre2024=metrics(r.loc[:"2023-12"])))
            for k in q:
                for drag in (0,.005):
                    rr,tr=mix(r,q[k].reindex(r.index),drag)
                    ratio=np.log1p(rr)-np.log1p(r)
                    result["mixed"].append(dict(gold=g,style=k,drag=drag,metrics=metrics(rr),pre2024=metrics(rr.loc[:"2023-12"]),transfer_turnover=tr,annual_log=float(ratio.mean()*12),bootstrap=bootstrap(ratio) if drag==0 else []))
        q.to_csv(out/"slx05b_styles.csv")
    (out/"slx05b.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("SLX05B_RESULT "+json.dumps(result,separators=(",",":"),allow_nan=False))
if __name__=="__main__":main()
