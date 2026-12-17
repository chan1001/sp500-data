"""Offline tests run against the distributed evidence. No credentials or network."""
import unittest,tempfile
import pandas as pd,numpy as np
from decimal import Decimal as D
from ledger import BOOK,rights,HERE,export
from classify import build
from special_cases import compute
from finra_activity import validate
def load(name):return pd.read_csv(HERE/('evidence/'+name+'.csv'))
class Audit(unittest.TestCase):
    def test_full_gap_registry(self):
        a=pd.read_csv(HERE/'entitlements.csv')
        gaps=pd.read_csv(HERE.parent/'results/missing_audit.csv')
        self.assertEqual(len(gaps),148)
        g=gaps.query('event_class=="CORPORATE_EXIT"')
        self.assertEqual(len(g),144)
        self.assertEqual(set(g.ticker),set(a.ticker))
        self.assertTrue((g.merge(a,on='ticker',validate='many_to_one').date>=g.merge(a,on='ticker').first_block).all())
        self.assertEqual(((a.ratio==0).sum(),(a.cash_usd==0).sum(),((a.ratio>0)&(a.cash_usd>0)).sum()),(34,19,25))
        self.assertEqual(len(BOOK),98)
        with tempfile.TemporaryDirectory() as folder:
            from pathlib import Path
            p=Path(folder)/'out.csv'
            export(p)
            self.assertEqual(p.read_bytes(),(HERE/'evidence/ledger.csv').read_bytes())
    def test_no_early_or_bad_units(self):
        for t in BOOK.values():
            with self.assertRaises(ValueError):rights(t.old_id,1,'1999-01-01')
            x=rights(t.old_id,100,t.first_block)
            self.assertFalse(x['receipt_confirmed'])
            self.assertEqual(x['shares_available_added']+x['cash_available_added'],0)
        for n in [0,-1,float('inf'),float('nan')]:
            with self.assertRaises(ValueError):rights('ANSS',n,'2025-07-17')
    def test_no_false_successions(self):
        for n in ('WAMUQ-201203','MIR-201012','MTLQQ-201103','S-202004@2013-07-11','AET-201811','CB','NOT_IN_BOOK'):
            with self.assertRaises(KeyError):rights(n,100,'2026-12-15')
        self.assertEqual(rights('AET-201811@2000-12-14',100,'2018-11-29')['units'],D('83.78'))
    def test_variants(self):
        s=rights('S-202004',100,'2013-07-11')
        self.assertEqual((s['base_receivable_usd'],s['units']),(D('564.7658'),D('26.1744048')))
        self.assertEqual(rights('EP-201205',100,'2012-05-25')['warrants'],64)
        x=rights('ANSS',100,'2025-07-17')
        self.assertEqual((x['base_receivable_usd'],x['units']),(D('19991'),D('33.99')))
        self.assertEqual(rights('CB-201601',100,'2016-01-15')['units'],D('60.19'))
        self.assertEqual(rights('HCBK-201510',1,'2015-11-02')['base_receivable_usd'],D('10.062172'))
    def test_separate_distributions(self):
        h=rights('HOLX',100,'2026-04-07')
        self.assertEqual((h['base_receivable_usd'],h['cvr_count'],h['cvr_max_total_only']),(7600,100,300))
        self.assertEqual(rights('CMX-200703',2,'2007-03-22')['separate_payment_check_only'],15)
        self.assertEqual(rights('MOLX-201312',10,'2013-12-09')['separate_payment_check_only'],D('1.80'))
    def test_sector_provenance(self):
        g=load('groups')
        pd.testing.assert_frame_equal(g,build())
        self.assertEqual(len(g),1607)
        self.assertTrue((g.known_by<=g.date).all())
        self.assertEqual(g.query('source=="SIC_PROXY"').ticker.to_list(),['SHLD-201810']*3)
        self.assertFalse((g.query('date>="2005-12-30"').source.isin(['SIC_PROXY','SNAPSHOT'])).any())
        q=load('proxy_followup')
        self.assertTrue(len(q)==32 and q.agrees.all())
        self.assertTrue((q.later_filing>=q.formation).all())
    def test_all_formation_choices(self):
        q=load('basket_changes').set_index('date')
        self.assertEqual(len(q),252)
        self.assertEqual(q.changed.sum(),58)
        self.assertEqual(q[q.index.str[5:7]=='12'].changed.sum(),5)
        for d,g in load('groups').groupby('date'):
            self.assertEqual(q.loc[d,'top6'],','.join(g.ticker[:6]))
            self.assertEqual(q.loc[d,'new_b3'],','.join(g.drop_duplicates('sector').ticker[:3]))
    def test_closed_and_claims(self):
        x=load('actions');r=load('replay')
        self.assertEqual(len(r),36)
        self.assertEqual((r.target_legs.sum(),r.claims.sum(),r.rejects.sum(),r.quarantines.sum()),(21281,93,7,0))
        d=x[x.action=='receivable']
        self.assertEqual(d.ticker.nunique(),8)
        keys=['anchor','model','ticker']
        j=d.merge(x[x.action=='scenario_receipt'],on=keys,validate='one_to_one')
        self.assertTrue(len(j)==93 and (j.date_x<j.date_y).all() and (j.date_ref_x==j.date_y).all())
        self.assertTrue(set(d.ticker)<=set(BOOK))
        self.assertEqual(load('basket_audit').checks.sum(),17280)
    def test_extension(self):
        c=load('extension_baskets')
        self.assertEqual(len(c),1512)
        self.assertEqual(c.unexplained.sum(),0)
        self.assertTrue((c.groupby(['model','date']).slot.nunique()==2).all())
        e=load('extension')
        self.assertTrue((e.claims_2026==e.receipts_2026).all())
        self.assertEqual(e.set_index('model').loc['SF','claims_2026'],1)
    def test_published_paths(self):
        y=load('replay')
        x=y[y.anchor==12].set_index('model')
        for n,g in load('annual').groupby('model'):
            self.assertEqual(len(g),20)
            self.assertAlmostEqual(100*((1+g['return']).prod()**.05-1),x.loc[n,'cagr'],places=8)
        self.assertAlmostEqual(x.loc['SF','delta_cagr_pp'],-.588758279728,places=7)
        self.assertEqual((y.pivot(index='anchor',columns='model',values='cagr').eval('SF < NVRED')).sum(),12)
        s=load('close_stress')
        self.assertTrue(len(s)==72 and s.same_instructions.all() and s.delta_cagr_pp.abs().max()<1e-9)
    def test_held_disagreements(self):
        a,b=load('av_held'),load('stooq_held')
        self.assertEqual((len(a),len(b),len(pd.concat([a,b]).drop_duplicates(['ticker','date']))),(18,23,40))
        self.assertLess(a.checker_gap_bp.max(),1.51)
        pd.testing.assert_frame_equal(compute().fillna({'child':''}),load('reconstructions').fillna({'child':''}),check_dtype=False,atol=1e-7)
        self.assertEqual(set(b[b.evidence.isin(['REVIEW','CHECK_SPLIT'])].ticker),{'FHN','DECK','ATI'})
        self.assertEqual(len(load('stooq_review')),3042)
        self.assertEqual(len(load('av_recheck')),3135)
    def test_fund_and_manager(self):
        a=load('fund_marks')
        b=load('quarter_review')
        self.assertEqual(len(a)+len(load('unmatched_marks')),4905)
        self.assertEqual((len(a),len(b)),(4900,187))
        self.assertEqual(a.report_end.nunique(),66)
        self.assertEqual(b.compared.value_counts().to_dict(),{'NEAR_PRICE':174,'NEAR_FUND':12,'UNRESOLVED':1})
        self.assertTrue((b.manager_filed>b.date).all())
        self.assertTrue((a.filed>a.date).all())
        self.assertTrue(np.allclose(a.usd_per_share,a.amount/a.shares,atol=1e-7))
        self.assertTrue(np.allclose(b.manager_per_share,b.value_usd/b.shares,atol=1e-7))
        diff=b[(b.usd_per_share/b.close-1).abs()>.01]
        self.assertEqual(len(diff),25)
        self.assertEqual(diff[diff.compared!='NEAR_PRICE'].ticker.tolist(),['GTW-200710'])
    def test_second_manager(self):
        q=load('manager_cross')
        self.assertEqual(len(q),13)
        self.assertTrue((q.vg_filed>q.date).all())
        self.assertTrue(np.allclose(q.vg_usd/q.vg_shares,q.vg_price,atol=1e-7))
        self.assertTrue(q.vg_near_fund.all())
        s=q.query("compared=='NEAR_FUND'")
        self.assertTrue(len(s)==12 and s.vg_price.round(2).equals(s.usd_per_share.round(2)))
        self.assertEqual(q[q.compared!='NEAR_FUND'].ticker.tolist(),['MOLX-201312'])
        c=load('clearing_quarters')
        self.assertEqual(c[c.supported].reference.tolist(),[75.78,45.14,11.02])
        self.assertTrue((c.loc[c.supported,'settlement']>c.loc[c.supported,'date']).all())
    def test_execution_coverage(self):
        q=load('coverage')
        self.assertEqual(len(q),36)
        self.assertEqual(q.held.sum(),530713)
        self.assertEqual(q.legs_review.sum(),0)
        self.assertEqual((q.targets.sum(),q.disposals.sum()),(21281,4772))
        self.assertTrue((q.targets+q.disposals==q.legs_positive+q.legs_partial+q.legs_unknown).all())
        self.assertTrue((q.held==q.held_positive+q.held_partial+q.held_unknown).all())
        x=q.query("anchor==12 and model=='SF'").iloc[0]
        self.assertEqual((x.legs_positive,x.legs_partial,x.legs_unknown),(819,3,0))
        u=load('partial_activity')
        self.assertTrue(len(u)==52 and (u.facility_total_shares>0).all())
        self.assertEqual(u.loc[u.dec_sf>0,'facility_total_shares'].tolist(),[4989826,1496140,2463653])
        z=load('clearing_activity')
        self.assertTrue((z.loc[z.dec_sf>0,'gap_bp']==0).all())
        self.assertEqual(len(z),114)
        self.assertEqual(q.legs_unknown.sum(),313)
    def test_clearing(self):
        a=load('clearing_years').groupby('type').sum(numeric_only=True)
        self.assertEqual(tuple(a.loc['NO_VENDOR_VOLUME',['requested','matched','near','over100bp']]),(47647,26349,25842,30))
        self.assertEqual(a.loc['SPY','over100bp'],6)
        f=load('clearing_flags')
        self.assertEqual(len(f),36)
        self.assertTrue((f.gap_bp.abs()>100).all() and (f.settlement>f.date).all())
        self.assertEqual(f[(f.ticker=='SPY')&(f.date=='2009-07-16')].reference.to_list(),[94.12])
        self.assertTrue(f.merge(load('groups'),on=['date','ticker']).empty)
        self.assertEqual(len(load('clearing_files')),200)
        self.assertEqual(len(pd.read_csv(HERE/'clearing_manifest.csv')),182)
    def test_benchmark_stress(self):
        s=load('benchmark_stress')
        self.assertEqual(len(s),72)
        self.assertEqual(set(s.stress),{'CLEARING_OUTLIERS','OTHER_CLOSE_BAR'})
        self.assertEqual(s.groupby(['anchor','model']).size().tolist(),[2]*36)
        self.assertTrue((s.different_signal_days==0).all())
        self.assertTrue(np.allclose(s[['change_pp','dd_change_pp']],0,atol=1e-9))
        q=load('close_stress')
        self.assertEqual(len(q),72)
        self.assertTrue(q.same_instructions.all())
    def test_trf(self):
        a=load('trf_prints')
        self.assertTrue(len(a)==17642 and a.positive_print.all())
        self.assertTrue(a.date.nunique()==len(load('trf_manifest'))==1786)
        self.assertFalse(a.duplicated(['date','ticker']).any())
        with self.assertRaises(ValueError):validate(b'html','20100104')
        lines=['Date|Symbol|ShortVolume|TotalVolume']+[f'20100104|QR{i}|1|1' for i in range(1000)]+['1000']
        self.assertEqual(len(validate(('\n'.join(lines)).encode(),'20100104')),1000)
        lines[-2]=lines[-3]
        with self.assertRaises(ValueError):validate(('\n'.join(lines)).encode(),'20100104')
if __name__=='__main__':unittest.main(verbosity=2)
