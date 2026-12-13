from pathlib import Path
from bs4 import BeautifulSoup as BS
import json,re,gzip,hashlib,calendar
import pandas as pd,numpy as np
P=Path('lab55');o=P/'results';o.mkdir(exist_ok=True)
raw=json.load(open(P/'raw/manifest.json'))
covers={x['key']:x for x in json.load(open(P/'covers.json'))}
for x in json.load(open(P/'reasons/legacy.json')):
    raw.append(dict(x,role='chartdata') if x['url'].lower().endswith('.htm') else x)
for x in json.load(open(P/'reasons/manifest.json')):
    raw.append(dict(x,role='table1'))
for x in json.load(open('lab47/repair/summary.json'))['sources']:
    if x.get('file','').endswith('_chart.html'):
        raw.append(dict(x,key=x['file'][:4]+'Q4',role='chartdata',path='lab47/repair/raw/'+x['file']))
def soup(r):
    f=Path(r['path']);b=f.read_bytes()
    if f.suffix=='.gz':b=gzip.decompress(b)
    assert hashlib.sha256(b).hexdigest()==r['sha256']
    return BS(b,'lxml')
def txt(s):return ' '.join(s.get_text(' ',strip=True).split())
def cells(tab):return [[txt(c) for c in tr.find_all(['td','th'],recursive=False)] for tr in tab.find_all('tr') if tr.find_parent('table') is tab]
def dates(s):
    a={}
    for k,ds in re.findall(r'(last updated?|release date|released)\s*:?\s*([A-Z][a-z]+ \d{1,2},? \d{4})',txt(s),re.I):
        a['update' if k.lower().startswith('last') else 'release']=str(pd.Timestamp(ds).date())
    return a
def val(t):
    try:v=float(t.replace('−','-'))
    except ValueError:return None
    assert -100<=v<=100
    return v
def chart(s):
    for tab in s.find_all('table'):
        a=cells(tab);h=' '.join(sum(a[:2],[])).lower()
        if not all(w in h for w in ['tightening','c&i','stronger demand','large']):continue
        z={}
        for row in a:
            if not row:continue
            m=re.fullmatch(r'(\d{4})\s*[:\-]\s*Q?([1-4])',row[0])
            if m:
                key='Q'.join(m.groups())
                if len(row)!=7:continue
                assert key not in z,(key,row)
                z[key]=list(map(val,row[1:]))
        if z:return z
    return {}
def counts(s):
    results={}
    for tab in s.find_all('table'):
        a=cells(tab)
        if len(a)>18:continue
        rows={r[0].lower().strip('. '):r[1:] for r in a if len(r)>1}
        for k,labels in [('tight',['tightened considerably','tightened somewhat','remained basically unchanged','eased somewhat','eased considerably']),('demand',['substantially stronger','moderately stronger','about the same','moderately weaker','substantially weaker'])]:
            if k in results or not all(x in rows for x in labels+['total']):continue
            try:v=[int(rows[x][0]) for x in labels+['total']]
            except ValueError:continue
            if sum(v[:-1])==v[-1] and v[-1]>0:results[k]=(round(100*(v[0]+v[1]-v[3]-v[4])/v[-1],1),v)
    return results
supp=pd.read_csv(P/'supplement.csv',index_col=0)
def legacy(f):
    b=gzip.decompress(Path(f['path']).read_bytes())
    assert hashlib.sha256(b).hexdigest()==f['sha256']
    panels=re.split(r'Panel\s*[123]',b.decode('latin1'),flags=re.I)[1:4]
    data={}
    for i,(panel,name) in enumerate(zip(panels,['tightening','increasing','stronger'])):
        assert name in panel.lower() and 'large' in panel.lower() and 'medium' in panel.lower(),f
        for line in panel.splitlines():
            a=line.split()
            if not a or not re.fullmatch(r'\d\d:[1-4]',a[0]):continue
            key=('19' if a[0][0]=='9' else '20')+a[0].replace(':','Q')
            assert len(a)==3,(f,line)
            data.setdefault(key,[None]*6)[2*i:2*i+2]=list(map(val,a[1:]))
    return dict(sorted(data.items()))
vint=[];out=[];meta=[]
for t in pd.period_range('1990Q1','2026Q4',freq='Q'):
    key=str(t);r=dict(survey=key,status='no_index_report');out.append(r)
    files=[x for x in raw if x['key']==key and 'path' in x]
    if not files:continue
    report=soup(files[0]);r['url']=files[0]['url'];dd=dates(report)
    r.update(dd);r['title']=txt(report.title) if report.title else ''
    cv=covers.get(key,{})
    cover=' '.join(cv.get('cover','').split())
    m=re.search(r'for release.{0,56}?([A-Z][a-z]+ \d{1,2},? \d{4})',cover,re.I)
    if m:
        r['pdf_release']=str(pd.Timestamp(m[1]).date())
        r['legend']=m[0]
    if key in supp.index:
        assert any(a['href'].endswith(supp.at[key,'first_page_url'].split('/')[-1]) for a in report.find_all('a',href=True))
        r.update(pdf_release=supp.at[key,'pdf_release'],legend='14:00 ET manual PDF p1 supplement.csv')
    r['status']='no_table'
    if len(files)<2:continue
    f=next((x for x in files if x['role']=='chartdata' and key!='2017Q4'),files[1])
    if key=='1997Q2':r['status']='separate_large_medium';continue
    s=report if f['role']=='legacy' else soup(f);r['role']=f['role'];r['data_url']=f['url']
    for k,d in dates(s).items():r['data_'+k]=d
    if f['role'] in ['chartdata','legacy']:
        if f['role']=='legacy':r.pop('data_update',None)
        z=legacy(f) if f['role']=='legacy' else chart(s)
        if not z:r['status']='unparsed';continue
        r['terminal']=max(z)
        if max(z)!=key:r['status']='wrong_terminal';continue
        for q,a in z.items():
            vint.append([key,q,*a])
        r.update(tight=z[key][0],demand=z[key][4],spread=z[key][2])
    else:
        h=counts(s)
        if not all(k in h for k in ['tight','demand']):r['status']='count_fields';continue
        r.update(tight=h['tight'][0],demand=h['demand'][0],counts=json.dumps(h))
    if not dd:r['status']='undated';continue
    r['bound']=max([*dd.values(),*dates(s).values()])
    if r.get('pdf_release'):r['bound']=max(r['bound'],r['pdf_release'])
    if key=='2018Q2':
        # Dated full report pp.10,15, domestic all banks, 1.A and 4.A; independent of revised HTML.
        assert cv['url'].endswith('sloos-201804-fullreport.pdf') and r.get('pdf_release')=='2018-05-08'
        a=[0,1,61,9,0,71];b=[0,8,50,13,0,71]
        for k,v in [('tight',a),('demand',b)]:
            assert sum(v[:5])==v[-1]
            u=round(100*(v[0]+v[1]-v[3]-v[4])/v[-1],1)
            assert r[k]==u
            r[k]=u
        r.update(counts=json.dumps([a,b]),role='pdf',data_url=cv['url'],bound=r['pdf_release'],spread=None)
    r['status']='check'
    if pd.Period(r['bound'],freq='Q')!=t:continue
    if r['tight'] is None or r['demand'] is None:continue
    if f['role']=='table1':
        h=txt(s).lower()
        if not ('domestic' in h and 'large and middle' in h and 'commercial and industrial' in h):
            r['status']='check_table';continue
    r['status']='paired'
df=pd.DataFrame(out)
df.to_csv(o/'quarters.csv',index=False)
a=pd.DataFrame(vint,columns=['edition','obs','tight','small_tight','spread','small_spread','demand','small_demand'])
a.to_csv(o/'vintages.csv.gz',index=False,compression=dict(method='gzip',mtime=0))
print(df.status.value_counts(),len(a))
print(df.loc[(df.survey>='2009Q4')&(df.status!='paired'),['survey','status','title','bound']].to_string(index=False)[:1300])
audit=[]
for x in json.load(open(P/'reasons/manifest.json')):
    if 'path' not in x:continue
    u=soup(x);key=x['key'];c=counts(u);h=txt(u).lower()
    row=dict(survey=key,url=x['url'],date=max(dates(u).values(),default=None),domestic='domestic' in h,large='large and middle' in h,counts=json.dumps(c))
    for field in ['tight','demand']:
        if field in c:
            v=df.loc[df.survey==key,field].iat[0]
            row[field]=c[field][0];row[field+'_delta']=round(c[field][0]-v,3)
    audit.append(row)
ad=pd.DataFrame(audit)
ad.to_csv(o/'checks.csv',index=False)
print(ad[['domestic','large','tight_delta','demand_delta']].describe(include='all'))
