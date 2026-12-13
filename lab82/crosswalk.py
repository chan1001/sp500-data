"""Conservative alias crosswalk; every input retained; no automatic semantic certification."""
import json,gzip,re,collections
from pathlib import Path
O=Path('lab82/results');O.mkdir(parents=True,exist_ok=True)
def read(p):
    with gzip.open(p,'rt') as f:return [json.loads(l) for l in f]
def write(p,rows):
    with gzip.GzipFile(filename=str(O/p),mode='wb',mtime=0) as f:
        for r in rows:f.write((json.dumps(r,sort_keys=True,ensure_ascii=True,separators=(',',':'))+'\n').encode())
reg=json.load(open('lab81/registry_v0.json'))['rows'];ids={r['id'] for r in reg};assert len(ids)==94
# Alias matches are leads, not formula equivalence. Context is kept for later adjudication.
rules=[
('P01',r'^(raw|raw_all|raw_matched|mom|annual_raw|m12|mom12|raw12|raw20|raw6)(?:$|_)'),
('P02',r'(?:^|_)(mom6|m6|6m|dual|multihorizon|raw6m)(?:$|_)'),
('P03',r'(?:^|_)(mom3|m3|3m|accel)(?:$|_)'),
('P04',r'skipmonth|skip_month|12_1|12m1'),
('P05',r'(?:^|_)(res|resid|residual|dr|market_resid)(?:$|_|[0-9])'),
('P06',r'industry_(?:resid|market)'),
('P07',r'nearhigh|near_high|high52|raw_high|52_week'),
('P08',r'updays|up_days|^id$|information_discreteness'),
('P09',r'diffusion|jump'),
('P10',r'smooth|signed_r2|trend_r2'),
('P11',r'risk_adj|rawvol|return_vol'),
('P12',r'underwater'),
('P13',r'reversal|reverse|delay'),
('P14',r'absolute50|trend_momentum|absolute_mom'),
('P15',r'lowvol|low_vol'),
('P16',r'industry_(?:relative|raw|blend|rotation)|(?:^|_)(relative12|relative20|rotation12|rotation20)'),
('P17',r'volume_confirmation|volume_confirm|fusionv(?:$|[0-9])|^confirm$'),
('P18',r'volume_surprise|abnormal_volume|volume_anomaly'),
('P19',r'volume_divergence|price_volume_divergence'),
('P20',r'lowmax|low_max|fusionl(?:$|[0-9])'),
('P21',r'leadership|rank_deterioration'),
('P22',r'rebound'),
('F01',r'(?:^|_)roa(?:$|_)|annual_roa_change'),
('F02',r'(?:^|_)roe(?:$|_)'),
('F03',r'revenue_growth|revenue_ttm_growth'),
('F04',r'ocf_assets|cash_assets'),
('F05',r'cash_margin|cash_ttm_margin|^margin_(?:broad|prior365|blend|mom)'),
('F06',r'accrual|^quality$|quality_blend'),
('F07',r'asset_growth|low_growth|growth_blend|^inv$'),
('F08',r'fcf_assets|free_cash_flow|^fcf$'),
('F09',r'gross_assets|gross_profit|operating_profitability|^op$'),
('F10',r'income_improve|profit_ttm_change|^profit(?:$|_(?:broad|prior365|blend|mom))'),
('F11',r'(?<!cash_)margin_improve'),
('F12',r'ocf_improve|cash_ttm_change'),
('F13',r'profit_q_(?:accel|yoy)'),
('F14',r'revenue_q_(?:accel|yoy)'),
('F15',r'cash_q_(?:accel|yoy)'),
('F16',r'financial_price_divergence|^divergence$'),
('F17',r'sic_(?:global|relative)|(?:global|relative|quota)_(?:cash|blend)'),
('F18',r'net_issuance|share_issuance|dilution|^ni$'),
('F19',r'working_capital'),
('F20',r'roic'),
('F21',r'capex|repurchase|buyback|shareholder_yield'),
('F22',r'^(value|valuation)(?:$|_)'),
('F23',r'quality4|improve3|^joint(?:$|_)|^fusion(?:$|_nocash)'),
('E01',r'insider|form4|form_4'),('E02',r'clustered_insider|opportunistic|routine_insider'),('E03',r'insider_buyback'),
('E04',r'13f'),('E05',r'13g|13d|activism'),('E06',r'campaign|activist_demand'),('E07',r'filing_delay|cadence|reporting_delay'),('E08',r'late_filing|correction|nt_10'),
('R01',r'(?:^|_)(r35|champion|old_r35)(?:$|_)'),('R02',r'rsi70'),('R03',r'spy200|spy_trend|^ma200$|^ma150$'),
('R04',r'stock_ma|individual_exit'),('R05',r'breadth'),('R06',r'risk75|minvar|realized_vol|risk_parity|^rv20$|vol_budget|r35_vol'),('R07',r'vix|inversion_vix'),('R08',r'vrp'),('R09',r'hyst|panic'),('R10',r'spf|recession_prob'),('R11',r'term_inversion|treasury_inversion|^inversion$'),('R12',r'sloos|tighten|loan_demand|^credit$|^joint_credit$'),('R13',r'baa10y|ebp|credit_spread|high_yield'),('R14',r'cftc|cot'),('R15',r'carry'),('R16',r'financing_purpose|loan_reason'),('R17',r'volume_gate|volume_risk'),
('A01',r'^(cash|bills|tb3ms)$|(?:^|_)cash(?:$|_)'),('A02',r'core10|totalcore|strategic_gold|fixed_gold'),('A03',r'gold50|reserve50|dynamic_always|gold_always'),('A04',r'dynamic_vote|gold_vote|vote2|gold_relative|gold_trend'),('A05',r'core10_(?:cap|uncap)|core_dynamic|reserve_guard|reserve_cap'),('A06',r'gold_graded|gold_stop|reentry'),('A07',r'ief|^bond$|_bond$'),('A08',r'shy'),('A09',r'winner12|winner_multi|eligible_equal|fixed_mix|reserve_competition'),('A10',r'credit_gold|gold_credit'),('A11',r'^(flat|bear_drift|transplant_1980_1995|gold_bear)$'),
('C01',r'blend|fusion|integrated|multihorizon'),('C02',r'consensus|price_vote|^vote$'),('C03',r'^(mix_|separate|ind_res)|_mix_'),('C04',r'pooled|integrated|ensemble'),('C05',r'risk75|minvar|risk_parity|fixed_monthly|fixed_annual|^equal$'),('C06',r'quarterly|monthly|stagger|phase[0-9]'),('C07',r'(?:top|annual|raw|dual|resid|blend|diverse|rotation)(?:6|10|12|14|20|24|30)(?:$|_)'),('C08',r'quota|diverse|industry_neutral'),('C09',r'cap33|cap42|daily5|capacity|recipient|redistribut'),('C10',r'(?:^|_)spy(?:$|_)|index25|core_satellite'),('C11',r'60_40|60_30|stock_bond|strategic'),('C12',r'style_equal|profit_momentum|value_profit|conservative'),('C13',r'holding_age|stagger|phase[0-9]|leadership')]
compiled=[(i,re.compile(p)) for i,p in rules];assert set(i for i,_ in compiled)<=ids
sem=set('model arm base strategy variant factor equity gold reserve risk method portfolio signal mode type family control selector sleeve benchmark name'.split())
metadata=set('primary cost30 unresolved_zero zero actual observed stress broad strict neutral matched prior365 full early late pre2024 recent cash_on false true yearly annual monthly quarterly'.split())
def normalize(v):return re.sub(r'[^a-z0-9]+','_',str(v).lower()).strip('_')
def classify(key,val,path):
    s=normalize(val)
    if key not in sem and key!='nav':return dict(status='PARAMETER_CONTEXT',ids=[])
    if key=='nav':
        # Drop known scenario suffix only; preserve original label in output.
        s=re.sub(r'_(primary|cost30|unresolved_zero|zero)$','',s)
    found={i for i,p in compiled if p.search(s)}
    # The ambiguous "cash" token in financial labels is not evidence of reserve cash.
    if re.search(r'cash_(assets|margin|ttm|q_|blend)|dual_cash|fusion_nocash',s):found.discard('A01')
    if 'lab20/' in path and s.startswith(('cash_assets','cash_margin','cash_blend','price_','spy_')):
        found.add('C03')
        if s.startswith('cash_blend'):found.update(('F04','C01'))
    if key=='gold' and s=='vote':found={'A04'}
    if key=='gold' and s=='cash':found={'A01'}
    if s in ('cash','bond','gold') and key in ('gold','reserve'):found={'cash':{'A01'},'bond':{'A07'},'gold':{'A04'}}[s]
    if s=='dual' or s.startswith('dual_res'):found.update(('P01','P02','C01'))
    if s.startswith('dual_res'):found.add('P05')
    if not found and s in metadata:return dict(status='PARAMETER_CONTEXT',ids=[])
    return dict(status='ALIAS_LEAD' if found else 'UNRESOLVED',ids=sorted(found))
configs=read('lab81/results/configs.jsonl.gz');artifacts=read('lab81/results/artifacts.jsonl.gz')
ledger=[];unmapped=collections.Counter();links=collections.Counter();tokens={};source=collections.defaultdict(collections.Counter)
def record(path,blob,loc,dim,count):
    out={k:classify(k,v,path) for k,v in dim.items()}
    hits=sorted({i for a in out.values() for i in a['ids']})
    unresolved=[k for k,a in out.items() if a['status']=='UNRESOLVED']
    for k in unresolved:unmapped[(path,blob,k,str(dim[k]))]+=1
    for i in hits:links[i]+=1
    for k,a in out.items():
        if a['status']!='PARAMETER_CONTEXT':
            t=(path,blob,k,str(dim[k]));tokens[t]=a
    status='PARTIAL_ALIAS' if hits and unresolved else 'ALIAS_ONLY' if hits else 'UNRESOLVED' if unresolved else 'CONTEXT_ONLY'
    ledger.append(dict(path=path,blob=blob,location=loc,dimensions=dim,rows=count,component_ids=hits,field_mapping=out,status=status))
    source[(path,blob)][status]+=1
for e in configs:
    for g in e['groups']:
        for q in g['configs']:record(e['path'],e['blob'],g['location'],q['dimensions'],q['rows'])
nconfig=len(ledger);assert nconfig==11500
for e in artifacts:
    if e['kind']=='nav_header' and e['status']=='HEADER_INDEXED':
        for v in e['labels']:record(e['path'],e['blob'],'nav_header',{'nav':v},1)
write('crosswalk.jsonl.gz',ledger)
queue=[dict(path=p,blob=b,field=k,label=v,records=n) for (p,b,k,v),n in sorted(unmapped.items())]
write('alias_queue.jsonl.gz',queue)
write('source_coverage.jsonl.gz',[dict(path=p,blob=b,counts=dict(c)) for (p,b),c in sorted(source.items())])
structural=read('lab81/results/review_queue.jsonl.gz');assert len(structural)==73
write('structural_queue.jsonl.gz',structural)
result=dict(status='ALIAS_RECONCILIATION_NOT_FORMULA_CERTIFICATION',config_records=nconfig,nav_columns=len(ledger)-nconfig,total=len(ledger),record_status=dict(collections.Counter(x['status'] for x in ledger)),unique_source_field_tokens=len(tokens),unresolved_source_field_tokens=len(queue),structural_queue=len(structural),registry_count=len(ids),registry_with_alias_leads=len(links),registry_without_alias_leads=sorted(ids-set(links)),links=dict(links),largest_unresolved=[dict(path=p,field=k,label=v,records=n) for (p,b,k,v),n in unmapped.most_common(35)])
(O/'crosswalk_summary.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result,indent=2))
