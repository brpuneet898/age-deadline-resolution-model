"""Independent endpoint recheck and byte-level historical reconciliation, no execution path."""
import hashlib,json,math,subprocess,sys,platform,os
from pathlib import Path
from fractions import Fraction as F

ROOT=Path(__file__).resolve().parent
OLD='9cab32b30cae20feed08cf61dc3e921e856089de'
OLD_DIR='evidence/d1_gate_v1/20261206T094044500646Z'
ATOL=2e-9


def sha(b): return hashlib.sha256(b).hexdigest()
def git_bytes(commit,path):
    return subprocess.check_output(['git','show',f'{commit}:{path}'],cwd=ROOT)
def canonical(b): return b.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n').encode('utf-8')
def write_text(path,text): Path(path).write_bytes(canonical(text.encode('utf-8')))
def read_json(path): return json.loads(Path(path).read_bytes())
def check(ok,message):
    if not ok: raise AssertionError(message)


def independent_advantage(h,K,k,sub=0):
    # Exact rational recursion, independently expressed using action advantages.
    # V=min(P,A)=P-max(0,P-A), not the interval solver's min of two Qs.
    v=F(float(K));adv=F(0);k=F(k);sub=F(sub)
    for a,b in reversed(h):
        a,b=F(float(a)),F(float(b))
        adv=(b-a)*v-k-sub
        v=(1-a)*v-sub-max(F(0),adv)
    return adv


def audit_scores(rows):
    old=json.loads(git_bytes(OLD,OLD_DIR+'/score_records.json'))
    key=lambda r:(r['case'],r['age'],r['slack'])
    by={key(r):r for r in rows};check(len(by)==len(rows)==1120,'score count/key mismatch')
    check(set(by)=={key(r) for r in old},'historical score coverage changed')
    bad=[];active=0;fallback=0;checked=0;maxwidth=F(0);base_signs=[]
    for prev in old:
        r=by[key(prev)];check(abs(r['estimate']-prev['estimate'])<=ATOL,'archived estimate outside tolerance: '+str(key(r)));h=[tuple(float.fromhex(x) for x in pair) for pair in r['hazard_hex']]
        b=independent_advantage(h,r['K'],F(float(r['c'])))
        check((b>0)==r['base_strict_active'],'base exact disagreement: '+str(key(r)))
        check(r['base_certificate']['sign']==(b>0)-(b<0),'base sign disagreement')
        base_signs.append(dict(case=r['case'],age=r['age'],slack=r['slack'],sign=(b>0)-(b<0)))
        fallback+=r['base_certificate']['method']=='exact_rational'
        if r['status']=='terminal_no_decision':
            check(not h and r['lower'] is None and r['upper'] is None,'terminal bracket');continue
        lo,hi=F(r['lower']),F(r['upper']);l=independent_advantage(h,r['K'],lo);u=independent_advantage(h,r['K'],hi)
        check(r['lower_certificate']['sign']==(l>0)-(l<0) and r['upper_certificate']['sign']==(u>0)-(u<0),'certificate sign mismatch')
        fallback+=sum(r[f'{name}_certificate']['method']=='exact_rational' for name in ('lower','upper','estimate'))
        checked+=2
        if r['status']=='strict_active_boundary_bracket':
            active+=1;maxwidth=max(maxwidth,hi-lo)
            check(l>0 and u<=0 and 0<hi-lo<=F(1e-9),'exact endpoint failure: '+str(key(r)))
        else:
            check(lo==hi==0 and l<=0 and not r['base_strict_active'],'nonempty degenerate case')
        if prev['status']=='strict_active_boundary_bracket':
            old_hi=independent_advantage(h,r['K'],F(prev['upper']))
            old_lo=independent_advantage(h,r['K'],F(prev['lower']))
            if old_hi>0 or old_lo<=0:
                bad.append(dict(case=r['case'],age=r['age'],slack=r['slack'],old_lower=prev['lower'],old_upper=prev['upper'],
                                old_lower_sign=(old_lo>0)-(old_lo<0),old_upper_sign=(old_hi>0)-(old_hi<0),
                                old_upper_exact=str(old_hi),new_lower=r['lower'],new_upper=r['upper'],new_lower_sign=(l>0)-(l<0),new_upper_sign=(u>0)-(u<0)))
    old_upper_count=sum(x['old_upper_sign']>0 for x in bad)
    return dict(records=len(rows),strict_brackets=active,exact_endpoint_checks=checked,exact_base_checks=len(rows),
                new_endpoint_failures=0,max_exact_width=float(maxwidth),recorded_certificate_fallbacks=fallback,
                historical_reported_false_passive_uppers=24,historical_recomputed_false_passive_uppers=old_upper_count,
                historical_count_matches=(old_upper_count==24),historical_invalid_endpoints=bad,
                historical_limit='v1.0.0 did not record evaluated hazard hex; replay uses current evaluated binary64 hazards; 24 identities may differ by libm. Independent reviewer original IDs required for exact identity reconciliation.',base_signs=base_signs)


def historical_reconciliation():
    m=json.loads(git_bytes(OLD,'evidence/d1_gate_v1/verification_manifest.json'))
    rows=[]
    for kind,commit,hashes in [('source',m['git_commit'],m['source_sha256']),('historical',OLD,m['historical_sha256']),('output',OLD,m['output_sha256'])]:
        for path,expected in hashes.items():
            raw=git_bytes(commit,path);lf=canonical(raw);crlf=lf.replace(b'\n',b'\r\n')
            candidates={'git_blob':sha(raw),'utf8_lf':sha(lf),'utf8_crlf':sha(crlf)}
            matches=[k for k,v in candidates.items() if v==expected]
            rows.append(dict(kind=kind,commit=commit,path=path,reported_sha256=expected,**candidates,matches=matches))
    return dict(reference_commit=OLD,reference_manifest='evidence/d1_gate_v1/verification_manifest.json',
                records=rows,unreconciled=[r for r in rows if not r['matches']],
                convention='New text UTF-8 without BOM, LF; SHA-256 over actual bytes. Historical original hashes retained; CRLF reconstruction is reconciliation, not a new historical execution.')


def audit_counterexamples(historical,new_joint):
    previous=json.loads(git_bytes(OLD,OLD_DIR+'/joint_comparators.json'))
    previous_legacy=json.loads(git_bytes(OLD,OLD_DIR+'/evidence/corrections_verification.json'))
    old_map={r['case']:r for r in previous};new_map={r['case']:r for r in new_joint}
    check(set(old_map)==set(new_map),'joint case coverage changed')
    legacy={r['case']:r for r in historical['joint']['cases']}
    lost=[];records=[]
    for r in previous:
        n=new_map[r['case']]
        check(abs(n['exact']-r['exact'])<1e-10,'historical joint optimum changed')
        if r['priority_gap']>1e-8 or r['comparators_beating_priority']:
            record=dict(case=r['case'],previous_gap=r['priority_gap'],new_gap=n['priority_gap'],
                        previous_comparators=r['comparators_beating_priority'],new_comparators=n['comparators_beating_priority'])
            records.append(record)
            if (r['priority_gap']>1e-8 and n['priority_gap']<=1e-8) or not set(r['comparators_beating_priority'])<=set(n['comparators_beating_priority']):lost.append(record)
    legacy_records=[]
    for r in previous_legacy['joint']['counterexamples']:
        n=legacy[r['case']];record=dict(case=r['case'],old_gap=r['critical_cost_gap'],new_gap=n['critical_cost_gap'])
        legacy_records.append(record)
        if n['critical_cost_gap']<=1e-8:lost.append(record)
    for p,n in zip(previous_legacy['unrestricted'],historical['unrestricted']):
        check(p['k']==n['k'] and p['action']==n['action'] and abs(p['V_0_3']-n['V_0_3'])<1e-10,'negative charge example changed')
    check(len(historical['unrestricted'])==len(previous_legacy['unrestricted'])==7,'negative charge coverage changed')
    urgent=new_map['two_job_urgent'];check(abs(urgent['exact']-59)<1e-10 and abs(urgent['policy_costs']['critical_cost_heuristic']-66.5)<1e-10,'urgent example changed')
    return dict(prior_gate_counterexamples=records,prior_legacy_counterexamples=legacy_records,
                unrestricted_negative_charge=historical['unrestricted'],lost_counterexamples=lost,urgent_example=urgent)


def compare(left,right):
    """Compare numeric outputs of two real clean source checkouts, not runtime or hash equality."""
    a,b=map(read_json,(left,right));check(a['git_commit']==b['git_commit'],'different source commit')
    for path,m in ((left,a),(right,b)):
        folder=Path(path).parent;clean=read_json(folder/'clean_checkout.json')
        check(clean['source_commit']==m['git_commit'] and clean['before_status']=='' and clean['detached_head'] and clean['verification_manifest_sha256']==sha(Path(path).read_bytes()),'clean checkout provenance mismatch')
        check(clean['plan_sha256']==sha((folder/'frozen_plan.json').read_bytes()),'frozen plan hash mismatch')
        for rel,expected in m['output_sha256'].items():
            suffix=Path(rel).relative_to(Path(m['run_directory']).parent)
            check(sha((folder/suffix).read_bytes())==expected,'evidence hash mismatch '+rel)
    check(read_json(Path(left).parent/'clean_checkout.json')['plan_sha256']==read_json(Path(right).parent/'clean_checkout.json')['plan_sha256'],'plan bytes differ')
    check(a['source_sha256']==b['source_sha256'],'different source hashes')
    check(a['status'].startswith('PASS:') and b['status'].startswith('PASS:'),'nonpassing run')
    check(a['platform']!=b['platform'],'need distinct platforms')
    for k in ('tests','single_job_comparisons','joint_oracle_comparisons','score_records','score_status_counts'):
        check(a[k]==b[k],f'count mismatch {k}')
    maxdiff={};differences=[]
    def walk(x,y,path):
        if isinstance(x,bool) or isinstance(y,bool):
            if x!=y: differences.append(path)
        elif isinstance(x,(int,float)) and isinstance(y,(int,float)):
            d=abs(x-y);family=path.split('.')[0];maxdiff[family]=max(maxdiff.get(family,0.),d)
            if d>ATOL: differences.append(path)
        elif isinstance(x,dict) and isinstance(y,dict):
            if set(x)!=set(y): differences.append(path+'.keys')
            for k in sorted(set(x)&set(y)): walk(x[k],y[k],path+'.'+k)
        elif isinstance(x,list) and isinstance(y,list):
            if len(x)!=len(y): differences.append(path+'.length')
            for i,(v,w) in enumerate(zip(x,y)):walk(v,w,path+f'[{i}]')
        elif x!=y: differences.append(path)
    def artifact(manifest_path,m,name):
        root=Path(manifest_path).parent
        return read_json(root/Path(m['run_directory']).name/name)
    def score_projection(r):
        return {k:r[k] for k in ('case','age','slack','c','K','status','base_strict_active','base_q0','base_q1','base_residual','lower','upper','estimate','score')}
    for name,project in [('score_records.json',lambda rs:[score_projection(r) for r in rs]),('joint_comparators.json',lambda rs:rs)]:
        walk(project(artifact(left,a,name)),project(artifact(right,b,name)),name)
    sx=artifact(left,a,'evidence/verification.json');sy=artifact(right,b,'evidence/verification.json')
    check(len(sx['case_records'])==len(sy['case_records'])==576,'missing individual single-job records')
    walk(sx['case_records'],sy['case_records'],'single_job_cases')
    for k in ('single_job_max_error','joint_max_error','max_bracket_width','max_abs_boundary_residual'):
        walk(a[k],b[k],k)
    for name in ('endpoint_recheck.json',):
        x,y=artifact(left,a,name),artifact(right,b,name)
        walk(x['base_signs'],y['base_signs'],'exact_base_signs')
        check(x['new_endpoint_failures']==y['new_endpoint_failures']==0,'endpoint failure')
    return dict(status='PASS' if not differences else 'FAIL',source_commit=a['git_commit'],platforms=[a['platform'],b['platform']],
                absolute_tolerance=ATOL,max_absolute_differences=maxdiff,differences=differences,
                note='No bitwise equality claim; historical old-endpoint replay counts and certificate methods may differ.')

def clean_run():
    # Only plan/verify are invoked, in a detached clean source checkout.
    def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()
    before=git('status','--porcelain','--untracked-files=all');check(before=='','checkout is not clean')
    detached=subprocess.run(['git','symbolic-ref','-q','HEAD'],cwd=ROOT,stdout=subprocess.DEVNULL).returncode==1
    branch = git('rev-parse', '--abbrev-ref', 'HEAD')
    check(detached or branch == 'main',
        'use a clean main branch or detached source checkout')
    check(git('rev-parse','--is-shallow-repository')=='false','full Git history required')
    source=git('rev-parse','HEAD');evid=ROOT/'evidence/d1_gate_v1_0_1';plan=ROOT/'results/d1_gate_v1_0_1/plan.json'
    check(not evid.exists() and not plan.exists(),'source checkout already contains v1.0.1 generated evidence')
    commands=[[sys.executable,str(ROOT/'d1_gate.py'),c] for c in ('plan','verify')]
    for command in commands: subprocess.run(command,cwd=ROOT,check=True,env=dict(os.environ,PYTHONUTF8='1',PYTHONOPTIMIZE='0'))
    manifest=evid/'verification_manifest.json';m=read_json(manifest);p=read_json(plan)
    check(m['git_commit']==p['git_commit']==source,'source mismatch')
    check(m['status'].startswith('PASS:'),'verification failed')
    check(not (ROOT/'results/d1_gate_v1_0_1/approved_pilot').exists(),'unexpected pilot output')
    (evid/'frozen_plan.json').write_bytes(plan.read_bytes())
    result=dict(source_commit=source,before_status=before,detached_head=detached,branch=branch,platform=platform.platform(),python=sys.version,
                commands=commands,plan_sha256=sha(plan.read_bytes()),verification_manifest_sha256=sha(manifest.read_bytes()),
                after_status=git('status','--porcelain','--untracked-files=all'),scope='plan and bounded verification only; no pilot executed')
    write_text(evid/'clean_checkout.json',json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))

if __name__=='__main__':
    if sys.argv[1:]==['clean-run']:
        clean_run();sys.exit(0)
    if len(sys.argv)!=4: raise SystemExit('usage: python repair_evidence.py MANIFEST_A MANIFEST_B OUTPUT.json')
    r=compare(sys.argv[1],sys.argv[2]);write_text(sys.argv[3],json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2));sys.exit(r['status']!='PASS')
