from internal import *
src='def audit'+Path('calendar_audit.py').read_text().split('def compare')[1].split('def met')[0]
exec(src.replace('nav.append(val)',"""nav.append(val)
  if a21<=i+1<=b21:
   if i+1==a21:
    peak=val;init=dict(pos)
   if full or i+1 in [a21,b21]:
    print(tag,d[i+1],full,{names[k]:round(x/val*100,3) for k,x in pos.items()},'reserve',round(100*(bank+au)/val,4))
   if i+1==b21:
    print('contributions',{names[k]:round((pos.get(k,0)-x)*100/peak,3) for k,x in init.items()})"""))
for tag,fn in [('N',neutral),('base',basepick)]:
 switch(fn);v=audit(0,12)[0]
 assert np.max(abs(v-np.load('paths.npz')[tag+'M3']))<1e-9
