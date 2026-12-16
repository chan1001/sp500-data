from internal_check import *
def review(tag):
 x=calc(tag,12);v=np.load('paths.npz')[tag+'M3']
 rows=[]
 for k,w in checks(x).items():
  active=mask(x['on'],w,10);trig=active&~np.roll(active,1)
  for group in ['all','other','pre','post']:
   sel=np.arange(start,end-10);sel=sel[x['on'][sel]]
   if k=='healthy':sel=sel[ratio[sel]>1]
   if group=='other':sel=sel[(d.year[sel]!=2021)&(d.year[sel+11]!=2021)]
   if group=='pre':sel=sel[d.year[sel+11]<2021]
   if group=='post':sel=sel[d.year[sel]>2021]
   for a in [0,1]:
    ids=sel[trig[sel] if a else ~active[sel]]
    rr=np.array([v[i+1-start:i+12-start]/v[i+1-start]-1 for i in ids])
    if len(ids):rows.append([tag,k,group,a,len(ids),sum(rr.min(1)<-.05),np.mean(rr.min(1)<-.05)*100,np.mean(rr[:,-1]>0)*100,np.mean(rr[:,-1])*100])
 return rows
if __name__=='__main__':
 z=pd.DataFrame(review('N')+review('base'),columns='tag key sample alert n losses rate up mean'.split());z.round(4).to_csv('internal_review.csv',index=False)
 print(z[(z.tag=='N')&(z.key.isin(['healthy','joint','rel']))].round(2).to_string(index=False))
