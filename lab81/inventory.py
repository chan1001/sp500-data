"""SLX81 immutable branch-tip evidence inventory. Metadata only; no return replay."""
import csv,gzip,io,json,re,subprocess,collections
from pathlib import Path
O=Path('lab81/results');O.mkdir(parents=True,exist_ok=True)
def git(*args):return subprocess.check_output(['git',*args])
prefix='refs/remotes/origin/research/pqm-signal-lab-'
refs={}
for l in git('for-each-ref','--format=%(refname) %(objectname)',prefix.removesuffix('-')).decode().splitlines():
    ref,sha=l.split()
    if ref.startswith(prefix):refs[ref.removeprefix('refs/remotes/origin/')]=sha
# for-each-ref prefix matching is component based, not glob; use explicit namespace
if not refs:
    for l in git('for-each-ref','--format=%(refname) %(objectname)','refs/remotes/origin/research').decode().splitlines():
        ref,sha=l.split()
        if ref.startswith(prefix):refs[ref.removeprefix('refs/remotes/origin/')]=sha
assert len(refs)>=50, len(refs)
head=git('rev-parse','HEAD').decode().strip()
assert head in refs.values(), 'current research tip missing'
entries={}
for ref,sha in sorted(refs.items()):
    for row in git('ls-tree','-rlz',sha).split(b'\0'):
        if not row:continue
        meta,p=row.split(b'\t',1);mode,typ,blob,size=meta.decode().split()
        if typ!='blob':continue
        path=p.decode('utf-8','surrogateescape');key=(path,blob)
        if key not in entries:entries[key]=dict(path=path,blob=blob,size=int(size),branches=[])
        entries[key]['branches'].append(ref)
DIM=set('model arm base strategy variant factor equity gold reserve risk method portfolio signal mode tier scenario path bp recovery cost fraction weight alpha_weight stock_scale core cap guard period name type family budget allocation control selector sleeve benchmark'.split())
MET=set('cagr mdd vol sharpe sharpe_zero calmar terminal annual_log annual_mean mean wins mean_delta mean_excess annual_return return_2022 cost30 p holm metrics periods paired bootstrap drop2 no2 full'.split())
PAT=re.compile(r'momentum|residual|cash.?flow|cash.?margin|cash.?assets|profit|quality|valuation|asset.?growth|issuance|reversal|skip.?month|gold|reserve|treasury|credit|insider|13[fdg]|activis|volume|low.?max|breadth|volatility|vix|rsi|ma150|ma200|industry|sector|stagger|carry|turnover|drawdown|risk.?parity|minimum.?variance|weight|allocat',re.I)
def kind(p):
    if p.startswith('lab81/'):return 'current_audit'
    if p.endswith('nav.csv.gz'):return 'nav_header'
    if (p.startswith('evidence/sl') and p.endswith('.json')) or (re.match(r'lab\d+[a-z]?/',p) and p.endswith('.json') and ('/results/' in p or re.search(r'/(result|summary|decision|audit|diagnostic|regional|paired|inventory)s?\.json$',p))):
        return 'structured_json'
    if re.match(r'lab\d+[a-z]?/',p) and re.search(r'/(metrics|pairs|annual_log|attribution|accounting|coverage|arms|archive|identity_summary|exposure|decisions|summary)\.csv$',p):return 'structured_csv'
    if p.startswith(('lab','tools/','evidence/','.github/workflows/')) and p.endswith(('.py','.mjs','.js','.sh','.md','.yml','.yaml')) or p=='HANDOFF_CHAT.md':return 'code_doc'
    return 'raw_other'
def dump(name,rows):
    with gzip.GzipFile(filename=str(O/name),mode='wb',mtime=0) as f:
        for r in rows:f.write((json.dumps(r,ensure_ascii=True,separators=(',',':'),allow_nan=False)+'\n').encode())
def scalar(v):
    return v if isinstance(v,(str,int,float,bool)) and len(str(v))<=150 else None
def dims(row):
    return {k:scalar(v) for k,v in row.items() if k in DIM and scalar(v) is not None}
def config_groups(x):
    groups=[]
    def visit(v,p,depth):
        if depth>14:return
        if isinstance(v,list):
            if not v:return
            if all(isinstance(q,dict) for q in v):
                hit=[q for q in v if set(q)&MET and dims(q)]
                if hit:
                    seen={}
                    for q in hit:
                        d=dims(q);k=json.dumps(d,sort_keys=True,allow_nan=False)
                        seen[k]=seen.get(k,0)+1
                    groups.append(dict(location=p,rows=len(v),metric_rows=len(hit),configs=[dict(dimensions=json.loads(k),rows=n) for k,n in sorted(seen.items())]))
                # Nested result wrapper lists: visit only small lists; do not walk raw observations.
                elif len(v)<=200:
                    for i,q in enumerate(v):
                        if any(isinstance(a,(dict,list)) for a in q.values()):visit(q,p+'/'+str(i),depth+1)
            return
        if isinstance(v,dict):
            for k,q in v.items():
                if isinstance(q,(list,dict)):visit(q,p+'/'+str(k),depth+1)
    visit(x,'',0);return groups
def safe_json(b):
    # No NaN allowed in archive output; keep malformed evidence explicitly queued.
    return json.loads(b,parse_constant=lambda v:None)
summary=collections.Counter();artifact=[];configs=[];code=[];gaps=[]
for (p,blob),e in sorted(entries.items()):
    k=kind(p);e['kind']=k;summary[k]+=1
    if k in ('raw_other','current_audit'):continue
    a=dict(path=p,blob=blob,kind=k,branches=e['branches'],size=e['size'])
    try:
        if k=='nav_header':
            # Read only the header, not historical returns. Git blob identity supplies provenance.
            proc=subprocess.Popen(['git','cat-file','blob',blob],stdout=subprocess.PIPE)
            try:
                with gzip.GzipFile(fileobj=proc.stdout) as gz:line=gz.readline(2_000_000)
                fields=next(csv.reader([line.decode().rstrip('\r\n')]))
                assert len(fields)>1 and len(set(fields[1:]))==len(fields)-1
                a.update(columns=len(fields)-1,header=fields[0],labels=fields[1:],status='HEADER_INDEXED')
            finally:
                proc.stdout.close()
                proc.terminate();proc.wait()
        elif e['size']>16_000_000:
            a.update(status='LARGE_REVIEW_REQUIRED')
        else:
            raw=git('cat-file','blob',blob)
            if k=='structured_json':
                x=safe_json(raw);g=config_groups(x)
                # Named metric maps in modern summaries use keys rather than row dimensions.
                if isinstance(x,dict) and isinstance(x.get('metrics'),dict):
                    labels=[str(n) for n,v in x['metrics'].items() if isinstance(v,dict) and set(v)&MET]
                    if labels:g.append(dict(location='/metrics',rows=len(labels),metric_rows=len(labels),configs=[dict(dimensions={'model':n},rows=1) for n in labels]))
                a.update(status='STRUCTURE_INDEXED' if g else 'UNMAPPED_JSON',groups=len(g),metric_rows=sum(t['metric_rows'] for t in g))
                if g:configs.append(dict(path=p,blob=blob,groups=g))
            elif k=='structured_csv':
                rd=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))
                header=rd.fieldnames or [];ds=[c for c in header if c in DIM];counts=collections.Counter();n=0
                for row in rd:
                    n+=1
                    if ds:counts[json.dumps({c:row[c] for c in ds if row.get(c) not in ('',None)},sort_keys=True)]+=1
                a.update(status='STRUCTURE_INDEXED' if ds else 'UNMAPPED_CSV',rows=n,columns=header)
                if ds:configs.append(dict(path=p,blob=blob,groups=[dict(location='csv',rows=n,metric_rows=n,configs=[dict(dimensions=json.loads(t),rows=n) for t,n in sorted(counts.items())])]))
            else:
                s=raw.decode('utf-8',errors='replace')
                matches=[]
                for i,line in enumerate(s.splitlines(),1):
                    if PAT.search(line):matches.append(i)
                a.update(status='CODE_DOC_INDEXED',lines=len(s.splitlines()),keyword_hits=len(matches))
                code.append(dict(path=p,blob=blob,lines=matches))
        if a['status'] in ('UNMAPPED_JSON','UNMAPPED_CSV','LARGE_REVIEW_REQUIRED'):gaps.append(a.copy())
    except Exception as ex:
        a.update(status='PARSE_REVIEW_REQUIRED',error=type(ex).__name__+': '+str(ex)[:200]);gaps.append(a.copy())
    artifact.append(a)
    summary[a['status']]+=1
# Every file/version is catalogued, even when not read.
dump('manifest.jsonl.gz',entries.values());dump('artifacts.jsonl.gz',artifact);dump('configs.jsonl.gz',configs);dump('code_index.jsonl.gz',code);dump('review_queue.jsonl.gz',gaps)
latest=next(k for k,v in refs.items() if k.startswith('research/pqm-signal-lab-slx81-') and v==head)
other=[e for e in artifact if latest not in e['branches']]
# Label-bearing evidence present exclusively off current lineage is important, not necessarily valid.
orphan=[dict(path=e['path'],blob=e['blob'],branches=e['branches'],status=e['status']) for e in other if e['kind'] in ('structured_json','structured_csv','nav_header') and e['status'] in ('STRUCTURE_INDEXED','HEADER_INDEXED')]
out=dict(status='MECHANICAL_INVENTORY_NOT_SEMANTICALLY_COMPLETE',head=head,branch_count=len(refs),branches=refs,latest=latest,unique_path_blob_versions=len(entries),unique_paths=len({p for p,_ in entries}),unique_blobs=len({b for _,b in entries}),counts=dict(summary),structured_config_artifacts=len(configs),config_rows=sum(len(g['configs']) for e in configs for g in e['groups']),review_queue=len(gaps),off_head_artifacts=len(other),off_head_result_versions=len(orphan),off_head_result_paths=sorted(set(e['path'] for e in orphan)),limitations=['Branch tips only, not all deleted branches or past commit versions; historical versions not retained on any tip may remain missing.','Configurations include repeated controls, diagnostics, scenarios, source versions; not unique hypotheses or factors.','Code/docs keyword locations are indexing, not semantic review. Raw data catalogued without reading. NAV header not full NAV verification.','All structured/code evidence requires semantic reconciliation before final candidate registry. Unmapped files are review queue, not rejected.'])
(O/'summary.json').write_text(json.dumps(out,indent=2,allow_nan=False)+'\n')
dump('off_head_results.jsonl.gz',orphan)
print(json.dumps({k:v for k,v in out.items() if k not in ('branches','off_head_result_paths')},indent=2))
