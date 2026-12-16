import pandas as pd
z=pd.read_csv('drift_verify.csv')
rows=[]
for (rule,limit),f in z.groupby(['rule','limit']):
 for ref in [rule,'21_45'] if rule!='21_45' else [rule]:
  def indexed(a):return a.set_index(['tag','anchor']).select_dtypes('number')
  gain=indexed(f)-indexed(z[(z.rule==ref)&(z.limit==1)])
  rows.append([rule,ref,limit,*gain[['CAGR','MDD','ex0721','fee30','worst5']].mean(),(gain.CAGR>0).sum(),(gain.MDD>0).sum(),(gain.MDD<0).sum(),(gain.fee30>0).sum(),gain.loc['N'].CAGR.mean(),(gain.loc['N'].CAGR>0).sum()])
x=pd.DataFrame(rows,columns='rule ref limit ret dd omit fee worst5 wins safer worse feeWins Nret Nwins'.split());print(x.round(4).to_string(index=False));x.to_csv('drift_summary.csv',index=False)
