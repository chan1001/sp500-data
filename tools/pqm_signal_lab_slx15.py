"""SLX15: dated quarterly fundamental momentum; frozen SLX13 panel, no new price inputs."""
import argparse,json,hashlib,time,math
from datetime import date,timedelta
from pathlib import Path
from pqm_signal_lab_slx09b import get
from pqm_signal_lab_slx10b import TAGS,extract,pick,rows as annual_rows
from pqm_signal_lab_slx14b import quarterly_rows,extract_q,paired,tests as pilot_tests

FEATURES=["profit_ttm_change","cash_ttm_change","accrual_ttm_change","cash_ttm_margin_change","revenue_ttm_growth","profit_q_accel","revenue_q_accel","cash_q_accel","profit_q_yoy","revenue_q_yoy","cash_q_yoy","annual_roa_change"]
def div(a,b):return a/b if a is not None and b is not None and b>0 else None
def v(r):return r["v"] if r else None
def same(*r):return all(r) and len({x["tag"] for x in r})==1
def unique_period(rr,end,low=70,high=110):
    starts={r["start"] for r in rr if r["end"]==end and low<=(end-r["start"]).days<=high}
    return pick(rr,end,next(iter(starts))) if len(starts)==1 else None
def yoy_pair(rr,end):
    c=unique_period(rr,end)
    if not c:return None,None
    p={(r["end"],r["start"]) for r in rr if 350<=(end-r["end"]).days<=380 and 350<=(c["start"]-r["start"]).days<=380 and abs((end-c["start"]).days-(r["end"]-r["start"]).days)<=7}
    return c,pick(rr,*next(iter(p))) if len(p)==1 else None
def instant(doc,tag,cut,end):
    # Annual and quarterly instant facts; exact fiscal endpoint, latest admissible filing.
    a=[]
    for r in doc.get("facts",{}).get("us-gaap",{}).get(tag,{}).get("units",{}).get("USD",[]):
        try:
            f=date.fromisoformat(r["filed"]);e=date.fromisoformat(r["end"]);val=float(r["val"])
            if r.get("form") not in ("10-K","10-K/A","10-Q","10-Q/A") or r.get("start") or not r.get("accn") or not(e==end and e<=f<cut and math.isfinite(val)):continue
            a.append(dict(end=e,start=None,filed=f,accn=r["accn"],rank=0,tag=tag,v=val))
        except (KeyError,ValueError,TypeError):continue
    return pick(a,end)
def extract_features(doc,cut):
    z=extract(doc,cut);out={k:None for k in FEATURES};audit={}
    if not z:return out,audit
    c,p=z["fields"],z["prior"];end=z["period_end"];start=z["start"];pe=z["prior_end"]
    # Latest annual data; third asset balance for exact ROA delta.
    old_income=p["income"];a0,a1=v(c["assets"]),v(p["assets"])
    a2=instant(doc,"Assets",cut,old_income["start"]-timedelta(days=1)) if old_income else None
    if same(c["income"],old_income) and all(x is not None and x>0 for x in (a0,a1,v(a2))):
        out["annual_roa_change"]=v(c["income"])/((a0+a1)/2)-v(old_income)/((a1+v(a2))/2)
        audit["annual_roa_change"]=[c["income"],old_income,c["assets"],p["assets"],a2]
    q=extract_q(doc,cut)
    # For a fresh annual report use annual TTM only when no more recent admissible interim exists.
    # Prior TTM uses prior fiscal year plus prior YTD minus two-years-ago YTD.
    ttm={};ttm_prior={};ttm_evidence={}
    if q:
        qe=q["interim_end"]
        for k in ("income","revenue","ocf"):
            f=q["fields"][k];cy,py,fy=f["current_ytd"],f["previous_ytd"],f["annual"];pfy=p[k]
            if not same(cy,py,fy,pfy) or not pfy.get("start"):continue
            rr=quarterly_rows(doc,TAGS[k],cut)
            _,ppy=paired(rr,py["end"],py["start"],pfy["start"])
            if not same(cy,py,fy,pfy,ppy):continue
            ttm[k]=v(fy)+v(cy)-v(py);ttm_prior[k]=v(pfy)+v(py)-v(ppy)
            ttm_evidence[k]=[fy,cy,py,pfy,ppy]
    elif (cut-end).days<=180:
        qe=end
        for k in ("income","revenue","ocf"):
            if same(c[k],p[k]):ttm[k]=v(c[k]);ttm_prior[k]=v(p[k]);ttm_evidence[k]=[c[k],p[k]]
    else:qe=None
    # Scale changes by fiscal-year ending assets known by cutoff, same denominator for all.
    if a0 and a0>0:
        for k,name in (("income","profit_ttm_change"),("ocf","cash_ttm_change")):
            if k in ttm:out[name]=(ttm[k]-ttm_prior[k])/a0;audit[name]=ttm_evidence[k]+[c["assets"]]
        if "income" in ttm and "ocf" in ttm:
            out["accrual_ttm_change"]=((ttm["ocf"]-ttm["income"])-(ttm_prior["ocf"]-ttm_prior["income"]))/a0
            audit["accrual_ttm_change"]=ttm_evidence["income"]+ttm_evidence["ocf"]+[c["assets"]]
    if "revenue" in ttm and ttm_prior["revenue"]>0 and ttm["revenue"]>0:
        out["revenue_ttm_growth"]=ttm["revenue"]/ttm_prior["revenue"]-1;audit["revenue_ttm_growth"]=ttm_evidence["revenue"]
        if "ocf" in ttm:
            out["cash_ttm_margin_change"]=ttm["ocf"]/ttm["revenue"]-ttm_prior["ocf"]/ttm_prior["revenue"]
            audit["cash_ttm_margin_change"]=ttm_evidence["ocf"]+ttm_evidence["revenue"]
    # Quarter acceleration: latest reported interim and immediately preceding quarter
    # exact adjacent quarters, same-tag prior-year comparisons. Q4 not synthesized.
    if q:
        e=q["interim_end"];rs={k:quarterly_rows(doc,TAGS[k],cut) for k in ("income","revenue","ocf")}
        for k,prefix in (("income","profit"),("revenue","revenue"),("ocf","cash")):
            rr=rs[k];cur,prior=yoy_pair(rr,e)
            if not same(cur,prior):continue
            scale=a0 if k!="revenue" else v(prior)
            if not scale or scale<=0:continue
            out[prefix+"_q_yoy"]=(v(cur)-v(prior))/scale
            audit[prefix+"_q_yoy"]=[cur,prior]+([c["assets"]] if k!="revenue" else [])
            prev_end=cur["start"]-timedelta(days=1);pcur,pprior=yoy_pair(rr,prev_end)
            if not same(cur,prior,pcur,pprior):continue
            pscale=a0 if k!="revenue" else v(pprior)
            if not pscale or pscale<=0:continue
            out[prefix+"_q_accel"]=out[prefix+"_q_yoy"]-(v(pcur)-v(pprior))/pscale
            audit[prefix+"_q_accel"]=audit[prefix+"_q_yoy"]+[pcur,pprior]
    for k,aa in audit.items():
        assert all(r and r["filed"]<cut and r["end"]<=r["filed"] for r in aa),k
    return out,audit
def tests():
    pilot_tests()
    def r(s,e,vv):return dict(start=date.fromisoformat(s),end=date.fromisoformat(e),filed=date(2020,11,1),v=vv,rank=0,tag="NetIncomeLoss",accn="test")
    a=[r("2020-07-01","2020-09-30",20),r("2019-07-01","2019-09-30",10),r("2020-04-01","2020-06-30",12),r("2019-04-01","2019-06-30",8)]
    c,p=yoy_pair(a,date(2020,9,30));b,d=yoy_pair(a,date(2020,6,30));assert v(c)-v(p)-(v(b)-v(d))==6
    assert yoy_pair(a,date(2020,3,31))==(None,None)
    print("PASS fiscal quarter adjacency and YoY acceleration arithmetic")
def main():
    p=argparse.ArgumentParser();p.add_argument("--shard",type=int,required=True);p.add_argument("--out",required=True);a=p.parse_args();tests()
    out=Path(a.out);out.mkdir(parents=True,exist_ok=True)
    panel=json.loads(Path(f"evidence/slx13_panel_shard{a.shard}.json").read_text())["result"]["rows"];access=[];audit=[]
    for r in panel:r["change"]={k:None for k in FEATURES}
    for c in sorted({x["cik"] for x in panel if x["cik"]}):
        try:
            raw=get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{c}.json");doc=json.loads(raw);assert int(doc["cik"])==int(c)
            access.append(dict(cik=c,status="OK",sha256=hashlib.sha256(raw).hexdigest()))
            for x in panel:
                if x["cik"]==c:
                    try:
                        x["change"],ev=extract_features(doc,date.fromisoformat(x["date"]));audit.append(dict(date=x["date"],ticker=x["ticker"],cik=c,evidence=ev))
                    except Exception as e: x["feature_error"]=str(e)
        except Exception as e:access.append(dict(cik=c,status="BLOCKED",error=str(e)))
        time.sleep(1.1)
    result=dict(shard=a.shard,rows=panel,access=access,features=FEATURES,limits=["Annual fallback only if fiscal end within 180 days. Interim TTM requires same fiscal YTD and exact tags across two years. Q4 not synthesized; quarterly cash flow usually cumulative and acceleration coverage may be low. No analyst estimates. Candidate identity, SLX13 return assumptions unchanged."])
    (out/"panel.json").write_text(json.dumps(result,indent=2,allow_nan=False));(out/"audit.json").write_text(json.dumps(audit,default=str))
    print("SLX15_PANEL "+json.dumps(dict(shard=a.shard,n=len(panel),access=len(access),ok=sum(x["status"]=="OK" for x in access),coverage={k:sum(x["change"][k] is not None for x in panel) for k in FEATURES},feature_errors=[(x["ticker"],x["date"],x["feature_error"]) for x in panel if "feature_error" in x]),separators=(",",":")),flush=True)
if __name__=="__main__":main()
