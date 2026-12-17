import pandas as pd,math
q=pd.read_csv('converge.csv')
print(q.iloc[:,7:].round(3).to_string())
for i in (1,2):
 print(1+math.log((100+q.ytd[i])/(100+q.ytd[0]))/math.log((100+q.ann[0])/(100+q.ann[i])))
