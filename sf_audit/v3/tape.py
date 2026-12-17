"""Check successor notional basis with independent late-session transaction observations only."""
from pathlib import Path
from zipfile import ZipFile
import hashlib,csv,sys,pandas as pd,numpy as np
schedule={'20100429':('BJS-201004','BHI'),'20111212':('GAS-201112','AGL'),'20120402':('MHS-201203','ESRX'),'20130507':('CVH-201305','AET'),'20150317':('AGN-201503','ACT')}
def run(cache,table,out):
    src=pd.read_csv(table).set_index('ticker')
    obs=[];man=[]
    def one(path,day,sym):
        name=path.name
        found=[]
        key=b'|'+sym.encode()+b'|'+day.encode()+b'|'
        with ZipFile(path) as z:
            for v in z.namelist():
                if not v.lower().endswith('.txt'):continue
                with z.open(v) as f:
                    if not f.readline().startswith(b'MarketCenter|Symbol|Date|Time|ShortType|Size|Price|LinkIndicator'):raise ValueError(name)
                    left=b''
                    while True:
                        buf=f.read(2**23)
                        if not buf:
                            if not left:break
                            buf=b'\n'
                        blob=left+buf
                        j=blob.rfind(b'\n')+1
                        left=blob[j:]
                        i=blob.find(key,0,j)
                        while i!=-1:
                            k=blob.rfind(b'\n',0,i)+1;end=blob.find(b'\n',i)
                            a=blob[k:end].split(b'|')
                            if a[1].decode()==sym and a[2].decode()==day:
                                t=a[3].decode().zfill(8)
                                if '09:30:00'<=t<'16:00:00' and int(a[5])>0 and float(a[6])>0:
                                    found.append([t,int(a[5]),float(a[6])])
                            i=blob.find(key,end+1,j)
        if found:
            man.append(['https://cdn.finra.org/equity/regsho/monthly/'+name,hashlib.file_digest(path.open('rb'),'sha256').hexdigest(),len(found)])
        return found
    for day,(label,sym) in schedule.items():
        rows=[]
        for f in sorted(cache.glob('F*sh'+day[:6]+'*.zip')):
            rows.extend(one(f,day,sym))
        if not rows:
            print('No print',label,sym,day);continue
        x=pd.DataFrame(rows,columns=['time','size','px'])
        e=x.loc[x.time>='15:45:00']
        if not len(e):e=x.loc[x.time>='15:30:00']
        g=src.loc[label]
        impl=g.indicative_stock_value/g.ratio
        last=x.loc[x.time==x.time.max()].px.median()
        obs.append([label,g.first_block,sym,impl,len(x),x.time.max(),last,10000*(last/impl-1),len(e),e.px.min(),e.px.max(),np.average(e.px,weights=e['size']) if len(e) else None,False])
    z=pd.DataFrame(obs,columns='ticker first_block observed_symbol implied_unit n_prints last_time last_second_median delta_bp late_count late_low late_high late_vwap tradable_credit'.split())
    z.to_csv(out/'successor_tape.csv',index=False,float_format='%.8f')
    pd.DataFrame(man,columns=['url','sha256','n']).to_csv(out/'tape_manifest.csv',index=False)
    print(z.to_string(index=False))
if __name__=='__main__':run(*map(Path,sys.argv[1:]))
