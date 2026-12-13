"""SLX32 offline fact extraction. No strategy inputs are released."""
from basis import *
from datetime import timedelta
import csv,hashlib
raw=P/'raw'
manifest={x['cik']:x for x in json.load(open(raw/'manifest.json'))}
old={x['cik']:x for x in json.load(open('lab31/pilot.json'))['results']}
flow=dict(buy='PaymentsForRepurchaseOfCommonStock',issue='ProceedsFromIssuanceOfCommonStock',div='PaymentsOfDividendsCommonStock',capex='PaymentsToAcquirePropertyPlantAndEquipment',ocf='NetCashProvidedByUsedInOperatingActivities',income='NetIncomeLoss',ebit='OperatingIncomeLoss',tax='IncomeTaxExpenseBenefit',pretax='IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest')
stock=dict(ca='AssetsCurrent',cl='LiabilitiesCurrent',cash='CashAndCashEquivalentsAtCarryingValue',borrow='ShortTermBorrowings',due='LongTermDebtCurrent',debt='LongTermDebtNoncurrent',eq='StockholdersEquity',shares='CommonStockSharesOutstanding',taxdue='AccruedIncomeTaxesPayable',alltax='TaxesPayableCurrent')
def extract(doc,tag,cut,unit='USD',ns='us-gaap',forms=('10-K',)):
    return [x for x in doc['facts'].get(ns,{}).get(tag,{}).get('units',{}).get(unit,[]) if x.get('form') in forms and x.get('accn') and x.get('end') and x.get('filed') and x['end']<=x['filed']<cut and math.isfinite(float(x['val']))]
def pick(xs):
    if not xs:return 'missing',None
    if len({(x.get('start'),x['end'],x['filed'],x['accn'],x['val']) for x in xs})!=1:return 'conflict',None
    return ('zero' if xs[0]['val']==0 else 'observed'),xs[0]
def asset_pair(a,cut):
    a=[x for x in a if not x.get('start')]
    recent=[x for x in a if (D(cut)-D(x['end'])).days<=550]
    if not recent:return None,None
    key=max((x['end'],x['filed']) for x in recent)
    _,n=pick([x for x in recent if (x['end'],x['filed'])==key])
    if not n or n['val']<=0:return None,None
    _,b=pick([x for x in a if x['filed']==n['filed'] and x['accn']==n['accn'] and 349<=(D(n['end'])-D(x['end'])).days<=379])
    return n,b if b and b['val']>0 else None
def latest(xs):
    if not xs:return []
    key=max((x['end'],x['filed']) for x in xs)
    return [x for x in xs if (x['end'],x['filed'])==key]
def bundle(v,keys):return all(v.get(k) is not None for k in keys.split())
def mult(evs,a,b):return math.prod(f for d,f in evs if a<d<=b)
def netshares(now,prev,orig,factor):
    if not all(x and x>0 for x in (now,prev,orig,factor)):return None
    if not math.isclose(prev,orig*factor,rel_tol=1e-9):return None
    return math.log(now/prev)
def probe(r):
    c=r['cik'];cut=r['date'];m=manifest[c];out={**r,**link(r),**prices(r),'source_status':m['status']}
    if m['status']!='ok':return out
    b=(raw/(c+'.json.gz')).read_bytes();assert hashlib.sha256(b).hexdigest()==m['gzip_sha256']
    data=gzip.decompress(b);assert len(data)==m['size'] and hashlib.sha256(data).hexdigest()==m['sha256']
    doc=json.loads(data);assert int(doc['cik'])==int(c)
    if cut.startswith('2018'):out['same_raw31']=m['sha256']==old[c]['sha256']
    assets=extract(doc,'Assets',cut)
    n,b=asset_pair(assets,cut)
    out['asset_pair']=bool(n and b)
    if not n or not b:return out
    acc=n['accn'];end=n['end'];prior=b['end'];start=str(D(prior)+timedelta(days=1))
    out.update(accn=acc,filed=n['filed'],end=end,prior_end=prior,start=start,age=(D(cut)-D(end)).days)
    v={}
    def record(k,tag,xs,unit='USD',ns='us-gaap'):
        state,x=pick(xs)
        row=dict(date=cut,ticker=r['ticker'],cik=c,key=k,namespace=ns,tag=tag,unit=unit,state=state,candidates=len(xs))
        if x:row.update({f:x.get(f) for f in ['start','end','val','filed','form','accn']})
        facts.append(row);v[k]=x['val'] if x else None
        return x
    def same(tag,unit='USD'):
        return [x for x in extract(doc,tag,cut,unit) if x['accn']==acc and x['filed']==n['filed']]
    for suffix,asset in [('',n),('_p',b)]:record('assets'+suffix,'Assets',[asset])
    for k,tag in flow.items():
        record(k,tag,[x for x in same(tag) if x['end']==end and x.get('start')==start])
    for k,tag in stock.items():
        u='shares' if k=='shares' else 'USD'
        for suffix,d in [('',end),('_p',prior)]:
            record(k+suffix,tag,[x for x in same(tag,u) if x['end']==d and not x.get('start')],u)
    for k,tag in dict(total_div='PaymentsOfDividends',option_proceeds='ProceedsFromStockOptionsExercised',equity_buy='PaymentsForRepurchaseOfEquity',oil_property='PaymentsToAcquireOilAndGasProperty').items():
        record(k,tag,[x for x in same(tag) if x['end']==end and x.get('start')==start])
    for k in ('ebit','tax','pretax'):
        tag=flow[k]
        record(k+'_p',tag,[x for x in same(tag) if x['end']==prior and x.get('start') and 349<=(D(prior)-D(x['start'])).days<=379])
    original=[x for x in assets if x['end']==prior and x['filed']<=end and x['filed']<n['filed'] and x['accn']!=acc]
    # Only an earlier filing whose latest Assets endpoint is the comparison year.
    original=[x for x in original if max(z['end'] for z in assets if z['accn']==x['accn'])==prior]
    _,oa=pick(latest(original))
    tag=stock['shares']
    record('original_shares',tag,[x for x in extract(doc,tag,cut,'shares') if oa and x['accn']==oa['accn'] and x['filed']==oa['filed'] and x['end']==prior and not x.get('start')],'shares')
    factor=mult(out['splits'],prior,end)
    ni=netshares(v['shares'],v['shares_p'],v['original_shares'],factor)
    out.update(original_shares=v['original_shares'],prior_represented=v['shares_p'],shares=v['shares'],within_split=factor,after_split=mult(out['splits'],end,cut),share_pair=bundle(v,'shares shares_p'),basis_match=ni is not None)
    if out['id_pair'] and ni is not None:out['ni_diagnostic']=ni
    tag='EntityCommonStockSharesOutstanding'
    dei=record('cover',tag,latest([x for x in extract(doc,tag,cut,'shares','dei',('10-Q','10-K')) if not x.get('start')]),'shares','dei')
    if dei and dei['val']>0:
        out.update(cover_date=dei['end'],cover_age=(D(cut)-D(dei['end'])).days,cover_shares=dei['val'],cover_split=mult(out['splits'],dei['end'],cut))
    out['cap_block']='nonunique_or_unlinked' if not out['id_pair'] else 'missing_cover' if not dei else 'unverified_class_and_price_basis'
    out['market_cap_admitted']=False
    out.update({k:v[k] for k in flow})
    out['common3']=bundle(v,'buy issue div')
    if out['common3'] and min(v['buy'],v['issue'],v['div'])>=0:out['cash_to_common']=v['buy']+v['div']-v['issue']
    if bundle(v,'ocf capex') and v['capex']>=0:out['fcf_arithmetic']=v['ocf']-v['capex']
    def both(keys):return bundle(v,keys) and bundle(v,' '.join(k+'_p' for k in keys.split()))
    out['wc_inputs']=both('ca cl cash borrow due taxdue')
    out['capital_inputs']=both('eq cash borrow due debt')
    out['tax_inputs']=bundle(v,'ebit tax pretax') and v['pretax']>0 and 0<=v['tax']<=v['pretax']
    out['roic_screen']=out['capital_inputs'] and out['tax_inputs'] and r['group']=='nonfinancial'
    out['wc_before_tax_inputs']=both('ca cl cash borrow due')
    out['roiic_income_inputs']=both('ebit tax pretax')
    out['roiic_screen']=out['roic_screen'] and out['roiic_income_inputs'] and v['pretax_p']>0 and 0<=v['tax_p']<=v['pretax_p']
    out['reason_ni']='identity' if not out['id_pair'] else 'no_pair' if not out['share_pair'] else 'no_original' if v['original_shares'] is None else 'basis_mismatch' if ni is None else 'diagnostic_only'
    out['fcf_linked_nonfin']=r['group']=='nonfinancial' and out['id_pair'] and 'fcf_arithmetic' in out
    out['common3_linked']=out['id_pair'] and out['common3']
    out['ni_linked']=out['id_pair'] and ni is not None
    out['cover_present']=bool(dei and dei['val']>0)
    if out['wc_inputs'] and r['group']=='nonfinancial':
        def wc(s):return v['ca'+s]-v['cash'+s]-v['cl'+s]+v['borrow'+s]+v['due'+s]+v['taxdue'+s]
        out['wc_delta_screen']=wc('')-wc('_p')
    return out
facts=[]
rows=[probe(r) for r in csv.DictReader(open(P/'sample.csv'))]
x=pd.DataFrame(rows)
x.to_csv(P/'panel.csv',index=False)
a=pd.DataFrame(facts)
a.to_csv(P/'facts.csv',index=False)
assert (a.dropna(subset=['filed']).filed<a.dropna(subset=['filed']).date).all()
assert not x.market_cap_admitted.any()
print(x[['ticker','id_pair','asset_pair','basis_match','within_split','after_split','cover_age','common3','fcf_arithmetic','wc_inputs','roic_screen']].to_string(index=False))
cell=x[x['sample']=='cell'].copy()
fields='asset_pair id_pair share_pair basis_match ni_linked cover_present market_cap_admitted common3 common3_linked fcf_linked_nonfin capital_inputs tax_inputs roic_screen roiic_income_inputs roiic_screen wc_before_tax_inputs wc_inputs'.split()
for k in ['buy','issue','div','capex','ocf','income','fcf_arithmetic']:
    cell[k]=cell[k].notna()
    fields.append(k)
stats=[]
for key in [[],['date'],['group'],['date','group','eligible']]:
    for names,g in (cell.groupby(key) if key else [((),cell)]):
        stats.append(dict(**dict(zip(key,names if isinstance(names,tuple) else [names])),n=len(g),**{f:int(g[f].sum()) for f in fields}))
pd.DataFrame(stats).to_csv(P/'coverage.csv',index=False)
print(stats[0])
a[a.state.isin(['missing','conflict'])].groupby(['key','state']).size().to_csv(P/'failed_fields.csv',header=['n'])
assert cell.same_raw31.dropna().sum()==8 and len(cell)==16
for k,prior in zip(('buy','issue','div','capex','ocf','income'),('repurchase','issuance','dividends','capex','ocf','income')):
    for _,r in x[x.date=='2018-12-31'].iterrows():
        f=old[r.cik]['flows'][prior]['fact']
        assert r.accn==old[r.cik]['current']['accession']
        assert (pd.isna(r[k]) if not f else f['value']==r[k])
def test():
    z=x.set_index('ticker')
    assert z.loc['AAPL','within_split']==4 and not z.loc['AAPL','basis_match']
    assert z.loc['NVDA','after_split']==10 and z.loc['NVDA','within_split']==1
    assert not z.loc[['GOOGL','GOOG'],'id_pair'].any() and z.loc['TSLA','after_split']==5
    assert mult([('2020-05-01',.1),('2022-01-01',3)],'2019-12-31','2020-12-31')==.1
    assert netshares(400,400,100,4)==0 and netshares(400,100,100,4) is None
    assert netshares(10,10,100,.1)==0 and netshares(10,10,None,1) is None
    t=dict(form='10-K',filed='2020-02-02',end='2019-12-31',val=0,accn='a')
    doc={'facts':{'us-gaap':{'T':{'units':{'USD':[t]}}}}}
    assert extract(doc,'T','2020-02-02')==[] and extract(doc,'T','2020-02-03')==[t]
    assert pick([t,dict(t,val=5)])[0]=='conflict' and pick([])[0]=='missing' and pick([t])[0]=='zero'
    assert pick([t,dict(t,accn='b')])[0]=='conflict'
    print('PASS SLX31 comparison, filing, zero, conflicts, identity and split controls')
test()
# Reasons are cumulative. No row is rescued from another source.
issues=[]
for row in rows:
    def flag(area,reason):
        issues.append([row['date'],row['ticker'],row['cik'],area,reason])
    if not row['id_pair']:flag('identity','prior365_pair_absent_or_not_unique_or_changed')
    if not row['basis_match']:flag('NI','missing_pair' if not row['share_pair'] else 'no_prior_original' if row['original_shares'] is None else 'comparison_not_exact')
    flag('cap',row['cap_block'])
    if not row['cover_present']:flag('cap','cover_missing')
    for f in ('buy','issue','div','capex','ocf'):
        if row[f] is None:flag('flow',f+'_unavailable')
    if row['group']=='financial':flag('operating_metrics','financial_excluded')
    for f in ('wc_before_tax_inputs','wc_inputs','capital_inputs','tax_inputs','roiic_income_inputs'):
        if not row[f]:flag('screen',f+'_failed')
pd.DataFrame(issues,columns=['date','ticker','cik','area','reason']).to_csv(P/'issues.csv',index=False)
