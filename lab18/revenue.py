"""Only harmonize revenue with pre-cutoff evidence of identical scope and overlapping values."""
from normalize import D,flow,require
TAGS={'RevenueFromContractWithCustomerExcludingAssessedTax','SalesRevenueNet','Revenues'}
def revenue(series,cut,proof=None):
    tags={x['tag'] for x in series}
    require(tags<=TAGS)
    if len(tags)==1:return flow(series,cut)
    require(len(tags)==2 and proof and proof['accession'] and proof['scope_note'] and D(proof['filed'])<cut)
    require(len({x['cik'] for x in series})==1 and all(x['unit']=='USD' and x['basis']==proof['basis'] for x in series))
    require(proof['basis'] and proof['cik']==series[0]['cik'])
    # Require overlapping annual and interim observations. No automatic tag substitution.
    for pair,annual in [(proof['annual'],True),(proof['interim'],False)]:
        a,b=pair
        require({a['tag'],b['tag']}==tags and float(a['v'])==float(b['v']) and float(a['v'])>0)
        require(a['start']==b['start'] and a['end']==b['end'])
        days=(D(a['end'])-D(a['start'])).days
        require(349<=days<=379 if annual else 70<=days<=300)
        for x in pair:
            require(x['accn'] and D(x['end'])<=D(x['filed'])<cut and x['unit']=='USD' and x['basis']==proof['basis'] and x['cik']==proof['cik'])
    return flow([dict(x,tag='verified_revenue') for x in series],cut)

def diagnosis():
    from normalize import read
    rows=read('evidence/slx17e_2018_coverage_diagnosis_20261212.json')['result']['rows']
    blocked=[]
    for r in rows:
        fields=r['fields']['revenue']
        series=[fields[k] for k in ('annual','current_ytd','prior_ytd','prior_annual','two_year_ytd')]
        if all(series) and len({x['tag'] for x in series})>1:
            try:revenue(series,D(r['date']))
            except ValueError:blocked.append(r['ticker'])
            else:raise AssertionError('unsupported transition')
    return blocked
