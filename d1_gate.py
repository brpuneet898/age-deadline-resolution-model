"""Versioned, bounded D1 design/verification runner. No full-study execution path."""
from __future__ import annotations
import argparse,csv,hashlib,itertools,json,math,os,platform,random,re,statistics,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
from repair_evidence import audit_scores, audit_counterexamples, historical_reconciliation, canonical, sha, write_text
from m0 import M0
from capacity_dp import Shipment,CapacityProblem
from d1_gate_policies import (PRIORITY,POLICIES,SCORE_POLICIES,build_policy,score_record,
                              numeric_score,clear_caches)

ROOT=Path(__file__).resolve().parent
CFG=ROOT/'configs/d1_gate_v1.json'
PLAN=ROOT/'results/d1_gate_v1_0_1/plan.json'
EVID=ROOT/'evidence/d1_gate_v1_0_1'
RESULT=ROOT/'results/d1_gate_v1_0_1'
BASE='d012445f41b9bfdbb8cb3a6bc187e8a8b872c71c'
OLD_SOURCE='e2b806e4ba49363ad2d39660da0f19839cfceb45'
FACTORS=('hazard_shape','response_strength','initial_slack','cost_ratio','capacity_ratio')
HISTORICAL=('evidence/run_manifest.json','evidence/tests.log','evidence/verification.json',
            'evidence/verification_stdout.log','evidence/corrections_verification.json',
            'evidence/corrections_stdout.log','results/negative_charge_counterexample.json',
            'results/capacity_benchmark.json','results/capacity_benchmark_n2.json',
            'results/capacity_benchmark_n4.json','evidence/correction_index.md','theory/proof_scope.md')
NEW_FILES=('d1_gate.py','d1_gate_policies.py','configs/d1_gate_v1.json','D1_GATE_CROSSWALK.md',
           'tests/test_gate_repair.py','README.md','simulation.py','run_corrections.py','run_all.ps1','approval.template.json',
           'certified_bellman.py','repair_evidence.py','tests/test_certified_repair.py','D1_REPAIR_V1_0_1.md','.gitattributes')


def require(ok,msg):
    if not ok: raise ValueError(msg)


def utc(): return datetime.now(timezone.utc).isoformat()
def digest(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,data):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp')
    write_text(tmp,json.dumps(data,indent=2,allow_nan=False)+'\n')
    tmp.replace(path)
def load(path): return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def git(*args): return subprocess.check_output(['git',*args],cwd=ROOT,text=True).strip()


def source_identity():
    """Require a committed source snapshot; allow untracked or tracked generated evidence."""
    tracked=set(git('ls-files').splitlines())
    files=sorted(p for p in tracked if p.endswith('.py') or p in NEW_FILES or p.startswith('configs/') or p=='theory/proof_scope.md')
    require(set(NEW_FILES)<=tracked,'Commit all gate source files before generating evidence or plan')
    changed=set(git('diff','HEAD','--name-only').splitlines())
    require(not changed.intersection(files),'Commit or revert changed tracked source/config before running')
    return {'git_commit':git('rev-parse','HEAD'),'source_sha256':{p:sha(canonical((ROOT/p).read_bytes())) for p in files}}


def config():
    c=load(CFG)
    expected={'version':'d1-gate-repair-v1.0.1','N':100,'K':100,'primary_cells':432,
              'final_replications_target':500,'initial_slacks':[2,5,10,20],
              'cost_ratios':[.01,.05,.20],'capacity_ratios':[.05,.20,.50],
              'hazard_shapes':['constant','decreasing','increasing','bathtub'],
              'response_strengths':[.15,.30,.45],
              'initial_age':{'distribution':'discrete_uniform_iid','min':0,'max':9},
              'hazard_formulas':{'constant':'0.20','decreasing':'0.05 + 0.35*exp(-0.12*a)',
                  'increasing':'0.05 + 0.35*(1-exp(-0.12*a))',
                  'bathtub':'0.05 + 0.35*(1-exp(-0.12*abs(a-10)))'},
              'response_formula':'p1(a) = p0(a) + (1-p0(a))*response_strength',
              'pilot_replications':50,'full_study_authorized':False,
              'seed_scheme':{'pilot_base':100000000,'final_base':200000000,'stride':1000,'policy_offset':1000000000}}
    for k,v in expected.items(): require(c.get(k)==v,f'v1 fixed design mismatch at {k}; re-version and re-review')
    require(c['precision_proposal']=={'cost_half_width':1.0,'failure_rate_half_width':.01,'confidence':.95},'precision proposal changed; re-version')
    return c


def grid(c):
    levels=[c['hazard_shapes'],c['response_strengths'],c['initial_slacks'],c['cost_ratios'],c['capacity_ratios']]
    rows=[]
    for sid,values in enumerate(itertools.product(*levels),1):
        s=dict(zip(FACTORS,values));rows.append(dict(s,scenario_id=sid,N=c['N'],K=c['K'],
                              c=round(c['K']*s['cost_ratio'],10),B=round(c['N']*s['capacity_ratio'])))
    require(len(rows)==432 and len({tuple(s[k] for k in FACTORS) for s in rows})==432,'grid invalid')
    return rows


def select_pilot(c,rows):
    levels=[c['hazard_shapes'],c['response_strengths'],c['initial_slacks'],c['cost_ratios'],c['capacity_ratios']]
    idx=c['pilot_factor_indices'];require(1<=len(idx)<=12 and 2<=c['pilot_replications']<=50,'pilot cap exceeded')
    by_key={tuple(s[k] for k in FACTORS):s for s in rows}
    require(all(len(v)==5 and all(type(i) is int and 0<=i<len(level) for i,level in zip(v,levels)) for v in idx),'invalid pilot indices')
    cells=[by_key[tuple(level[i] for level,i in zip(levels,v))] for v in idx]
    require(len({s['scenario_id'] for s in cells})==len(cells),'duplicate pilot cells')
    require(all({s[k] for s in cells}==set(level) for k,level in zip(FACTORS,levels)),'pilot does not cover every level')
    require(len({(s['hazard_shape'],s['response_strength']) for s in cells})==12,'pilot must cover hazard x response')
    return cells


def seed(c,sid,r,phase='pilot'):
    z=c['seed_scheme'];require(1<=sid<=432,'invalid scenario ID')
    limit=c['pilot_replications'] if phase=='pilot' else c['final_replications_target'] if phase=='final' else 0
    require(0<=r<limit,'replication outside seed partition')
    return z[phase+'_base']+z['stride']*sid+r


def make_plan(identity):
    c=config();rows=grid(c);cells=select_pilot(c,rows)
    pilot_seeds=[seed(c,s['scenario_id'],r) for s in cells for r in range(c['pilot_replications'])]
    # Enumerate seed IDs only; no final-study trajectories or randomness drawn.
    final_seeds={seed(c,s['scenario_id'],r,'final') for s in rows for r in range(c['final_replications_target'])}
    require(len(set(pilot_seeds))==len(pilot_seeds) and len(final_seeds)==216000 and not set(pilot_seeds)&final_seeds,'seed overlap')
    pairs={f'{a} x {b}':len({(s[a],s[b]) for s in cells}) for a,b in itertools.combinations(FACTORS,2)}
    return {'version':c['version'],'status':'PROPOSED ONLY; PI approval required before pilot',**identity,
            'config_sha256':digest(CFG),'N':100,'K':100,'primary_cells':432,'full_study_authorized':False,
            'replications_per_cell':c['pilot_replications'],'pilot_cells':cells,'policies':list(POLICIES),
            'primary_grid':rows,'factor_level_coverage':{k:sorted({s[k] for s in cells}) for k in FACTORS},
            'pairwise_coverage_counts':pairs,'seed_scheme':c['seed_scheme'],'pilot_seed_ids':pilot_seeds,
            'reserved_final_seed_count':len(final_seeds),'reserved_final_seed_min':min(final_seeds),
            'reserved_final_seed_max':max(final_seeds),'precision_proposal':c['precision_proposal'],
            'notes':['No stress tests in primary/pilot.','No global indexability or joint optimality claim.',
                     'PI accepted restricted design and comparator interpretations; no execution authorization.',
                     'Final seed namespace reserved only; no final runner.']}


def model_for(s):
    shape=s['hazard_shape'];r=s['response_strength']
    def p0(a):
        if shape=='constant': return .20
        if shape=='decreasing': return .05+.35*math.exp(-.12*a)
        if shape=='increasing': return .05+.35*(1-math.exp(-.12*a))
        if shape=='bathtub': return .05+.35*(1-math.exp(-.12*abs(a-10)))
        raise ValueError(shape)
    return M0(p0,lambda a:p0(a)+(1-p0(a))*r,s['c'],s['K'])


def reachable_states(c,s):
    lo=c['initial_age']['min'];hi=c['initial_age']['max'];L=s['initial_slack']
    return sorted({(a+t,L-t) for a in range(lo,hi+1) for t in range(L)})


def score_audit(c,cells):
    rows=[];clear_caches()
    def add(label,m,a,l):
        record=score_record(m,a,l);old=m.critical_cost(a,l)
        require(abs(record['estimate']-old)<=2e-9,'M0 boundary API inconsistency')
        require((record['score']>0)==record['base_strict_active'],'admission mismatch')
        if record['status']=='strict_active_boundary_bracket':
            require(record['width']<=1e-9 and record['residual_lower']>0 and record['residual_upper']<=0,'bad bracket')
            require(abs(record['residual_estimate'])<=max(2e-9,(l+1)*1e-9),'large residual')
        rows.append(dict(case=label,m0_boundary_estimate=old,**record))
    for s in cells:
        m=model_for(s)
        for a,l in reachable_states(c,s): add('pilot_design_cell_'+str(s['scenario_id']),m,a,l)
    for label,m,a,l in [
        ('terminal',M0(lambda a:0,lambda a:.5,8,100),0,0),
        ('zero_cost_active',M0(lambda a:0,lambda a:.5,0,100),0,1),
        ('exact_tie',M0(lambda a:0,lambda a:.5,50,100),0,1),
        ('near_tie_active',M0(lambda a:0,lambda a:.5,50-1e-12,100),0,1),
        ('near_tie_passive',M0(lambda a:0,lambda a:.5,50+1e-12,100),0,1),
        ('zero_gain',M0(lambda a:.25,lambda a:.25,0,100),0,2),
        ('zero_penalty',M0(lambda a:0,lambda a:1,0,0),0,2),
        ('zero_continuation',M0(lambda a:0,lambda a:.5 if a==0 else 1,8,100),0,2),
        ('flat_tie_interval',M0(lambda a:0,lambda a:1,0,100),0,2),
        ('always_passive_at_base',M0(lambda a:0,lambda a:.5,60,100),0,1)]: add(label,m,a,l)
    return rows


def new_joint_audit(old):
    from verify_corrections import make_jobs
    from benchmark_capacity import example_problem
    from joint_oracle import oracle
    rows=[];clear_caches()
    for entry in old['joint']['cases']:
        p=CapacityProblem(make_jobs(entry['jobs']),entry['B']) if 'jobs' in entry else example_problem(entry['N'],entry['B'])
        optimum=p.exact()['value'];ref=oracle(p,cache=True)['value']
        require(abs(optimum-ref)<1e-10,'independent oracle discrepancy')
        vals={name:p.evaluate_policy(build_policy(name,policy_seed=771))['value'] for name in POLICIES}
        require(min(vals.values())>=optimum-1e-10,'policy beats exact optimum')
        for t in range(max(j.slack for j in p.jobs)):
            for state in itertools.product(*[((0,1) if t<j.slack else (-1,1)) for j in p.jobs]):
                allowed=set(p.eligible(state,t))
                for name in POLICIES:
                    chosen=build_policy(name,771)(p,state,t)
                    require(len(chosen)==len(set(chosen)) and len(chosen)<=p.capacity and set(chosen)<=allowed,'invalid action')
        better=[name for name,v in vals.items() if v<vals[PRIORITY]-1e-8]
        if entry['case']=='two_job_urgent': require(abs(optimum-59)<1e-10 and abs(vals[PRIORITY]-66.5)<1e-10,'negative example lost')
        rows.append(dict(case=entry['case'],N=p.n,B=p.capacity,jobs=entry.get('jobs'),exact=optimum,
                         independent_oracle=ref,absolute_error=abs(optimum-ref),policy_costs=vals,
                         priority_gap=vals[PRIORITY]-optimum,comparators_beating_priority=better))
    require(len(rows)==85 and any(r['comparators_beating_priority'] for r in rows),'negative evidence missing')
    return rows


def plan_command():
    identity=source_identity();p=make_plan(identity);save(PLAN,p)
    print('PROPOSED plan:',PLAN.relative_to(ROOT),'SHA256:',digest(PLAN))
    print('12 cells x 50 reps, 100 shipments; no pilot executed. Submit crosswalk and plan to PI.')


def verify_command():
    identity=source_identity();p=make_plan(identity);c=config()
    EVID.mkdir(parents=True,exist_ok=True)
    # A new folder per verification; never rewrite historical evidence.
    run_dir=EVID/datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');run_dir.mkdir()
    historical={rel:digest(ROOT/rel) for rel in HISTORICAL}
    manifest={'version':c['version'],'status':'RUNNING','started_utc':utc(),**identity,
              'reviewed_evidence_commit':BASE,'historical_source_commit':OLD_SOURCE,
              'historical_evidence_status':'log-confirmed only by PI review; PI did not independently rerun',
              'historical_sha256':historical,'historical_counts':{'tests':25,'single_job':576,'joint':85},
              'scope':'verification only; no new pilot or full study','python':sys.version,'platform':platform.platform(),
              'commands':[],'run_directory':run_dir.relative_to(ROOT).as_posix()}
    pointer=EVID/'verification_manifest.json';save(pointer,manifest)
    try:
        env=dict(os.environ,PYTHONUTF8='1',PYTHONOPTIMIZE='0')
        commands=[('tests.log',['-m','unittest','discover','-s',str(ROOT/'tests'),'-v']),
                  ('single_job.log',[str(ROOT/'verify.py')]),('historical_joint.log',[str(ROOT/'verify_corrections.py')])]
        for name,args in commands:
            started=utc();proc=subprocess.run([sys.executable,*args],cwd=ROOT if name=='tests.log' else run_dir,
                                               env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace')
            write_text(run_dir/name,proc.stdout);print(proc.stdout,end='',flush=True)
            manifest['commands'].append({'args':args,'exit_code':proc.returncode,'started_utc':started,'ended_utc':utc(),'log':name})
            save(pointer,manifest);require(proc.returncode==0,'failed '+name)
        single=load(run_dir/'evidence/verification.json');old=load(run_dir/'evidence/corrections_verification.json')
        require(single['cases']==576 and single['pass'] and old['joint']['case_count']==85,'unexpected old verification counts')
        matches=re.findall(r'Ran (\d+) tests?',(run_dir/'tests.log').read_text(encoding='utf8'))
        require(bool(matches),'missing unittest count');test_count=int(matches[-1])
        require(test_count>=43,'original 35 plus eight targeted tests required')
        scores=score_audit(c,p['pilot_cells']);save(run_dir/'score_records.json',scores)
        endpoint=audit_scores(scores);save(run_dir/'endpoint_recheck.json',endpoint)
        reconciliation=historical_reconciliation();save(run_dir/'historical_byte_reconciliation.json',reconciliation)
        require(not reconciliation['unreconciled'],'historical hashes not fully reconciled; inspect reconciliation evidence')
        joints=new_joint_audit(old);save(run_dir/'joint_comparators.json',joints)
        counterexamples=audit_counterexamples(old,joints);save(run_dir/'counterexample_recheck.json',counterexamples)
        require(not counterexamples['lost_counterexamples'],'historical counterexample no longer reproduced; review evidence')
        manifest.update(status='PASS: bounded verification only; no pilot executed',tests=test_count,
                        single_job_comparisons=single['cases'],single_job_max_error=single['max_abs_dp_minus_enumeration'],
                        joint_oracle_comparisons=len(joints),joint_max_error=max(x['absolute_error'] for x in joints),
                        score_records=len(scores),exact_endpoint_checks=endpoint['exact_endpoint_checks'],
                        exact_base_checks=endpoint['exact_base_checks'],historical_recomputed_false_passive_uppers=endpoint['historical_recomputed_false_passive_uppers'],
                        historical_reported_false_passive_uppers=24,historical_count_matches=endpoint['historical_count_matches'],
                        historical_unreconciled_hashes=len(reconciliation['unreconciled']),
                        text_byte_convention='UTF-8 LF no BOM; source hashes canonical, new output hashes raw',
                        score_status_counts={s:sum(x['status']==s for x in scores) for s in sorted({x['status'] for x in scores})},
                        score_ulp_fallback_count=sum(x['ulp_fallback'] for x in scores),
                        max_bracket_width=max(x['width'] or 0 for x in scores),
                        max_abs_boundary_residual=max(abs(x['residual_estimate'] or 0) for x in scores),
                        priority_suboptimal_cases=sum(x['priority_gap']>1e-8 for x in joints),
                        comparator_beats_priority_cases=sum(bool(x['comparators_beating_priority']) for x in joints),
                        negative_example=next(x for x in joints if x['case']=='two_job_urgent'))
        require(all(digest(ROOT/k)==v for k,v in historical.items()),'historical evidence changed')
        require(source_identity()==identity,'source changed during verification')
        require(all(f.read_bytes()==canonical(f.read_bytes()) for f in run_dir.rglob('*') if f.is_file()),'generated output is not canonical LF')
    except BaseException:
        manifest['status']='FAILED/INCOMPLETE; do not cite as pass';raise
    finally:
        manifest['ended_utc']=utc();manifest['output_sha256']={f.relative_to(ROOT).as_posix():digest(f) for f in sorted(run_dir.rglob('*')) if f.is_file()}
        save(run_dir/'manifest.json',manifest);save(pointer,manifest)
    print('PASS bounded verification:',pointer.relative_to(ROOT))


def approval_check(approval_path):
    require(approval_path is not None,'Pilot blocked: explicit PI approval record required')
    a=load(approval_path);p=load(PLAN);identity=source_identity();v=load(EVID/'verification_manifest.json')
    # Evidence commits may follow source commit: same source hashes, exact approved source ID retained.
    require(identity['source_sha256']==p['source_sha256']==v['source_sha256'],'source/config changed after plan or verification')
    require(p['git_commit']==v['git_commit'],'plan and verification must use same committed source snapshot')
    require(p==make_plan({'git_commit':p['git_commit'],'source_sha256':p['source_sha256']}),'plan not an exact regeneration')
    require(v['status']=='PASS: bounded verification only; no pilot executed','verification not passed')
    require(all(digest(ROOT/k)==h for k,h in v['output_sha256'].items()),'verification outputs changed')
    require(a.get('decision')=='APPROVE_BOUNDED_PILOT' and a.get('plan_sha256')==digest(PLAN) and a.get('source_commit')==p['git_commit'], 'PI approval does not match frozen plan and source')
    require(a.get('reviewer')=='Neelesh' and isinstance(a.get('approval_reference'),str) and len(a['approval_reference'].strip())>=8 and isinstance(a.get('approval_date'),str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}',a['approval_date']),'record actual PI approval reference/date')
    from datetime import date
    require(date.fromisoformat(a['approval_date'])<=date.today(),'approval date in future')
    require(a.get('full_study_authorized') is False,'full study cannot be authorized by this runner')
    return p,a


FIELDS=('scenario_id','replication','seed','policy_seed','N','policy','cost','failures','activations','capacity_violations','runtime_seconds')


def _simulate_cell(c,s,reps,writer):
    require(2<=reps<=50 and s in select_pilot(c,grid(c)),'bounded approved-pilot cell helper only')
    clear_caches();m=model_for(s);states=reachable_states(c,s);setup={}
    for name in POLICIES:
        t=time.perf_counter()
        if name in SCORE_POLICIES:
            for a,l in states: numeric_score(name,m,a,l)
        setup[name]=time.perf_counter()-t
    for r in range(reps):
        z=seed(c,s['scenario_id'],r);ps=z+c['seed_scheme']['policy_offset'];rng=random.Random(z)
        ages=[rng.randint(c['initial_age']['min'],c['initial_age']['max']) for _ in range(s['N'])]
        u=[[rng.random() for _ in range(s['initial_slack'])] for _ in range(s['N'])]
        p=CapacityProblem([Shipment(m,a,s['initial_slack']) for a in ages],s['B'])
        # Rotating fixed order reduces systematic warm-up/timing order effects, not an inference sample.
        order=POLICIES[r%len(POLICIES):]+POLICIES[:r%len(POLICIES)]
        for name in order:
            start=time.perf_counter();res=p.sample(build_policy(name,ps),lambda i,t:u[i][t]);elapsed=time.perf_counter()-start
            writer.writerow(dict(scenario_id=s['scenario_id'],replication=r,seed=z,policy_seed=ps,N=s['N'],policy=name,runtime_seconds=elapsed,**res))
    return setup


def report(path,p,out):
    c=config();cells={s['scenario_id']:s for s in p['pilot_cells']};reps=p['replications_per_cell'];grouped={}
    with Path(path).open(newline='',encoding='utf8') as f:
        reader=csv.DictReader(f);require(tuple(reader.fieldnames or [])==FIELDS,'bad raw schema')
        for row in reader:
            sid,r=int(row['scenario_id']),int(row['replication']);name=row['policy']
            require(sid in cells and 0<=r<reps and name in POLICIES,'unexpected cell/rep/policy')
            s=cells[sid];z=seed(c,sid,r)
            require(int(row['seed'])==z and int(row['policy_seed'])==z+c['seed_scheme']['policy_offset'] and int(row['N'])==s['N'],'seed/N mismatch')
            key=(sid,r,name);require(key not in grouped,'duplicate paired row')
            cost=float(row['cost']);fail=int(row['failures']);act=int(row['activations']);runtime=float(row['runtime_seconds'])
            require(math.isfinite(cost) and math.isfinite(runtime) and runtime>=0 and 0<=fail<=s['N'] and 0<=act<=s['B']*s['initial_slack'] and int(row['capacity_violations'])==0,'invalid outcome')
            require(abs(cost-(s['K']*fail+s['c']*act))<1e-8,'cost accounting mismatch')
            grouped[key]=(cost/s['N'],fail/s['N'],act/s['N'],runtime)
    expected={(sid,r,name) for sid in cells for r in range(reps) for name in POLICIES}
    require(set(grouped)==expected,f'incomplete paired rows: missing {len(expected-set(grouped))}')
    require(reps==50,'v1 t critical value fixed at 49 df')
    def stats(xs,target=None):
        mean=statistics.mean(xs);sd=statistics.stdev(xs);se=sd/math.sqrt(len(xs));hw=2.009575234489209*se
        result=dict(mean=mean,sd=sd,se=se,ci95_t=[mean-hw,mean+hw],half_width=hw,n=len(xs),negative=sum(x<0 for x in xs),zero=sum(x==0 for x in xs),positive=sum(x>0 for x in xs))
        if target is not None: result.update(target_half_width=target,estimated_final_reps=max(2,math.ceil((1.96*sd/target)**2)),
            pilot_meets_target=hw<=target,projected_half_width_at_500=1.96*sd/math.sqrt(500),
            zero_variance_requires_review=sd==0,estimated_500_sufficient=None if sd==0 else 1.96*sd/math.sqrt(500)<=target)
        return result
    out=Path(out);out.mkdir(parents=True,exist_ok=True)
    comparisons=[];policy_summaries=[];paired=[]
    metrics=('cost_per_shipment','failure_rate','interventions_per_shipment','runtime_seconds')
    for sid in sorted(cells):
        for name in POLICIES:
            values=[grouped[sid,r,name] for r in range(reps)]
            policy_summaries.append(dict(scenario_id=sid,policy=name,**{k:stats([x[i] for x in values]) for i,k in enumerate(metrics)}))
            if name==PRIORITY: continue
            diffs=[]
            for r in range(reps):
                d=tuple(x-y for x,y in zip(grouped[sid,r,name],grouped[sid,r,PRIORITY]));diffs.append(d)
                paired.append(dict(scenario_id=sid,replication=r,comparator=name,**dict(zip(metrics,d))))
            comparisons.append(dict(scenario_id=sid,comparator=name,reference=PRIORITY,
                **{k:stats([x[i] for x in diffs],c['precision_proposal']['cost_half_width'] if i==0 else c['precision_proposal']['failure_rate_half_width'] if i==1 else None) for i,k in enumerate(metrics)}))
    with (out/'paired_differences.csv').open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=('scenario_id','replication','comparator',*metrics));w.writeheader();w.writerows(paired)
    save(out/'paired_report.json',{'status':'bounded pilot, exploratory; not final study','raw_rows':len(grouped),'expected_raw_rows':len(expected),'complete_paired_rows':True,
         'paired_difference_rows':len(paired),'interpretation':'comparator minus priority; positive cost/failure difference favors priority; negative favors comparator; runtime/interventions descriptive',
         'uncertainty':'replication-level paired Student t 95% intervals (df=49), pointwise not simultaneous; no IID shipment assumption; zero sample SD not proof of zero uncertainty',
         'precision':'Normal planning approximation using pilot paired SD; 500 target not automatically authorized; zero SD requires conservative sensitivity review',
         'max_estimated_reps_cost':max(x['cost_per_shipment']['estimated_final_reps'] for x in comparisons),
         'max_estimated_reps_failure':max(x['failure_rate']['estimated_final_reps'] for x in comparisons),
         'policy_summaries':policy_summaries,'paired_comparisons':comparisons})


def pilot_command(approval_path):
    p,a=approval_check(approval_path);c=config();out=RESULT/'approved_pilot'
    require(not out.exists(),'pilot output already exists; preserve it, seek PI decision before rerun')
    require(len(p['pilot_cells'])<=12 and p['replications_per_cell']<=50,'pilot cap exceeded')
    out.mkdir(parents=True);raw=out/'raw.csv';manifest={'status':'RUNNING','started_utc':utc(),'plan_sha256':digest(PLAN),
        'source_commit':p['git_commit'],'execution_commit':git('rev-parse','HEAD'),'source_sha256':p['source_sha256'],
        'verification_manifest_sha256':digest(EVID/'verification_manifest.json'),'approval_record':a,'approval_file_sha256':digest(approval_path),
        'python':sys.version,'platform':platform.platform(),'setup_seconds_by_cell_policy':{},'full_study_authorized':False}
    save(out/'manifest.json',manifest)
    try:
        with raw.open('w',newline='',encoding='utf8') as f:
            w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader()
            for s in p['pilot_cells']:
                manifest['setup_seconds_by_cell_policy'][str(s['scenario_id'])]= _simulate_cell(c,s,p['replications_per_cell'],w)
                f.flush();save(out/'manifest.json',manifest);print('Completed cell',s['scenario_id'],flush=True)
        report(raw,p,out);manifest['status']='PASS: bounded pilot execution and paired-row validation; scientific acceptance pending'
    except BaseException:
        manifest['status']='FAILED/INCOMPLETE; do not cite as complete';raise
    finally:
        manifest['ended_utc']=utc();manifest['output_sha256']={f.name:digest(f) for f in out.iterdir() if f.is_file() and f.name!='manifest.json'};save(out/'manifest.json',manifest)
    print('Pilot outputs:',out.relative_to(ROOT))


def main():
    require(__debug__ and sys.version_info>=(3,10),'Python 3.10+ without -O required')
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    sub.add_parser('plan');sub.add_parser('verify');pilot=sub.add_parser('pilot');pilot.add_argument('--approval',type=Path,required=True)
    args=parser.parse_args()
    if args.command=='plan':plan_command()
    elif args.command=='verify':verify_command()
    else:pilot_command(args.approval)

if __name__=='__main__': main()
