exec(open('overlays.py').read().split('rows=[];annual={}')[0])
rows=[]
for k in ['H','CN','CN80']:
 base=overlay(k,one,0,'split')[0]
 for z in ['C','N','both']:
  for horizon in [5,21]:
   for size in [.25,.5]:
    mask=np.zeros(len(D))
    for i in range(1,len(D)):
     if weight[i]>0 and weight[i-1]>0 and triggers[z][i]>triggers[z][i-1]:
      end=min(i+horizon,len(D))
      while end>i and (weight[i:end]==0).any():end=i+np.argmax(weight[i:end]==0)
      mask[i:end]=1
    w=baseW*(1-size*mask[:,None])
    reset=full|np.r_[False,np.diff(mask)!=0]
    events=np.union1d(rev,np.flatnonzero(reset))
    alt=w;w=baseW;ctrl=sim('',rrules[k],10)[0];w=alt
    l=sim('',rrules[k],10)[0]
    rows.append([k,z,horizon,size,(np.diff(mask)>0).sum(),metrics(l)[0],metrics(l)[0]-metrics(base)[0],metrics(l)[2]-metrics(base)[2],draw(l),metrics(l)[0]-metrics(ctrl)[0],metrics(ctrl)[0]-metrics(base)[0]])
a=pd.DataFrame(rows,columns='gold trigger days cut occurrences ann delta last10 dd vsctrl refresh'.split())
a.to_csv('eq_alert.csv',index=False)
print(a.query("gold=='H' or (trigger=='both' and gold=='CN')").round(5).to_string(index=False))
