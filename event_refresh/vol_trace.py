from vol_study import *
src='def trace'+Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
exec(src.replace('nav.append(val)',"""nav.append(val)
  if (full or month[i] or str(d[i+1].date()) in ['2018-10-01','2018-10-29']) and (str(d[i].date())[:7] in ['2007-08','2007-09','2007-10','2007-11','2018-09','2018-10','2021-02','2021-11']):
   print(rule_tag,str(d[i].date()),str(d[i+1].date()),round(val,3),{names[k]:round(float(v/val),3) for k,v in pos.items()},round(au/val,3))"""))
for rule_tag in ['21_45','21_40']:
 install('N',rule_tag);overlay=q.overlay;pick=q.pick
 v=trace(0,12)[0];assert abs(v-compare(0,12)[0]).max()<1e-10
 if rule_tag=='21_45':base=v
 else:
  for yr in [2007,2018,2021]:
   for m in range(1,13):
    i=ends[(d.year[ends]==yr)&(d.month[ends]==m)][0]-start
    j=ends[ends<start+i][-1]-start
    if abs(v[i]/v[j]-base[i]/base[j])>.0001:print(yr,m,np.round(100*np.array([base[i]/base[j]-1,v[i]/v[j]-1]),3))
