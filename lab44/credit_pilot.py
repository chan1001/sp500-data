"""Bounded ALFRED vintage feasibility; no signal tests, no retries."""
import csv, datetime as dt, hashlib, io, json, pathlib, urllib.parse, urllib.request, urllib.error
out=pathlib.Path("lab44/credit_pilot")
out.mkdir(parents=True,exist_ok=True)
result=[]
blocked=False
for series in ["BAA10Y","T10Y3M"]:
    for vintage in ["2015-12-30","2020-03-30"]:
        v=dt.date.fromisoformat(vintage)
        start=v-dt.timedelta(days=120)
        end=v-dt.timedelta(days=1)
        params={"id":series,"vintage_date":vintage,"cosd":str(start),"coed":str(end)}
        url="https://alfred.stlouisfed.org/graph/alfredgraph.csv?"+urllib.parse.urlencode(params)
        r=dict(series=series,vintage=vintage,url=url,as_of_utc=dt.datetime.now(dt.timezone.utc).isoformat())
        result.append(r)
        if blocked:
            r["status"]="not_attempted_after_access_denial"
            continue
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers={"User-Agent":"PQM Signal Lab research"}),timeout=10) as resp:
                raw=resp.read(1000001)
            assert len(raw)<=1000000
            name=f"{series}_{vintage}.csv"
            (out/name).write_bytes(raw)
            r.update(raw_file=name,sha256=hashlib.sha256(raw).hexdigest(),bytes=len(raw))
            rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
            expect=series+"_"+vintage.replace("-","")
            assert len(rows)>1 and len(rows[0])==2 and rows[0][0].lower() in ("observation_date","date") and rows[0][1]==expect,rows[0]
            obs={}
            for a,b in rows[1:]:
                date=dt.date.fromisoformat(a)
                assert start<=date<=end and date not in obs
                obs[date]=float(b) if b not in ("",".") else None
            valid={d:b for d,b in obs.items() if b is not None}
            assert valid and all(abs(x)<100 for x in valid.values())
            last=max(valid);age=(v-last).days
            r.update(status="parsed",rows=len(obs),valid=len(valid),missing=len(obs)-len(valid),first=str(min(valid)),last=str(last),age_calendar_days=age,last_value=valid[last],staleness_ok=age<=10)
        except urllib.error.HTTPError as e:
            r.update(status="http_error",error=str(e))
            if e.code in (401,403,429): blocked=True
        except Exception as e:
            r.update(status="error",error=repr(e))
        print(json.dumps(r),flush=True)
(out/"summary.json").write_text(json.dumps({"results":result,"scope":"vintage endpoint only; no full calendar certification, no returns, no strategy change"},indent=2)+"\n")
