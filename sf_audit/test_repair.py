"""Unit tests for the date-aware public repair layer. Run after audit.py."""
from decimal import Decimal
import unittest, pandas as pd
from guard import *
from clean import screen,ROOT
class BasketTests(unittest.TestCase):
    def setUp(self):
        self.h={'A':[2.]*150,'B':[1.]*149+[None]}
        self.groups={0:{'A':1.},1:{'B':.5,'A':.5}}
        self.t='2015-03-17'
    def act(self,mode=0,on=True,exits=None,prior=None,end=True,held=()):
        return decide(self.h,self.groups,prior or {},exits or set(),self.t,on,mode,end,held)
    def test_standby(self):
        state,target,_=self.act()
        self.assertEqual(target,{'A':1.})
        self.assertFalse(state[1]['ready'])
    def test_active(self):
        with self.assertRaises(ValueError):self.act(1)
    def test_no_stale_reactivation(self):
        state,_,_=self.act()
        self.h['B'][-1]=20.
        with self.assertRaises(ValueError):self.act(1,prior=state,end=False)
        self.assertIn('B',self.act(1)[1])
    def test_off(self):
        self.assertEqual(self.act(1,False,held=['B'])[1:],({},['B']))
    def test_missing_holding(self):
        with self.assertRaises(ValueError):self.act(held=['B'])
    def test_gone_not_redistributed(self):
        state,t,_=self.act(1,exits={'B'})
        self.assertEqual((t,state[1]['vacant']),({'A':.5},.5))
    def test_valid_but_cancelled(self):
        self.h['B'][-1]=3.
        self.assertEqual(self.act(1,exits={'B'})[1],{'A':.5})
    def test_empty_sleeve(self):
        self.assertEqual(self.act(0,exits={'A'})[1],{})
    def test_defective_prices(self):
        for x in [float('nan'),float('inf'),None,False,0.,-1.]:
            self.h['A'][0]=x
            with self.assertRaises(ValueError):self.act()
    def test_knowledge(self):
        e=dict(kind='converted',source='issuer',confirmed=True,id='B',known_on='2015-03-18',block_from=self.t)
        self.assertEqual(effective_exits([e],self.t),set())
        self.assertEqual(effective_exits([e],'2015-03-18'),{'B'})
        self.assertFalse(effective_exits([dict(e,block_from='2015-03-20')],'2015-03-19'))
        for change in [dict(kind='suspended'),dict(confirmed=False),dict(source='')]:
            self.assertFalse(effective_exits([dict(e,**change)],'2015-03-19'))
    def test_failed_sale_no_reinvestment(self):
        a,b=execution_check({'A':2,'B':-1},{'A':1.},set(),set())
        self.assertEqual((a,b),({},{'A':'RECHECK_FUNDS','B':'UNRESOLVED_SALE'}))
    def test_halt(self):
        a,b=execution_check({'A':-1,'B':1},{'A':1.,'B':1.},{'B'},set())
        self.assertEqual((a,b),({'A':-1},{'B':'UNPRICED_BUY'}))
    def test_sprint_receivable(self):
        dic=pd.read_csv(ROOT/'events.csv',dtype=str,keep_default_na=False).set_index('ticker').to_dict('index')
        x=claim(dic['S-202004'],100)
        self.assertEqual((x['cash_due'],x['shares_due'],x['spendable']),(Decimal('564.7658'),Decimal('26.1744048'),0))
        self.assertEqual(claim(dic['EP-201205'],100)['warrants_due'],Decimal(64))
        self.assertEqual(claim(dic['WBD'],100)['cash_due'],Decimal('3101.666668'))
    def test_invalid_budget(self):
        for w in [1.02,0,-1.,float('nan')]:
            with self.assertRaises(ValueError):evaluate_month(self.h,{'A':w},{},set(),self.t)
    def sample(self,n,d):
        return pd.DataFrame([[n,d,10.,10.]],columns=['ticker','date','close','adj_close'])
    def test_reuse(self):
        a=screen(pd.concat([self.sample('S-202004',d) for d in ('2013-07-10','2013-07-11','2013-07-12')]))
        self.assertEqual(a.price_pass.tolist(),[True,False,True])
        self.assertNotEqual(a.security_id.iloc[0],a.security_id.iloc[2])
    def test_blocked_prices(self):
        for n,d in [('WAMUQ-201203','2008-09-26'),('FRC','2023-05-01'),('SBNY','2023-03-13'),('SIVB','2023-03-10'),('TECH','2026-12-02'),('WBD','2026-10-06'),('BIIB','2006-03-08'),('SBNY','2023-03-28'),('FRX-201406','2014-07-01')]:
            z=screen(self.sample(n,d))
            self.assertTrue(z.eligible_close.isna().all() and z.signal_close.isna().all())
            self.assertEqual(z.close.iloc[0],10.)
    def test_zero_with_and_without_field(self):
        x=self.sample('X','2024-01-02')
        self.assertFalse(screen(x.assign(volume=0)).price_pass.any())
        flags=pd.read_csv(ROOT/'checks'/'spot_flags.csv').query("volume==0")
        checked=screen(flags[['ticker','date','close','adj_close']])
        self.assertEqual(checked.price_pass.sum(),39)
        self.assertEqual(set(checked[checked.price_pass].ticker),{'UA','HWM','AET-201811','CNC','TDC'})
        self.assertFalse(screen(flags[['ticker','date','close','adj_close']].assign(close=1.)).price_pass.any())
    def test_scale_no_change_to_source(self):
        x=self.sample('CNC','2020-02-26').assign(close=54.39,volume=0)
        y=screen(x)
        self.assertEqual(y.volume.iloc[0],0.)
        self.assertAlmostEqual(y.eligible_close.iloc[0],54.39)
    def test_missing_date_and_future(self):
        d=['2024-01-02','2024-01-03','2024-01-04','2024-01-05']
        v=aligned_history(d,[(d[i],'x',12.,True) for i in (0,2,3)],d[2],3)
        self.assertEqual(v['x'],[12.,None,12.])
        with self.assertRaises(ValueError):aligned_history(d,[('2024-01-03','x',1.,True)]*2,d[2],3)
    def test_break_in_history(self):
        x=screen(pd.concat([self.sample('SW',d) for d in ['2024-07-05','2024-07-08']]))
        self.assertEqual(x.security_id.nunique(),2)
    def test_duplicate(self):
        z=self.sample('X','2024-01-02')
        with self.assertRaises(ValueError):screen(pd.concat([z,z]))
    def test_bad_or_unknown(self):
        z=self.sample('X','2024-01-02')
        with self.assertRaises(ValueError):screen(z.assign(date='2026-12-16'))
        self.assertFalse(screen(z.assign(close=None).astype({'close':float})).price_pass.any())
    def test_all_178(self):
        banned=pd.read_csv(ROOT/'results'/'blocked_dates.csv')
        self.assertEqual(len(banned),178)
        self.assertFalse(screen(banned[['ticker','date']].assign(close=3.,adj_close=3.)).price_pass.any())
if __name__=='__main__':unittest.main(verbosity=2)
