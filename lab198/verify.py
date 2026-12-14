import csv, gzip, math, statistics as st, json
def read(p):
 return list(csv.DictReader(gzip.open(p,'rt')))
r=read("lab196/exact_output/nav.csv.gz"); o=read("lab83/results/benchmark_nav.csv.gz")
d=[x['date'] for x in r]
assert d==[x['date'] for x in o] and len(d)==4025
def metrics(q,i,j):
 p=q[i];dd=0
 for x in q[i:j+1]:
  p=max(x,p);dd=min(dd,x/p-1)
 return [100*((q[j]/q[i])**(252/(j-i))-1),dd*100,100*st.stdev(q[k]/q[k-1]-1 for k in range(i+1,j+1))*math.sqrt(252)]
yr=[max(i for i,t in enumerate(d) if t.startswith(str(y))) for y in range(2010,2026)]
z={}
for sc in ['primary','cost30','unresolved_zero']:
 paths=[]
 for mode in ['cash','dynamic_vote','fixed_half']:
  key='RSI70_candidate_missing_defer__'+mode+'__'+sc
  q=[float(x[key]) for x in r]; paths.append(q)
  if mode!='fixed_half':assert max(abs(a/float(x[key])-1) for a,x in zip(q,o))<1e-9
 z[sc]=dict(full=[metrics(q,yr[0],yr[-1]) for q in paths],pre2024=[metrics(q,yr[0],yr[-3]) for q in paths],annual=[[int(d[j][:4])]+[100*(q[j]/q[i]-1) for q in paths] for i,j in zip(yr,yr[1:])])
# Idealized G targets in dollars. No brokerage actions. Settled funds assumed for starting cash.
def plan(stock,gold,cash,target,monthly_only=False):
    net=stock+gold+cash
    equity=stock if monthly_only else target*net
    reserve=net-equity
    changes={'stocks':equity-stock,'GLDM':reserve/2-gold}
    sells=sum(-x for x in changes.values() if x<0)
    buys=sum(x for x in changes.values() if x>0)
    assert abs(cash+sells-buys-reserve/2)<1e-6
    return [changes,reserve/2,max(0,buys-cash)]
z['paper_cases']=[plan(*args) for args in [(100000,0,0,.6),(60000,20000,20000,.9),(40000,30000,30000,1),(60000,24000,20000,None,True),(0,40000,50000,1)]]
print(json.dumps(z,indent=2))
