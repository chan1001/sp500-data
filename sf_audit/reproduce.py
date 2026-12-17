"""Reproduce from the archived public regression inputs. No network for core or --full.
--full also verifies the six repository mirror parts and simulates all anchor months.
--panel creates a new screened member panel through 2025 from the six parts.
--compare reads a frozen third-party archive or downloads the pinned file if absent.
"""
from pathlib import Path
from hashlib import sha256
from tempfile import TemporaryDirectory
import subprocess,sys,zipfile,argparse
ROOT=Path(__file__).resolve().parent
def restore():
    manifest=(ROOT/'inputs.sha256').read_text().splitlines()
    expected={v.split()[1]:v.split()[0] for v in manifest}
    if len(manifest)!=28 or len(expected)!=28:raise ValueError('manifest')
    with zipfile.ZipFile(ROOT/'regression.zip') as z:
        if sorted(z.namelist())!=sorted(expected):raise ValueError('archive contents')
        for n,h in expected.items():
            if Path(n).parent!=Path('checks') or (ROOT/n).resolve().parent!=ROOT/'checks':raise ValueError('unsafe member')
            if sha256(z.read(n)).hexdigest()!=h:raise ValueError(n)
        for n,h in expected.items():
            p=ROOT/n
            p.parent.mkdir(exist_ok=True)
            if p.exists():
                if sha256(p.read_bytes()).hexdigest()!=h:raise ValueError('different existing file: '+n)
            else:
                with p.open('xb') as f:f.write(z.read(n))
    print('VERIFIED',len(expected),'public inputs',flush=True)
def main():
    if not __debug__:raise RuntimeError('do not use python -O')
    a=argparse.ArgumentParser()
    a.add_argument('--full',action='store_true')
    a.add_argument('--panel',type=Path)
    a.add_argument('--compare',type=Path,help='pinned CSV path, use with --panel')
    opt=a.parse_args()
    if opt.compare and not opt.panel:a.error('--compare also needs --panel')
    restore()
    for f in ('replay','audit','clean','test_repair','verify'):
        subprocess.run([sys.executable,str(ROOT/(f+'.py'))],check=True)
    if opt.full or opt.panel:
        from rebuild_grid import mirror,rerun
        with TemporaryDirectory() as tmp:
            out=Path(tmp)
            db=out/'db'
            mirror(db)
            if opt.panel:
                from panel import build
                build(db,opt.panel)
                if opt.compare:
                    from compare import run
                    run(opt.panel,opt.compare)
            if opt.full:rerun(db,out)
if __name__=='__main__':main()
