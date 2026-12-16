from quarter import *
exec('def setup'+code.replace('choose(tag,a)','selectq(tag,a)').replace("ordered(a,ranks(a)[0],'M_6_1')","rankq(a,tag)").replace('w=fn(sel)[mode];','w=fn(sel)[mode];w=dict.fromkeys(w,6/len(w));'))
def local(job):
 m,k,r=job;run=setup(('',k,'21_40',0,r,0,''),m);return [m,k,r,*met(run()[0])[:2],met(run(fee=.003)[0])[0]]
if __name__=='__main__':
 jobs=[(m,k,r) for m in range(1,13) for k in ['raw','N'] for r in [0,1]]
 with Pool(4) as pool:results=pool.map(local,jobs)
 z=pd.DataFrame(results,columns='anchor tag refresh ann dd high'.split())
 z.to_csv('quarter_equal.csv',index=False)
 t=z.merge(pd.read_csv('quarter.csv'),on=['anchor','tag','refresh'])
 print(t[t.anchor==12].to_string(index=False))
 print(t.assign(delta=t.ann_x-t.ann_y,draw=t.dd_x-t.dd_y,win=t.ann_x>t.ann_y).groupby(['tag','refresh'])[['delta','draw','win']].mean())
