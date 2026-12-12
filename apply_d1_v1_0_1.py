"""Local, fail-closed patch installer. Run from the clean repository root.
No GitHub writes, approval record, pilot, simulation or verification execution.
The four companion files must be beside this installer.
"""
from pathlib import Path
import subprocess,sys,hashlib,json

ROOT=Path.cwd();HERE=Path(__file__).resolve().parent
BASE='9cab32b30cae20feed08cf61dc3e921e856089de'
PINS={
 'm0.py':'bb9d1b65a32478ce290d0cdd2c35d4d5915106c2',
 'd1_gate_policies.py':'50ae47736d1c3ebaf8079e97a27002b0f4d82a83',
 'd1_gate.py':'49c341d0bdbf68cc4c4deef582e63c42a979e2ed',
 'policies.py':'2f3532d14c66c486fc10c2c0bc37193f0ed78583',
 'verify_corrections.py':'3d3b66708282dd23a5df4110327e07a9c16852df',
 'verify.py':'07ed8aa3634982fca760f3a18bd3739e68b67f0e',
 'configs/d1_gate_v1.json':'ed3369d5e8460fc279894197b33cf3b9013929dd',
 'README.md':'2b284be7687739a22ea738bc58f8bd7d1cf3b042',
}

def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT).decode('utf-8').strip()
def read(p): return p.read_text(encoding='utf-8')
def fail(msg): raise SystemExit('NOT APPLIED: '+msg)
def one(s,old,new):
    if s.count(old)!=1: fail('expected exactly one source anchor: '+repr(old[:100]))
    return s.replace(old,new,1)
def between(s,start,end,new):
    if s.count(start)!=1 or s.count(end)!=1: fail('ambiguous source section: '+start)
    i=s.index(start);j=s.index(end,i)
    return s[:i]+new+s[j:]
def write(p,s):
    p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(s.replace('\r\n','\n').replace('\r','\n').encode('utf-8'))

def main():
    if Path(git('rev-parse','--show-toplevel')).resolve()!=ROOT.resolve(): fail('run from repository root')
    if git('status','--porcelain'): fail('working tree must be clean; download files outside repo')
    if git('rev-parse','HEAD')!=BASE: fail('HEAD must match reviewed '+BASE+'; do not force-apply to other revisions')
    for p,sha in PINS.items():
        if git('rev-parse',f'HEAD:{p}')!=sha: fail('unexpected base blob: '+p)
    # Full history needed for byte reconciliation.
    for commit in (BASE,'3e26efeec19a209e77f40ea6327000481da618cd'):
        git('cat-file','-t',commit)
    new_files={'certified_bellman.py':'certified_bellman.py','repair_evidence.py':'repair_evidence.py',
               'tests/test_certified_repair.py':'test_certified_repair.py','D1_REPAIR_V1_0_1.md':'D1_REPAIR_V1_0_1.md'}
    for p,src in new_files.items():
        if (ROOT/p).exists() or not (HERE/src).is_file(): fail('missing companion or destination exists: '+p)
    if (ROOT/'.gitattributes').exists(): fail('unexpected existing .gitattributes')
    data={p:read(ROOT/p) for p in PINS}
    s=data['m0.py'];s=one(s,'from typing import Callable','from typing import Callable\nfrom certified_bellman import base_certificate, boundary')
    s=between(s,'    def solve(self,age,slack,','    def evaluate_sequence(','''    def solve(self,age,slack,*,charge=0.,passive_subsidy=0.):
        integer(age,'age'); integer(slack,'slack')
        charge,sub=self._params(charge,passive_subsidy)
        cert=base_certificate(self,age,slack,charge,sub)
        action=int(cert['sign']>0)
        return (cert['q1'] if action else cert['q0'],action)

    def action_values(self,age,slack,*,charge=0.,passive_subsidy=0.):
        """Approximate Q values for reporting; use solve/certificate for decisions."""
        integer(age,'age');integer(slack,'slack')
        charge,sub=self._params(charge,passive_subsidy)
        cert=base_certificate(self,age,slack,charge,sub)
        return cert['q0'],cert['q1']

''')
    s=between(s,'    def critical_cost(', 'def illustrative_model():','''    def critical_cost(self,age,slack,*,tol=1e-9):
        """Approximate restricted strict-active boundary; not a Whittle index."""
        integer(age,'age');integer(slack,'slack')
        return boundary(self,age,slack,tol)['estimate']

''')
    data['m0.py']=s
    s=data['d1_gate_policies.py'];s=one(s,'from math import prod, ulp, isfinite','from math import prod, isfinite\nfrom certified_bellman import boundary, base_certificate, certify, inputs, F')
    s=between(s,'def effective_q(', '@lru_cache(maxsize=100000)\ndef passive_failure', '''def effective_q(model, age, slack, k):
    """Approximate Q values at a direct binary64 effective cost."""
    if slack < 1 or not isfinite(k) or k < 0:
        raise ValueError('positive slack and finite nonnegative effective cost required')
    r=certify(inputs(model,age,slack),model.K,model.c,effective=k)
    return r['q0'],r['q1']


@lru_cache(maxsize=100000)
def score_record(model, age, slack):
    if type(age) is not int or type(slack) is not int or slack < 0 or age < 0:
        raise ValueError('nonnegative integer state required')
    return boundary(model,age,slack,TOL)


''')
    s=one(s,"    p0,p1=model.hazards(age)\n    if name=='myopic_one_period': return (p1-p0)*model.K-model.c\n    if name=='one_shot_then_passive': return (p1-p0)*model.K*passive_failure(model,age+1,slack-1)-model.c\n    if name=='optimal_continuation_advantage':\n        q0,q1=model.action_values(age,slack)\n        return q0-q1", "    if name in BENEFIT_POLICIES: return benefit(model,age,slack,name)[0]")
    s=one(s,'SCORE_POLICIES =', '''BENEFIT_POLICIES=('myopic_one_period','one_shot_then_passive','optimal_continuation_advantage')

@lru_cache(maxsize=200000)
def benefit(model,age,slack,name):
    if slack<=0: return 0.,0
    if name=='optimal_continuation_advantage':
        r=base_certificate(model,age,slack)
        return r['residual'],r['sign']
    p0,p1=model.hazards(age)
    value=(F(p1)-F(p0))*F(model.K)
    if name=='one_shot_then_passive':
        for a in range(age+1,age+slack): value*=1-F(model.hazards(a)[0])
    value-=F(model.c)
    return float(value),(value>0)-(value<0)


SCORE_POLICIES =''')
    s=one(s,"        return tuple(sorted((i for i in elig if scores[i]>0),key=lambda i:(-scores[i],i)))[:problem.capacity]",'''        def admit(i):
            j=problem.jobs[i];m=j.model;a=j.age+t;l=j.slack-t
            if name==PRIORITY: return score_record(m,a,l)['base_strict_active']
            if name in BENEFIT_POLICIES: return benefit(m,a,l,name)[1]>0
            return scores[i]>0
        return tuple(sorted((i for i in elig if admit(i)),key=lambda i:(-scores[i],i)))[:problem.capacity]''')
    s=one(s,'score_record.cache_clear();passive_failure.cache_clear();numeric_score.cache_clear()', 'score_record.cache_clear();passive_failure.cache_clear();numeric_score.cache_clear();boundary.cache_clear();benefit.cache_clear()')
    data['d1_gate_policies.py']=s
    s=data['policies.py'];s=one(s,'from math import ulp','from certified_bellman import boundary, base_certificate')
    s=between(s,'@lru_cache(maxsize=100000)\ndef critical_excess','def build_policy(','''@lru_cache(maxsize=100000)
def critical_excess(model, age, slack):
    """Historical comparator: same net-boundary heuristic, certified base admission."""
    return boundary(model,age,slack)['score']


''')
    s=one(s,"if name=='myopic_benefit':return (p1-p0)*m.solve(a+1,l-1)[0]-m.c", "if name=='myopic_benefit':return base_certificate(m,a,l)['residual']")
    s=one(s,'        return tuple(i for i in ranked if scores[i]>0)[:problem.capacity]', '''        def admit(i):
            j=problem.jobs[i]
            if name in ('critical_cost','myopic_benefit'):
                return base_certificate(j.model,j.age+t,j.slack-t)['sign']>0
            return scores[i]>0
        return tuple(i for i in ranked if admit(i))[:problem.capacity]''')
    data['policies.py']=s
    s=data['verify_corrections.py'];s=one(s,'from math import prod','from math import prod\nfrom fractions import Fraction as F\nfrom repair_evidence import independent_advantage, write_text')
    s=one(s,'        assert selected==(() if c>=10 else (0,))', '''        # Under exact binary64 inputs .2-.1 is slightly greater than decimal .1.
        # At c=10 the genuine positive advantage is 5/9007199254740992.
        advantage=independent_advantage((m.hazards(0),),m.K,F(float(c)))
        assert selected==((0,) if advantage>0 else ())''')
    s=one(s,'                assert act==int(q1<q0)', '''                exact=independent_advantage(tuple(m.hazards(a+t) for t in range(l)),m.K,F(float(m.c))+F(float(charge)))
                assert act==int(exact>0)
                # Rounded Q values are diagnostic only; retain the original check
                # when their separation is numerically material.
                if abs(q0-q1)>TOL: assert act==int(q1<q0)''')
    s=one(s,"    Path('evidence/corrections_verification.json').write_text(json.dumps(result,indent=2),encoding='utf8')", "    write_text(Path('evidence/corrections_verification.json'),json.dumps(result,indent=2)+'\\n')")
    data['verify_corrections.py']=s
    s=data['verify.py'];s=one(s,'from pathlib import Path','from pathlib import Path\nfrom repair_evidence import write_text')
    s=one(s,"    Path('evidence/verification.json').write_text(json.dumps(out,indent=2))", "    write_text(Path('evidence/verification.json'),json.dumps(out,indent=2)+'\\n')")
    s=one(s,'maxerr=0.;count=0;worst=None','maxerr=0.;count=0;worst=None;case_records=[]')
    s=one(s,'err=abs(dp-enum);count+=1','err=abs(dp-enum);count+=1\n            case_records.append(dict(model=m_id,age=a,slack=l,k=k,dp=dp,enumeration=enum,absolute_error=err))')
    s=one(s,"out={'cases':count,","out={'cases':count,'case_records':case_records,")
    s=one(s,'print(json.dumps(out,indent=2))',"print(json.dumps({k:v for k,v in out.items() if k!='case_records'},indent=2))")
    data['verify.py']=s
    s=data['d1_gate.py'];s=one(s,'from pathlib import Path','from pathlib import Path\nfrom repair_evidence import audit_scores, audit_counterexamples, historical_reconciliation, canonical, sha, write_text')
    s=one(s,"PLAN=ROOT/'results/d1_gate_v1/plan.json'", "PLAN=ROOT/'results/d1_gate_v1_0_1/plan.json'")
    s=one(s,"EVID=ROOT/'evidence/d1_gate_v1'", "EVID=ROOT/'evidence/d1_gate_v1_0_1'")
    s=one(s,"RESULT=ROOT/'results/d1_gate_v1'", "RESULT=ROOT/'results/d1_gate_v1_0_1'")
    s=one(s,"'tests/test_gate_repair.py','README.md','simulation.py','run_corrections.py','run_all.ps1','approval.template.json')", "'tests/test_gate_repair.py','README.md','simulation.py','run_corrections.py','run_all.ps1','approval.template.json',\n           'certified_bellman.py','repair_evidence.py','tests/test_certified_repair.py','D1_REPAIR_V1_0_1.md','.gitattributes')")
    s=one(s,"tmp.write_text(json.dumps(data,indent=2,allow_nan=False)+'\\n',encoding='utf8')", "write_text(tmp,json.dumps(data,indent=2,allow_nan=False)+'\\n')")
    s=one(s,"'source_sha256':{p:digest(ROOT/p) for p in files}", "'source_sha256':{p:sha(canonical((ROOT/p).read_bytes())) for p in files}")
    s=one(s,"'version':'d1-gate-repair-v1.0.0'", "'version':'d1-gate-repair-v1.0.1'")
    s=one(s,"'FCFS cohort-order proxy and all proposed factor definitions require PI confirmation.'", "'PI accepted restricted design and comparator interpretations; no execution authorization.'")
    s=one(s,"require(abs(record['estimate']-old)<=2e-9,'legacy numerical boundary mismatch')", "require(abs(record['estimate']-old)<=2e-9,'M0 boundary API inconsistency')")
    s=one(s,"rows.append(dict(case=label,legacy_estimate=old,**record))", "rows.append(dict(case=label,m0_boundary_estimate=old,**record))")
    s=one(s,"(run_dir/name).write_text(proc.stdout,encoding='utf8')", "write_text(run_dir/name,proc.stdout)")
    s=one(s,"require(test_count>25,'new tests not discovered')", "require(test_count>=43,'original 35 plus eight targeted tests required')")
    s=one(s,"scores=score_audit(c,p['pilot_cells']);save(run_dir/'score_records.json',scores)", '''scores=score_audit(c,p['pilot_cells']);save(run_dir/'score_records.json',scores)
        endpoint=audit_scores(scores);save(run_dir/'endpoint_recheck.json',endpoint)
        reconciliation=historical_reconciliation();save(run_dir/'historical_byte_reconciliation.json',reconciliation)
        require(not reconciliation['unreconciled'],'historical hashes not fully reconciled; inspect reconciliation evidence')''')
    s=one(s,"joints=new_joint_audit(old);save(run_dir/'joint_comparators.json',joints)","joints=new_joint_audit(old);save(run_dir/'joint_comparators.json',joints)\n        counterexamples=audit_counterexamples(old,joints);save(run_dir/'counterexample_recheck.json',counterexamples)\n        require(not counterexamples['lost_counterexamples'],'historical counterexample no longer reproduced; review evidence')")
    s=one(s,"score_records=len(scores),score_status_counts=", "score_records=len(scores),exact_endpoint_checks=endpoint['exact_endpoint_checks'],\n                        exact_base_checks=endpoint['exact_base_checks'],historical_recomputed_false_passive_uppers=endpoint['historical_recomputed_false_passive_uppers'],\n                        historical_reported_false_passive_uppers=24,historical_count_matches=endpoint['historical_count_matches'],\n                        historical_unreconciled_hashes=len(reconciliation['unreconciled']),\n                        text_byte_convention='UTF-8 LF no BOM; source hashes canonical, new output hashes raw',\n                        score_status_counts=")
    s=one(s,"require(source_identity()==identity,'source changed during verification')", "require(source_identity()==identity,'source changed during verification')\n        require(all(f.read_bytes()==canonical(f.read_bytes()) for f in run_dir.rglob('*') if f.is_file()),'generated output is not canonical LF')")
    # Preserve actual execution guard and pilot simulation bodies byte-for-byte.
    original=data['d1_gate.py']
    a='def approval_check(';b='FIELDS='
    if s[s.index(a):s.index(b)]!=original[original.index(a):original.index(b)]:fail('guard changed')
    a='def pilot_command(';b='def main():'
    if s[s.index(a):s.index(b)]!=original[original.index(a):original.index(b)]:fail('pilot execution changed')
    data['d1_gate.py']=s
    s=data['configs/d1_gate_v1.json'];s=one(s,'d1-gate-repair-v1.0.0','d1-gate-repair-v1.0.1');s=one(s,'PROPOSED; exact hazard shapes, scales, ages and comparator conventions await PI confirmation','PI accepted restricted scientific scope, design and comparator interpretations; pilot and full study HOLD')
    data['configs/d1_gate_v1.json']=s
    s=data['README.md'];data['README.md']='''# D1 M0 Age–Deadline Resolution — gate-repair v1.0.1

**REVISE for final D1 acceptance; CONDITIONAL GO only for bounded technical repairs. Pilot 12 × 50 and full 432 × 500 remain HOLD.** No confidential FedEx data. No pilot approval file.

Read [v1.0.1 change log, numerical convention, limitations and reproduction instructions](D1_REPAIR_V1_0_1.md). The prior [v1.0.0 crosswalk](D1_GATE_CROSSWALK.md) is historical; the professor accepted its restricted design and comparator interpretations. Formal mathematical appendix and final scientific sign-off remain PI responsibilities.

The active runner is `d1_gate.py`; only `python d1_gate.py plan` and `python d1_gate.py verify` are authorized in this round. Versioned outputs are written under `results/d1_gate_v1_0_1/` and `evidence/d1_gate_v1_0_1/`. Prior evidence and plan directories remain untouched. Independent re-verification is required before any separate pilot decision.
'''
    data['.gitattributes']='''# Only new/changed files and new generated evidence; historical paths untouched.
/certified_bellman.py text eol=lf
/repair_evidence.py text eol=lf
/m0.py text eol=lf
/policies.py text eol=lf
/d1_gate.py text eol=lf
/d1_gate_policies.py text eol=lf
/verify.py text eol=lf
/verify_corrections.py text eol=lf
/configs/d1_gate_v1.json text eol=lf
/tests/test_certified_repair.py text eol=lf
/D1_REPAIR_V1_0_1.md text eol=lf
/README.md text eol=lf
/.gitattributes text eol=lf
/evidence/d1_gate_v1_0_1/** text eol=lf
/results/d1_gate_v1_0_1/** text eol=lf
'''
    for p,src in new_files.items():data[p]=read(HERE/src)
    # Validate every Python file before any write.
    for p,s in data.items():
        if p.endswith('.py'):compile(s,p,'exec')
    old=json.loads(read(ROOT/'configs/d1_gate_v1.json'));new=json.loads(data['configs/d1_gate_v1.json'])
    for k in ('version','design_status'):old.pop(k);new.pop(k)
    if old!=new:fail('accepted configuration changed')
    for p,s in data.items():write(ROOT/p,s);print('UPDATED' if p in PINS else 'ADDED',p)
    print('Applied only source repairs. Inspect git diff and commit source before plan/verify. No experiment run.')

if __name__=='__main__':main()
