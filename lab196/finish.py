import runpy,io,contextlib
with contextlib.redirect_stdout(io.StringIO()):
    lib=runpy.run_path('lab193/review.py')
globals().update({k:v for k,v in lib.items() if not k.startswith('_')})
import json
res={}
for sc in ['primary','cost30','unresolved_zero']:
    def col(r,k):return [float(x[k+'__'+sc]) for x in r]
    F,A=[col(c,'RSI70_candidate_missing_defer__'+k) for k in ['cash','dynamic_vote']]
    L,V,H=[col(g,'actual__R35_'+k) for k in ['cash','dynamic_vote','dynamic_always']]
    overlap=[d[i] for i in range(1,len(d)) if abs(lr(H,i)-lr(V,i))>1e-8 and max(abs(lr(F,i)-lr(L,i)),abs(lr(A,i)-lr(V,i)))>1e-8]
    z={'overlap':overlap}
    for mult in [1,1.5,2]:
        G=[1.]
        for i in range(1,len(d)):
            adj=mult if '2015-11-02'<d[i]<='2015-12-01' else 1
            G.append(G[-1]*math.exp((lr(A,i)+adj*(lr(H,i)-lr(V,i)))/100))
        z[mult]={str(y)+'-'+str(e):[stat(p,start(y),stop(e))[:2] for p in (F,A,G)] for y,e in [(2011,2025),(2011,2023),(2010,2025),(2011,2015),(2016,2020),(2021,2025)]}
    res[sc]=z
print(json.dumps(res,indent=2))