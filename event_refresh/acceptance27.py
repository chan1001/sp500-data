import sys
sys.path.insert(0,'review_src')
from datetime import date,timedelta
from decimal import Decimal as D
from session_calendar import close_time
from planner import plan
from ledger import blank,charge_buy
from polaris import event,policy
from signal_engine import market_step
h='e'*64;signal=date(2027,1,4);execution=date(2027,1,5);now=close_time(signal)
def case(lock=False,openorder=False,power='100',stale=False,held=False,gold='full',missing=False):
 s=blank();s.update(account='TEST',settled=D('100'),positions={'A':D('9')} if held else {},funding_locks={'A':True} if lock else {},orders={'X':{'status':'PARTIAL'}} if openorder else {})
 q={k:dict(tradable=True,kind='RAW',currency='USD',timestamp=now,step='0.001',price='100',source_hash=h) for k in ['A','GLDM']}
 if missing:del q['GLDM']
 return plan(state=s,head=h,reconciliation=dict(head=h,status='MATCH',broker_buying_power=power),signal=signal,execution=execution,now=now,snapshot_time=now-timedelta(minutes=6*stale),source_hash=h,stock_weights={'A':'0.5'},defensive_id=None,quotes=q,reserve='0',fee_buffer='0',price_buffer='0',execution_allowance='0',mode='preview',gold_event=gold,gold_share='0.8')
def reject(fn):
 try:fn()
 except ValueError:return
 raise AssertionError
assert case()['status']=='BUY_STAGE_CANDIDATE'
assert case(held=True)['status']=='SELL_STAGE_ONLY'
assert case(held=True,lock=True)['status']=='BLOCKED_RESALE_REVIEW'
assert case(power='1')['status']=='BLOCKED_BUY_BUDGET'
assert all(x['security_id']=='GLDM' for x in case(held=True,gold='reserve')['legs'])
assert case(held=True,missing=True)['status']=='STOCK_REDUCTION_REVIEW_ONLY'
reject(lambda:case(stale=True));reject(lambda:case(openorder=True))
o=dict(target={'A':.5},rebalance_candidate=False,reasons=[],month_end_report=True)
assert event(o)=='reserve' and policy(o,None)['blocked']
assert event(dict(o,month_end_report=False))=='hold'
s=dict(market_on=True,lock_top6=True,under_97_streak=0)
for j in range(3):s=market_step(s,96.,100.,95.,False)
assert not s['market_on'] and not s['lock_top6']
s=blank();day='2027-01-05';s.update(account='TEST',sale_dates={'s':day},unsettled={'s':D(100)})
proof=dict(account='TEST',confirmed=True,cash_account_unrestricted=True,date=day,model='PQM_A1G_DGS10',evidence_hash=h,sale_ids=['s'],available_to_trade='100')
evt=dict(date=day,sale_credit=proof,event_id='BUY1')
charge_buy(s,evt,D(80),D(80))
reject(lambda:charge_buy(s,dict(evt,event_id='BUY2'),D(21),D(20)))
print('12 synthetic checks passed')
