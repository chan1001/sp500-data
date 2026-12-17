"""Package the public-data regression inputs and hash every member of the archive.
Only fixed, explicitly allowed public data files can enter this bundle.
"""
from pathlib import Path
import base64,zipfile,hashlib,io
p=Path(__file__).resolve().parent
inputs='all_anchors.csv all_gaps.csv basket.csv bridge.csv cash.csv coverage.json denominators.csv edge_quotes.csv exceptions.csv exit_notes.csv formation.csv grid.csv grid_errors.csv grid_events.csv identities.csv mrk.csv notrade.csv prices_near_exit.csv ranks.json rates.csv recent_rank.csv sample.npz sectors.json settled_grid.csv settlements.csv spot_flags.csv vintage.json years.csv'.split()
outputs='annual.csv metrics.csv months.csv checks.csv blocked_dates.csv missing_audit.csv other_anchors.csv stale_rows.csv rank_exclusions.csv rank_review.csv rank_stability.csv volume_review.csv independent.csv independent_flags.csv panel_full.csv panel_mirror.csv delta_full.csv delta_mirror.csv total_returns.csv total_return_exceptions.csv triage.csv cross_archive.csv cross_dates.csv spy_sensitivity.csv grid_price_flags.csv held_stress.csv'.split()
def emit(name,data):
    print('CHECKSUM',name,len(data),hashlib.sha256(data).hexdigest(),hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest())
    for i in range(0,len(data),4800):print('CHUNK',name,i,base64.b64encode(data[i:i+4800]).decode())
def run():
    b=io.BytesIO();manifest=[]
    with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for n in inputs:
            d=(p/'checks'/n).read_bytes()
            manifest.append(hashlib.sha256(d).hexdigest()+'  checks/'+n)
            info=zipfile.ZipInfo('checks/'+n,(2026,12,17,0,0,0))
            z.writestr(info,d,compress_type=zipfile.ZIP_DEFLATED,compresslevel=9)
            if n in ['years.csv','vintage.json','coverage.json','settled_grid.csv','settlements.csv','grid_errors.csv']:emit('checks/'+n,d)
    emit('inputs.sha256',('\n'.join(manifest)+'\n').encode())
    for n in outputs:
        t=p/'results'/n
        if t.is_file():emit('results/'+n,t.read_bytes())
    (p/'regression.zip').write_bytes(b.getvalue())
    emit('regression.zip',b.getvalue())
if __name__=='__main__':run()
