import json,zipfile,gzip,collections,base64,hashlib,os
def src(i):
 return ('lab18/v1/slx17a-%d.zip'%i if i<8 else ['lab18/results/ledger.json.gz','lab19/results/identity_proofs.json.gz','lab19/results/result.json','lab138/diagnostic.json'][i-8]) if os.path.exists('lab18') else 'x'+str(i)
b=base64.b64decode(json.load(open('evidence/sl03b2_frozen_target_bridge.json'))['base64']) if os.path.exists('lab18') else open('bridge.gz','rb').read()
assert hashlib.sha256(b).hexdigest()=='5618f4b5dcdf829a61af493967d8064b1f1a5733660fa8a9ee8683d048ceb656'
rows=json.loads(gzip.decompress(b))['rows']
raw=[r for i in range(8) for r in json.loads(zipfile.ZipFile(src(i)).read('panel.json'))['rows']]
bad={(x[0],x[1]) for x in json.load(gzip.open(src(8))) if any(t.startswith('cash_ttm_margin_change') or t=='different_end' for t in x[-1])}
ok={(x['date'],x['ticker']) for x in json.load(gzip.open(src(9))) if x['agrees'] and x['stable']}-bad
out=[]
for q in json.load(open(src(10)))['coverage']:
 y=q['year']
 if not 2020<=y<=2024:continue
 p={};seen=set()
 for r in sorted(raw,key=lambda x:x['ticker']):
  k=r['ticker'];f=r['change']['cash_ttm_margin_change']
  if r['year']==y and r['cik'] and r['cik'] not in seen and f!=None and (r['date'],k) in ok:
   seen.add(r['cik']);p[k]=(f,r['rank'])
 assert len(p)==q['margin_prior365']['n']
 low=set(sorted(p,key=lambda k:p[k][0])[:len(p)//5]);m=sorted(p,key=lambda k:p[k][1])
 assert set(m[:20])==set(q['picks']['margin_mom_prior365'])
 a=[(d,dict(w)) for _,d,w in rows if int(d[:4])==y+1];c=collections.Counter()
 for d,w in a:c.update(w)
 hit=sorted(low&set(c));miss=sorted(set(c)-set(p))
 out.append(dict(year=y+1,n=len(a),total=sum(c.values()),unknown=sum(c[k] for k in miss),weight=sum(c[k] for k in hit),hits=hit,missing=miss,days=sum(bool(set(w)&low) for d,w in a),names=c,monthly=[sum(sum(w.get(k,0) for k in hit) for d,w in a if int(d[5:7])==i) for i in range(1,13)]))
prices={"MRNA":[-33.33,-9.29,12.15,-21.97,8.12,-1.71,14.87,-19.39,-10.6,27.13,17.02,2.11,-29.28],"FSLR":[18.57,-4.76,28.59,-16.06,11.16,-6.34,9.11,-8.81,-14.56,-11.84,10.76,9.19,15.01],"UAL":[9,-11.37,-26.39,-0.33,15.44,0.23,10.9,18.9,-8.1,-2.55,8.42,9.67,15.16]}
for x in out:
 if not x['hits']:continue
 k,=x['hits'];a=[(d,dict(w).get(k,0)) for _,d,w in rows if int(d[:4])==x['year']]
 months=[[w for d,w in a if int(d[5:7])==i] for i in range(1,13)]
 for label,func in [('avg',lambda w:sum(w)/len(w)),('first',lambda w:w[0]),('second',lambda w:w[1])]:
  x[label]=[-func(w)*r for w,r in zip(months,prices[k])]
print(json.dumps(out,indent=2))
