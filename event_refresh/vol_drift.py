from vol_study import *
src='def drift'+Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
exec(src.replace('full=ann or tgt!=old','full=ann or tgt!=old or (month[i] and bool(tgt) and (limit==0 or any(pos.get(k,0)/nav[-1]-z>limit for k,z in tgt.items())))'))
def run(spec):
 global pick,overlay,limit
 tag,m=spec;rows=[]
 for rule in ['21_45','21_40']:
  install(tag,rule);overlay=q.overlay;pick=q.pick
  for limit in [1,0,.025,.05,.10]:
   v,t,tr,*_=drift(0,m)
   if limit==1:assert max(abs(v-compare(0,m)[0]))<1e-9
   a=pd.Series(v,index=d[start:]).resample('YE').last().pct_change().dropna()
   ex=(1+a[~a.index.year.isin([2007,2021])]).prod()**(1/18)-1
   ret18=v[d.get_loc('2018-10-29')-start]/v[d.get_loc('2018-10-01')-start]-1
   rows.append([tag,m,rule,limit,*stats(v),ex*100,t/20,tr,100*ret18])
 return rows
if __name__=='__main__':
 with Pool(6) as w:r=w.map(run,[(tag,m) for m in range(12,0,-1) for tag in ['N','base']])
 z=pd.DataFrame(sum(r,[]),columns='tag anchor rule limit CAGR MDD early late ex2 worst worst5 ex0721 turn resets oct18'.split())
 z.round(5).to_csv('vol_drift.csv',index=False);print(z[(z.anchor==12)&(z.tag=='N')].round(2).to_string(index=False))
