"""Independent audit of sealed SLX42, no changed picks or trading tests."""
import sys,json,hashlib
from pathlib import Path
import pandas as pd,numpy as np,duckdb
from pqm_signal_lab_sl04a import load
o=Path("lab43/results");o.mkdir(parents=True,exist_ok=True)
p=pd.read_csv("lab31/results/panel.csv.gz",dtype={"cik":str})
g=pd.read_csv("lab42/results/identity_gaps.csv",dtype={"cik":str})
old=pd.read_csv("lab42/results/link_summary.csv")
assert not g.duplicated(["year","arm","ticker"]).any()
p=p.rename(columns={"year":"formation_year"})
assert not p.duplicated(["formation_year","ticker"]).any()
g["formation_year"]=g.year-1
j=g.merge(p[["formation_year","ticker","cik","prior","unique","sic"]],on=["formation_year","ticker"],suffixes=("_old","_verified"),validate="many_to_one",indicator=True)
assert len(j)==len(g) and j._merge.eq("both").all()
assert j.cik_old.fillna("").eq(j.cik_verified.fillna("")).all()
assert j.prior_old.eq(j.prior_verified).all()
assert j.unique_verified.dtype==bool and j.prior_verified.dtype==bool
j["linked"]=j.prior_verified&j.unique_verified
j["gap"]=j.first_missing.notna()
j["known"]=j.known_cash
j["unknown_gap"]=j.gap&~j.known
j["malformed_unique"]=j.unique_old.astype(str).str.contains("bound method")
j["embedded_unique"]=j.unique_old.astype(str).str.extract(r"(?m)^unique\s+(True|False)\s*$")[0]
em=j.embedded_unique.notna()
assert j.loc[em,"embedded_unique"].eq(j.loc[em,"unique_verified"].astype(str)).all()
picks=json.load(open("lab42/results/picks.json"))["picks"]
want={(int(y),k,t) for y,arms in picks.items() for k,ts in arms.items() for t in ts}
assert want==set(zip(j.year,j.arm,j.ticker))
a=j.groupby("arm").agg(slots=("ticker","size"),linked_correct=("linked","sum"),prior=("prior_verified","sum"),unique=("unique_verified","sum"),gap=("gap","sum"),terms=("known","sum"),unknown_gap=("unknown_gap","sum"),malformed=("malformed_unique","sum")).reset_index()
a=a.merge(old[["arm","linked"]].rename(columns={"linked":"linked_reported"}),on="arm")
a["link_overstatement"]=a.linked_reported-a.linked_correct
acc=pd.read_csv("lab42/results/accounting.csv")
ac=acc[(acc.sc=="primary")&acc.key.isin(a.arm)].set_index("key")
a["executed_gap"]=a.arm.map(ac.missing_events)
a["executed_terms"]=a.arm.map(ac.verified_events)
a.to_csv(o/"identity_summary.csv",index=False)
j[["year","arm","ticker","cik_verified","prior_verified","unique_verified","linked","sic_verified","first_missing","known","unknown_gap","malformed_unique"]].to_csv(o/"identity_corrected.csv",index=False)
j.loc[j.gap,["year","arm","ticker","cik_verified","linked","first_missing","known"]].to_csv(o/"gaps.csv",index=False)
# Frozen price and volume gate, exact parity to prior formation coverage.
dates,names,px,spy,m,h=load(Path(sys.argv[1]))
db=duckdb.connect();db.execute("set threads=2")
db.read_parquet(str(Path(sys.argv[1])/"data/prices.parquet")).create_view("p")
db.register("idx",pd.DataFrame({"ticker":names,"i":np.arange(len(names))}))
db.register("calendar",pd.DataFrame({"date":dates,"j":np.arange(len(dates))}))
r=db.execute("""select i,j,volume v,dense_rank() over(order by source) src from p join idx using(ticker) join calendar using(date)
where year(date)>=2009 and volume>0 and isfinite(volume) and stock_splits in (0,1) and source is not null and source!='carried-patch'""").fetchnumpy()
v=np.full(px.shape,np.nan);src=np.zeros(px.shape,dtype=np.int16);v[r["j"],r["i"]]=r["v"];src[r["j"],r["i"]]=r["src"];del r
co=pd.read_csv("lab42/results/coverage.csv",parse_dates=["date"])
rows=[]
for q in co.itertuples():
    k=dates.get_loc(q.date);ids=m[m.date==q.date].col_id.to_numpy(int)
    ids=ids[np.isfinite(px[k-252:k+1,ids]).all(0)]
    vol=v[k-62:k+1,ids];u=src[k-62:k+1,ids]
    complete=np.isfinite(vol).all(0);ok=complete&(u.min(0)==u.max(0))
    assert len(ids)==q.price and int(ok.sum())==q.volume
    future=np.isfinite(px[k+1:k+254,ids]).all(0) if k+253<len(dates) else None
    for label,mask in (("included",ok),("excluded",~ok)):
        z=dict(date=str(q.date.date()),group=label,n=int(mask.sum()),incomplete_volume=int((mask&~complete).sum()),mixed_source=int((mask&complete&~ok).sum()),future_n=int(mask.sum()) if future is not None else 0,future_gap=int((mask&~future).sum()) if future is not None else 0)
        rows.append(z)
z=pd.DataFrame(rows);z.to_csv(o/"volume_audit.csv",index=False)
z["era"]=np.where(pd.to_datetime(z.date).dt.year<2017,"through2016","2017on")
volsum=z.groupby(["era","group"])[["n","incomplete_volume","mixed_source","future_n","future_gap"]].sum().reset_index()
volsum["future_gap_rate"]=volsum.future_gap/volsum.future_n
volsum.to_csv(o/"volume_summary.csv",index=False)
# COT current vintage: calendar and denominator diagnostics only
c=pd.read_csv("lab42/results/cot_not_tradable.csv").sort_values("Report_Date_as_YYYY-MM-DD")
assert len(c)==53
c["oi_chg"]=c.Open_Interest_All.pct_change()
for k in ("Asset_Mgr","Lev_Money"):
    c[k+"_raw_net"]=c[k]*c.Open_Interest_All
    c[k+"_ratio_delta"]=c[k].diff()
    c[k+"_net_delta"]=c[k+"_raw_net"].diff()
c.to_csv(o/"cot_denom.csv",index=False)
cot=dict(n=len(c),oi_min=int(c.Open_Interest_All.min()),oi_max=int(c.Open_Interest_All.max()),top_oi_jump=c.loc[c.oi_chg.abs().nlargest(8).index,["Report_Date_as_YYYY-MM-DD","oi_chg","Asset_Mgr_ratio_delta","Lev_Money_ratio_delta"]].to_dict("records"))
for k in ("Asset_Mgr","Lev_Money"):
    cot[k]=dict(corr_ratio_raw=float(c[k+"_ratio_delta"].corr(c[k+"_net_delta"])),sign_disagree=int((np.sign(c[k+"_ratio_delta"].iloc[1:])!=np.sign(c[k+"_net_delta"].iloc[1:])).sum()))
res=dict(identity=a.to_dict("records"),volume=volsum.to_dict("records"),cot=cot,limits=["Identity correction only, no selection or NAV changed.","Future gaps are ex-post diagnostics on overlapping monthly member-observations, not independent companies, not delisting labels; no filtering by future gap.","COT current archive, no release or vintage certification and no trading results."])
(o/"audit.json").write_text(json.dumps(res,indent=2,allow_nan=False)+"\n")
print("SLX43",json.dumps(res),flush=True)
