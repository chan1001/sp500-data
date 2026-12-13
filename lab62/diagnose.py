"""Post-audit descriptive concentration, no tests on returns, no parameters fit."""
from audit import *
originals=pd.read_csv('lab62/originals.csv')
notes=read('footnotes')
book=notes[notes.id=='F1'].drop_duplicates(['acc','id']).set_index('acc').content_tag.str[:24]
errors=set().union(*(json.load(open(p))['error_accns'] for p in S.glob('*.json')))
x=[];checks=[];flags=[];exception_docs=[]
for y in [2018,2024]:
    a=pd.read_csv(O/f'candidates_{y}.csv',dtype={'issuerCik':str,'rptOwnerCik':str})
    u=pd.read_csv(O/f'docs_{y}.csv.gz',dtype={'issuerCik':str})
    u['year']=y
    err=(~u.mirror_ok|~u.doc_ok|~u.timed|(u.changed.notna()&(u.fd!=u.changed))|(u.accepted.str[:10]!=u.fd))
    exception_docs.append(u[err])
    v=originals.iloc[int(y==2024)]
    b=a[(a.acc==v.accession)&(a.transactionShares==v.shares)]
    assert len(b)==1
    r=b.iloc[0]
    for key,z in [('ticker','ticker'),('filingDate','filingDate'),('transactionDate','transactionDate'),('transactionPricePerShare','price'),('sharesOwnedFollowingTransaction','post'),('transactionCode','code'),('transactionAcquiredDisposedCode','acq'),('directOrIndirectOwnership','ownership')]:
        assert r[key]==v[z],(key,r[key],v[z])
    assert r.transactionPricePerShareFn=='F1'
    same=book.at[v.accession]==v.footnote_sha256_from_pdf_text[:24]
    same_notes=a.acc.map(book).eq(v.footnote_sha256_from_pdf_text[:24]) & (a.transactionPricePerShareFn=='F1')
    checks.append(dict(acc=v.accession,table_match=True,fn_id_match=True,exact_note_digest_96bit=bool(same),same_note_price_rows=int(same_notes.sum()),same_note_owners=a[same_notes].rptOwnerCik.nunique(),status=v.classification))
    assert not same_notes.any() or (v.ticker=='SPG' and same and a.loc[same_notes,'ticker'].eq('SPG').all())
    a['confirmed_plan']=same_notes
    a['sale_wording_hold']=a.acc.eq('0001127602-18-031208')
    a['year']=y
    key=['issuerCik','rptOwnerCik','td']
    a['same_price_owners']=a.groupby(['ticker','td','transactionPricePerShare']).rptOwnerCik.transform('nunique')
    a['same_day_same_price']=a.same_price_owners.gt(1)
    a['off_quarter']=date(a.td)<pd.Timestamp(f'{y}-10-01')
    a['amend_link_unresolved']=a.issuerCik.isin(u[u.amended].issuerCik)
    a['officer_flag']=a.officer.eq(True)
    a['age_prior_year']=date(a.td).dt.year.lt(y)
    # Quarterly collisions reflect mechanical co-occurrence, never independence.
    counts=a.groupby(['ticker','rptOwnerCik']).agg(rows=('acc','size'),filings=('acc','nunique'),days=('td','nunique'),gross=('amount','sum'))
    top=counts.nlargest(1,'gross')
    z=dict(year=y,provider_error_accession_overlap=len(errors&set(u.acc)),flagged_documents=int(err.sum()),rows=len(a),events=len(a.drop_duplicates(key)),officer_filings=a[a.officer_flag].acc.nunique(),officer_issuers=a[a.officer_flag].issuerCik.nunique(),officer_owners=a[a.officer_flag].rptOwnerCik.nunique(),same_price=int(a.same_day_same_price.sum()),earlier_quarter=int(a.off_quarter.sum()),older_year=int(a.age_prior_year.sum()),amend_issuer_rows=int(a.amend_link_unresolved.sum()),raw_notional=float(a.amount.sum()),largest_owner_issuer=top.index[0][0],largest_rows=int(top.rows.iat[0]),largest_days=int(top.days.iat[0]),largest_filings=int(top.filings.iat[0]),largest_share=float(top.gross.iat[0]/a.amount.sum()))
    print(z);x.append(z)
    flags.append(a.groupby(['year','ticker']).agg(owners=('rptOwnerCik','nunique'),rows=('acc','size'),filings=('acc','nunique'),dates=('td','nunique'),officer_rows=('officer_flag','sum'),max_owners_same_price=('same_price_owners','max'),prior_calendar_year=('age_prior_year','sum'),confirmed_plan=('confirmed_plan','sum'),wording_hold=('sale_wording_hold','sum'),gross=('amount','sum')))
pd.concat(flags).to_csv(O/'concentration.csv')
pd.concat(exception_docs).to_csv(O/'exceptions.csv',index=False)
pd.DataFrame(x).to_csv(O/'diagnostic.csv',index=False)
pd.DataFrame(checks).to_csv(O/'original_check.csv',index=False)
