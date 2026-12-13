"""SLX59/60 descriptive data audit. No forward prices or security returns."""
import pandas as pd,numpy as np,hashlib,json,re,sys,collections
from pathlib import Path
S=Path('lab62/slices');O=Path('lab62/results')
def cik(x):
    x=x.str.strip().str.replace(r'\.0$','',regex=True)
    return x.where(x.str.fullmatch('[0-9]{1,10}')&~x.str.fullmatch('0+'),'').apply(lambda t:t.zfill(10) if t else '')
def date(x):
    return pd.to_datetime(x.str.strip().str.replace(r'\.0$','',regex=True),format='mixed',errors='coerce')
def clock(x):
    v=x.str.strip().str.replace(r'\.0$','',regex=True)
    num=v.str.fullmatch('[0-9]{14}')
    ts=pd.to_datetime(v.where(~num),format='mixed',errors='coerce')
    ts.loc[num]=pd.to_datetime(v[num],format='%Y%m%d%H%M%S',errors='coerce')
    return ts
def role(x):
    return x.str.lower().str.strip().map({'1':True,'true':True,'0':False,'false':False}).astype('boolean')
def read(k):
    meta=json.load(open(S/(k+'.json')));p=S/(k+'.csv.gz')
    assert meta['status']=='projected' and meta['crc_verified']
    with p.open('rb') as f:assert hashlib.file_digest(f,'sha256').hexdigest()==meta['sha256']
    a=pd.read_csv(p,dtype=str,keep_default_na=False)
    assert len(a)==meta['selected']
    a=a.rename(columns={'accessionNumber':'acc','url_hash':'url'})
    a['fd']=date(a.filingDate);assert a.fd.dt.quarter.eq(4).all() and set(a.fd.dt.year)=={2018,2024}
    for c in ['issuerCik','issuerCIK','ownerCik','rptOwnerCik','filerCik']:
        if c in a:a[c]=cik(a[c])
    return a
def count(v):return int(v.astype("boolean").fillna(False).sum())
def dist(x):return {str(k):int(v) for k,v in x.value_counts(dropna=False).items()}
def ids(x):return set(x.acc)
def disagreements(x,cols):
    v=x[['acc']+cols].drop_duplicates();return set(v.loc[v.duplicated('acc',False),'acc'])
def mirrored(x,cols,expected):
    # Each URL must have identical multiset incl multiplicities and same URL set as submission.
    a=x.groupby(['acc','url']+cols,dropna=False,sort=False).size().rename('copies').reset_index()
    n=a.groupby('acc').url.nunique()
    c=a.groupby(['acc']+cols+['copies'],sort=False,dropna=False).size()
    idx=c.index.get_level_values(0)
    bad=set(idx[c.to_numpy()!=n.reindex(idx).to_numpy()])
    left=x[['acc','url']].drop_duplicates();right=expected[expected.acc.isin(n.index)][['acc','url']].drop_duplicates()
    diff=left.merge(right,how='outer',indicator=True)
    bad.update(diff.loc[diff._merge!='both','acc'])
    key=left.groupby('acc').url.min()
    return x[x.url.eq(x.acc.map(key))].copy(),bad
def nonblank(x):return x.str.strip().ne('')
def assess(y,src,proxy):
    h,s,o,t,f=[v[v.fd.dt.year==y].copy() for v in src]
    rec={'year':y,'source_rows':dict(zip(('header','submission','owner','transaction','footnote'),map(len,[h,s,o,t,f])))}
    hc=disagreements(h,['issuerCik','acceptanceDatetime','type','filingDate','dateOfFilingDateChange'])
    sc=disagreements(s,['issuerCik','issuerCIK','issuerTradingSymbol','acceptanceDatetime','type','documentType','filingDate','dateOfFilingDateChange','remarks_tag','dateOfOriginalSubmission'])
    hv=h.drop_duplicates('acc').set_index('acc')
    u=s.drop_duplicates('acc').set_index('acc')
    rec.update(header=len(hv),submission=len(u),header_only=len(ids(h)-ids(s)),submission_only=len(ids(s)-ids(h)),header_conflict=len(hc),sub_conflict=len(sc),header_forms=dist(hv.type),forms=dist(u.documentType),copies=dist(s.groupby('acc').size()),url_duplicates=int(s.duplicated(['acc','url']).sum()))
    u['accepted']=clock(u.acceptanceDatetime);u['changed']=date(u.dateOfFilingDateChange)
    u['when']=u[['fd','changed','accepted']].max(axis=1).dt.normalize()
    u['doc_ok']=u.type.eq(u.documentType)&u.issuerCIK.eq(u.issuerCik)&u.issuerCik.ne('')&~u.index.isin(hc|sc)
    for col in ['issuerCik','acceptanceDatetime','type','filingDate','dateOfFilingDateChange']:
        u['doc_ok']&=u[col].eq(hv[col].reindex(u.index))
    u['timed']=u.accepted.notna()&(~nonblank(u.dateOfFilingDateChange)|u.changed.notna())
    u['original']=u.documentType.eq('4')&u.type.eq('4')&~nonblank(u.dateOfOriginalSubmission)
    u['amended']=u.documentType.eq('4/A')|u.type.eq('4/A')
    rec.update(missing_accept=count(u.accepted.isna()),date_change_present=count(nonblank(u.dateOfFilingDateChange)),change_differs=count(u.changed.notna()&u.changed.ne(u.fd)),accept_earlier=count(u.accepted.dt.normalize()<u.fd),accept_later=count(u.accepted.dt.normalize()>u.fd),clock_ge16=count(u.accepted.dt.hour>=16),doc_not_ok=count(~u.doc_ok),original=count(u.original),amend=count(u.amended),amend_original_date=count(u.amended&nonblank(u.dateOfOriginalSubmission)),remarks=count(nonblank(u.remarks_tag)))
    print(y,'header',rec,flush=True)
    o1,ob=mirrored(o,['rptOwnerCik','isDirector','isOfficer','isTenPercentOwner','isOther','officerTitle_tag','otherText_tag'],s)
    f1,fb=mirrored(f,['id','content_tag'],s)
    t1,tb=mirrored(t,[c for c in t if c not in ('acc','url','filerCik','fd')],s)
    for key,v,b in [('owner',o1,ob),('line',t1,tb),('note',f1,fb)]:
        rec[key+'_single_copy_rows']=len(v);rec[key+'_mirror_disagreement']=len(b);rec[key+'_orphan']=len(ids(v)-ids(s))
    own=o1.groupby('acc');u['owners']=own.rptOwnerCik.nunique().reindex(u.index)
    u['owner_rows']=own.size().reindex(u.index)
    u['mirrors']=s.groupby('acc').url.nunique()
    u['mirror_ok']=u.mirrors.eq(u.owners+1)&~u.index.isin(ob|tb|fb|set(s.loc[s.duplicated(['acc','url'],False),'acc']))
    o1['officer']=role(o1.isOfficer);o1['director']=role(o1.isDirector)
    o1['role_ok']=(o1.officer|o1.director).fillna(False)
    q=o1.drop_duplicates('acc').set_index('acc')
    for c in ('rptOwnerCik','officer','director','role_ok','isOther','isTenPercentOwner','officerTitle_tag','otherText_tag'):u[c]=q[c]
    u['solo']=u.owners.eq(1)&u.owner_rows.eq(1)&u.rptOwnerCik.fillna('').ne('')&u.rptOwnerCik.ne(u.issuerCik)
    rec.update(joint=count(u.owners>1),joint4=count((u.owners>1)&u.original),missing_owner=count(u.owners.isna()),missing_owner_cik=count(o1.rptOwnerCik.eq('')),mirror_formula_exception=count(u.mirrors.ne(u.owners+1)),mirror_issue=count(~u.mirror_ok),officer=dist(o1.isOfficer),director=dist(o1.isDirector))
    u['note_n']=f1.groupby('acc').size().reindex(u.index,fill_value=0)
    for tag in ['private','plan','market','related','other']:
        u[tag]=u.index.isin(f1.loc[f1.content_tag.str.contains('|'+tag,regex=False),'acc'])|u.remarks_tag.str.contains('|'+tag,regex=False)
    conflicts=f1.duplicated(['acc','id'],False)
    rec.update(duplicate_note_keys=count(conflicts),note_filings=count(u.note_n>0))
    p=proxy[(proxy.year==y)&proxy.proxy].set_index('cik')
    for c in ('ticker','stable_pair','last','entry','exit'):u[c]=u.issuerCik.map(p[c])
    u['mapped']=u.ticker.notna()
    u['proof_before']=date(u['last'].fillna(''))<u.when
    u['symbol_match']=u.ticker.eq(u.issuerTradingSymbol)
    rec.update(mapped_issuers=u.loc[u.mapped,'issuerCik'].nunique(),mapped4_issuers=u.loc[u.mapped&u.original,'issuerCik'].nunique(),mapped4=count(u.mapped&u.original),symbol_diff=count(u.mapped&~u.symbol_match),proof_not_prior=count(u.mapped&~u.proof_before))
    rec['nonderiv_type']=dist(t1.transactionType)
    rec['code']=dist(t1.transactionCode)
    rec['duplicate_line_keys']=int(t1.duplicated(['acc','tableRow'],False).sum())
    a=t1[t1.transactionCode=='P'].copy()
    econ=['acc','securityTitle','transactionDate','transactionCode','transactionShares','transactionPricePerShare','transactionAcquiredDisposedCode','directOrIndirectOwnership']
    rec['repeated_economics_rows']=int(a.duplicated(econ,False).sum())
    a['key_bad']=a.tableRow.eq('')|a.set_index(['acc','tableRow']).index.isin(t1[t1.duplicated(['acc','tableRow'],False)].set_index(['acc','tableRow']).index)
    a=a.join(u.drop(columns=['url','filerCik','filingDate','fd']),on='acc',how='left')
    a['td']=date(a.transactionDate)
    a['lag']=(a.when-a.td).dt.days
    for c in ['transactionShares','transactionPricePerShare']:a[c]=pd.to_numeric(a[c],errors='coerce')
    a['amount']=a.transactionShares*a.transactionPricePerShare
    fncols=[c for c in a if c.endswith('Fn')]
    book=f1.groupby('acc').id.agg(set).to_dict()
    refs=a[fncols].apply(lambda r:set(re.findall(r'F\d+',','.join(r))),axis=1)
    a['any_ref']=a[fncols].ne('').any(axis=1)
    a['broken_ref']=[bool(flag and (not rr or rr-book.get(ac,set()))) for ac,rr,flag in zip(a.acc,refs,a.any_ref)]
    rec.update(P=count(a.acc.notna()),p_joint=count(a.owners>1),p_amend=count(a.amended),p_missing_tx=count(a.td.isna()),p_negative_lag=count(a.lag<0),p_notes=count(a.note_n>0),p_ref=count(a.any_ref),p_ref_unresolved=count(a.broken_ref),p_private=count(a.private),p_plan=count(a.plan),p_market=count(a.market),p_related=count(a.related))
    a['common']=a.securityTitle.str.lower().str.strip().str.fullmatch(r'common (stock|shares?)')
    a['struct']=True
    funnel={}
    for key,z in [('original',a.original),('doc',a.doc_ok),('time',a.timed&a.lag.ge(0)),('lines',~a.key_bad&~a.broken_ref&a.mirror_ok),('direct',a.directOrIndirectOwnership.eq('D')&a.transactionAcquiredDisposedCode.eq('A')&a.transactionFormType.eq('4')&a.equitySwapInvolved.str.lower().isin(['0','false'])),('economics',a.transactionShares.gt(0)&a.transactionPricePerShare.gt(0)&np.isfinite(a.amount)),('common',a.common),('solo',a.solo),('role',a.role_ok),('mapped',a.mapped)]:
        a['struct']&=z.fillna(False).astype(bool)
        g=a[a.struct];funnel[key]=[len(g),g.acc.nunique(),g.issuerCik.nunique()]
    rec['funnel_lines_filings_issuers']=funnel
    rec['p_swap']=dist(a.equitySwapInvolved)
    b=a[a.struct].copy()
    rec['struct_officer']=count(b.officer);rec['struct_notes']=count(b.note_n.gt(0))
    rec['struct_market']=count(b.market);rec['struct_private']=count(b.private);rec['struct_plan']=count(b.plan)
    rec['struct_owners']=b.rptOwnerCik.nunique();rec['struct_multi_cik_issuers']=count(b.groupby('issuerCik').rptOwnerCik.nunique()>=2)
    rec['struct_amounts']=b.amount.describe().to_dict()
    rec['struct_stable']=count(b.stable_pair);rec['struct_older_proof']=count(b.proof_before)
    rec['lag_days']=b.lag.describe().to_dict()
    b.to_csv(O/f'candidates_{y}.csv',index=False)
    u[['issuerCik','accepted','fd','changed','when','type','documentType','original','amended','owners','mirrors','mirror_ok','doc_ok','timed','note_n','mapped','proof_before']].to_csv(O/f'docs_{y}.csv.gz',compression=dict(method='gzip',mtime=0))
    print('funnel',funnel,flush=True)
    return rec
if __name__=='__main__':
    src=[read(k) for k in ['header','submission','reportingowner','nonderiv','footnotes']]
    p=pd.read_csv(O/'identity.csv',dtype={'cik':str})
    ans=[assess(y,src,p) for y in [2018,2024]]
    (O/'audit.json').write_text(json.dumps(ans,indent=1,default=int,allow_nan=False)+'\n')
