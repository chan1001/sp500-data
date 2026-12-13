import csv, gzip, re, pathlib, json, collections, math, hashlib
from pathlib import Path
from collections import Counter, defaultdict
out=Path('lab104/results')
out.mkdir(exist_ok=True)
D=Path('lab104/out')
def save(name,x):
 (out/name).write_text(json.dumps(x,indent=1,sort_keys=True))

def data(k):
 p=D/(k+'.tsv.gz')
 if p.exists():
  with gzip.open(p,'rt',errors='replace') as f:
   if k!='outside':next(f,None)
   for line in f:yield line.rstrip('\n').split('\t')
def norm(s):
 s=re.sub(r'\s*/[a-zA-Z]{2,4}/?\s*$','',s.strip())
 s=re.sub('[^a-z0-9 ]','',s.lower().replace('&',' and ')).strip()
 s=re.sub(r'\s+(incorporated|inc|corporation|corp|ltd|limited|plc|company|co)$','',s)
 return s.replace(' ','')
def serial(s):
 return re.sub('[^0-9]','',s)
def read(p):return json.load(open(p))
a=read(D/'15058362.json')['files']
b=read(D/'15783125.json')['files']
save('revision.json',dict(same=[i['key'] for i in a if any((i['key'],i['size'],i['checksum'])==(j['key'],j['size'],j['checksum']) for j in b)],added=list(sorted({i['key'] for i in b}-{i['key'] for i in a}))))
g=list(data('g_patent'))
pg=list(data('pg_published_application'))
ga={r[1]:r for r in data('g_application')}
ua={r[1]:r for r in data('application')}
old={r[0]:r for r in data('patent')}
new={r[0]:r for r in g if r[2][:4]=='2018'}
print('samples',g[:1],pg[:1],list(ga.values())[:1],list(ua.values())[:1],list(old.values())[:1])
common=new.keys()&old.keys()
both=common&ga.keys()&ua.keys()
diff=[]
for p in sorted(both):
 if ga[p][2]!=ua[p][4] or serial(ga[p][0])!=serial(ua[p][0]):
  diff.append([p,ga[p],ua[p]])
save('uva_diff.json',dict(new=len(new),old=len(old),overlap=len(common),date_changes=sum(new[p][2]!=old[p][2] for p in common),both=len(both),filing_changes=sum(ga[p][2]!=ua[p][4] for p in both),serial_changes=sum(serial(ga[p][0])!=serial(ua[p][0]) for p in both),examples=diff[:4],old_only=sorted(old.keys()-new.keys())[:10],new_only=sorted(new.keys()-old.keys())[:10]))
pub=defaultdict(list)
for p,s,d in data('outside'):pub[s].append(d)
for r in pg:pub[r[1]].append(r[4])
I=list(csv.DictReader(open('lab62/results/identity.csv')))
results={}
matched=[]
for typ,table,di,si in [('g',g,2,1),('pg',pg,4,3)]:
 ass=defaultdict(set)
 for p,name in data(typ+'_assignee_not_disambiguated'):
  if norm(name) not in ('','null'):ass[p].add(name)
 applicant=defaultdict(set)
 if typ=='pg':
  for p,name in data('pg_applicant_not_disambiguated'):
   if norm(name) not in ('','null'):applicant[p].add(name)
 rel=list(data(typ+'_us_rel_doc'))
 print(typ,rel[:2])
 for y in ['2018','2024']:
  names=read(out/(y+'.json'))['data']
  ids=[r for r in I if r['year']==y and int(r['member_intervals'])]
  idx=defaultdict(list)
  for r in ids:
   if r['proxy']!='True':continue
   c=str(int(r['cik']))
   if c in names:idx[norm(names[c][1])].append((c,r))
  q=[r for r in table if r[di].startswith(y)]
  dates={r[0]:r[di] for r in q}
  app={r[0]:r[1] for r in q} if typ=='pg' else {p:ga[p][0] for p in dates if p in ga}
  app={p:s for p,s in app.items() if s and s!='NULL'}
  parent={s:s for s in app.values()}
  def root(s):
   while parent[s]!=s:
    parent[s]=parent[parent[s]]
    s=parent[s]
   return s
  refs={('US',s):s for s in parent if s.isdigit() and len(s)==8}
  related=set()
  for r in rel:
   if r[0] not in app or not r[1] or r[1]=='NULL':continue
   s=app[r[0]]
   related.add(s)
   key=(r[2],r[1])
   parent[root(s)]=root(refs.setdefault(key,s))
  def mapping(tab):
   hits=defaultdict(set)
   for p,d in dates.items():
    for n in tab.get(p,()):
     v=idx.get(norm(n),[])
     if len(v)!=1 or len(norm(n))<4:continue
     c,r=v[0]
     if r['entry']<=d and (not r['exit'] or d<r['exit']) and r['last']<d:hits[c].add(p)
   return hits
  h=mapping(ass)
  ha=mapping(applicant)
  hc=defaultdict(set)
  for c in h.keys()|ha.keys():hc[c]=h[c]|ha[c]
  industries=Counter()
  clusters=set()
  for c in sorted(hc):
   sic=names[c][2] or 'unknown'
   industries[sic]+=len(hc[c])
   groups={root(app[p]) for p in hc[c] if p in app}
   clusters.update(groups)
   matched.append([typ,y,c,*names[c],len(h[c]),len(ha[c]),len(hc[c]),len(groups)])
  prior=sum(any(dt<dates[p] for dt in pub[s]) for p,s in app.items())
  n=len(hc)
  pairs=Counter(app.values())
  checks=dict(duplicate_serials=sum(v>1 for v in pairs.values()),duplicate_different_filing_dates=None,
    name_agreement=sum(len(h[c]&ha[c]) for c in hc),coverage_vs_proxy=n/sum(r['proxy']=='True' for r in ids),
    MDE_weighted=2.802*math.sqrt(sum(len(v)**2 for v in hc.values()))/sum(industries.values()) if n else None)
  if typ=='g':
   serialdates=defaultdict(set)
   for p,s in app.items():serialdates[s].add(ga[p][2])
   checks.update(duplicate_different_filing_dates=sum(len(v)>1 for v in serialdates.values()),withdrawn=sum(r[4]=='1' for r in q),utility_prior=sum(r[1]=='utility' and any(dt<r[2] for dt in pub[app[r[0]]]) for r in q))
  else:
   checks.update(both_org=len(ass.keys()&applicant.keys()&dates.keys()),disjoint=sum(not ({norm(x) for x in ass[p]}&{norm(x) for x in applicant[p]}) for p in ass.keys()&applicant.keys()&dates.keys()))
  cnt=Counter(r[di] for r in q)
  n=len(hc)
  results[typ+y]=dict(**checks,rows=len(q),docs=len(dates),classes=Counter(r[si] for r in q),days=len(cnt),dates=cnt,with_serial=len(app),apps=len(parent),prior_publication=prior if typ=="g" else None,related_apps=len(related),shared_ref_components=len({root(s) for s in parent}),org_assignee=len(dates.keys()&ass.keys()),org_applicant=len(dates.keys()&applicant.keys()),members=len(ids),proxy=sum(r['proxy']=='True' for r in ids),unique_name=sum(len(v)==1 for v in idx.values()),assignee_issuers=sum(bool(v) for v in h.values()),applicant_issuers=sum(bool(v) for v in ha.values()),either=n,matched_doc_pairs=sum(industries.values()),matched_components=len(clusters),sector=industries,industry_hhi=sum((v/sum(industries.values()))**2 for v in industries.values()),issuer_eff=sum(industries.values())**2/sum(len(v)**2 for v in hc.values()) if n else None,mde=2.802/math.sqrt(n) if n else None)
save('summary.json',results)
with open(out/'matches.csv','w') as f:
 w=csv.writer(f)
 w.writerow('type year cik snapshot name sector commit assignee applicant union_docs components'.split())
 w.writerows(matched)
v1=read(out/'2018.json')['data']
v2=read(out/'2024.json')['data']
overlap=v1.keys()&v2.keys()
save('labels.json',dict(common=len(overlap),different=sum(v1[c][1]!=v2[c][1] for c in overlap),norm_different=sum(norm(v1[c][1])!=norm(v2[c][1]) for c in overlap),sector_changed=sum(v1[c][2]!=v2[c][2] for c in overlap)))
for typ in ['g','pg']:
 m1={r[2] for r in matched if r[0]==typ and r[1]=='2018'}
 m2={r[2] for r in matched if r[0]==typ and r[1]=='2024'}
 save(typ+'_paired.json',dict(n=len(m1&m2),mde=2.802/math.sqrt(len(m1&m2))))
for y in ['2018','2024']:
 a=[]
 for typ in ['drug','device','food']:
  f=out/(typ+y+'.csv.gz')
  if f.exists():
   a+=list(csv.DictReader(gzip.open(f,'rt')))
 if a:
  from datetime import datetime
  import statistics
  parse=lambda x:datetime.strptime(x,'%Y%m%d')
  lag=[(parse(r['report_date'])-parse(r['recall_initiation_date'])).days for r in a if r['recall_initiation_date']]
  save('fda'+y+'.json',dict(n=len(a),events=len({r['event_id'] for r in a}),firms=len({norm(r['recalling_firm']) for r in a}),median_row_lag=statistics.median(lag),negative=sum(x<0 for x in lag)))
