import collections,gzip,json,re
from pathlib import Path
O=Path('lab83/results');O.mkdir(parents=True,exist_ok=True)
def read(p):
    with gzip.open(p,'rt') as f:return [json.loads(l) for l in f]
def write(p,rows):
    with gzip.GzipFile(filename=str(O/p),mode='wb',mtime=0) as f:
        for r in rows:f.write((json.dumps(r,ensure_ascii=True,sort_keys=True)+'\n').encode())
q=read('lab82/results/alias_queue.jsonl.gz');assert len(q)==463
reg=json.load(open('lab82/registry_v1.json'))['rows'];ids={r['id'] for r in reg}
# Each rule is source-specific and retains the exact label. No global fuzzy match.
rules=[]
def add(path,field,labels,components,code,blob,definition):
    for l in labels:rules.append(dict(path=path,field=field,label=l,ids=components.split(),code=code,code_blob=blob,definition=definition))
gdefs={'G0':('A01','stock scale1, floor0, reserve0, cap1'),'G1':('A02','scale.9, floor.1, reserve0, cap.1'),'G2':('A03 A05','scale1, floor0, reserve.5, cap.2'),'G3':('A02 A05','scale.95, floor.05, reserve.25, cap.2'),'G4':('A03','scale1, floor0, reserve.5, cap1'),'G5':('A02 A05','scale.9, floor.1, reserve.25, cap.2')}
for p,code,blob in [('evidence/slx04_multilayer_factorial_20261212.json','tools/pqm_signal_lab_slx04.py','a417566f28a93f00c0d20f13a8a80f839de45646'),('evidence/slx05a_diversification_stress_20261212.json','tools/pqm_signal_lab_slx05a.py','217976f0a426883ef73672177b904861bdb9d3b8'),('evidence/slx07_portfolio_gold_stress_20261212.json','tools/pqm_signal_lab_slx07.py','9309a5540fef3426dd6f6878a8f0a6c87713d8de')]:
    for l,(c,d) in gdefs.items():
        if 'slx07_' in p and l not in ('G0','G4','G5'):continue
        add(p,'gold',[l],c,code,blob,d+'; fraction of free reserve, cap at trade')
p='evidence/slx07_portfolio_gold_stress_20261212.json';code='tools/pqm_signal_lab_slx07.py';b='9309a5540fef3426dd6f6878a8f0a6c87713d8de'
for l in ['G4_ma200','G4_weekly_ma200','G4_vote2']:
    add(p,'gold',[l],'A03 A04',code,b,'G4 half free reserve, conditional on '+l[3:]+' signal; next session')
for p,code,b in [('evidence/slx08_reserve_competition_20261212.json','tools/pqm_signal_lab_slx08.py','3a7dec785c903fc381794e229058c29a44cbe084'),('evidence/slx07_portfolio_gold_stress_20261212.json','tools/pqm_signal_lab_slx07.py','9309a5540fef3426dd6f6878a8f0a6c87713d8de'),('evidence/slx05a_diversification_stress_20261212.json','tools/pqm_signal_lab_slx05a.py','217976f0a426883ef73672177b904861bdb9d3b8')]:
    add(p,'equity',['raw6m25'],'P01 P02 C01 C04',code,b,'75% frozen core target +25% annual raw6m rank sleeve times same aggregate stock target')
p='evidence/slx05a_diversification_stress_20261212.json';code='tools/pqm_signal_lab_slx05a.py';b='217976f0a426883ef73672177b904861bdb9d3b8'
for l,c,d in [('cash75','R01 A01 C04','75% of original core stock target; rest reserve'),('raw25','P01 C04','75/25 target pooling with annual raw'),('broad30_25','P01 C04 C07','75/25 target pooling with broad Top30')]:add(p,'equity',[l],c,code,b,d)
add('evidence/slx08_reserve_competition_20261212.json','model',['bond50'],'A07','tools/pqm_signal_lab_slx08.py','3a7dec785c903fc381794e229058c29a44cbe084','half free reserve to IEF')
add('lab21/results/result.json','equity',['price'],'P01 C03','lab21/reserve.py','b487ea556f41b3420ebb7135d0cdf7262a452d73','25% raw_all independent challenger with 75% R35 reserve sleeve')
add('lab22/results/result.json','model',['invvol'],'R06 C05','lab22/risk.py','d40df5442fbf4390905ad3b7aa9a9e08f8aaaa','normalized inverse trailing volatility weights, prior close inputs')
add('evidence/sl04b3b4_paired_daily_20261211.json','model',['low_beta'],'P23','tools/pqm_signal_lab_sl04b1.py','be040960e77643b97d358a9d56f03fe845837973','select six lowest beta in raw Top30')
for l in ['veto20','veto_full']:add('evidence/slx14a_annual_changes_20261212.json','method',[l],'C15','tools/pqm_signal_lab_slx14a.py','d38178c68d22539ae892bcc0f964297f65b59f04','bottom quintile fundamental veto; '+('matched pool' if l=='veto20' else 'full raw pool; retain missing'))
lookup={(r['path'],r['field'],r['label']):r for r in rules};assert len(lookup)==len(rules)
assert all(set(r['ids'])<=ids for r in rules)
resolved=[];remaining=[]
for a in q:
    r=lookup.get((a['path'],a['field'],a['label']))
    if r:resolved.append(dict(**a,adjudication=r))
    else:remaining.append(a)
assert len(resolved)+len(remaining)==463
write('resolved_labels.jsonl.gz',resolved);write('remaining_labels.jsonl.gz',remaining)
out=dict(original_queue=463,resolved=len(resolved),remaining=len(remaining),resolved_record_references=sum(x['records'] for x in resolved),remaining_record_references=sum(x['records'] for x in remaining),structural_queue_unchanged=73,original_rows_unchanged=True,limits='Source-specific label adjudication only; no full formula certification or removal of factor; repeated record references overlap.')
(O/'adjudication.json').write_text(json.dumps(out,indent=2)+'\n');print(out)
