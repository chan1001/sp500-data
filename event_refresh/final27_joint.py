from final27 import *
def calc27(key):
 if key!='none':u[:,[idx[t] for t in key.split('|')]]=False
 clear27()
 return [[key,k,m,*met(run27(k,m))] for k in models for m in (range(1,13) if key in ['none','NVDA'] else [12])]
if __name__=='__main__':
 with Pool(4,maxtasksperchild=1) as pool:res=pool.map(calc27,['none','NVDA','NVDA|AMD|RCL','NVDA|AMD|RCL|PLTR|UAL'],chunksize=1)
 x=pd.DataFrame(sum(res,[]),columns='key model m ann dd early late'.split());print(x.groupby(['key','model']).mean().round(2));x.to_csv('final27_joint.csv',index=False)
