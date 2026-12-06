"""Historical illustrative simulation: retained ONLY for the original unit-test fixture.
The new charter-proposed design lives in d1_gate.py. The old CLI is disabled.
"""
import csv,json,random,sys,platform,subprocess
from pathlib import Path
from scenario_grid import scenarios,make_problem,assumed_problem
from policies import POLICY_NAMES,build_policy

MAX_PILOT_SCENARIOS=12
MAX_PILOT_REPS=50


def run(reps=10,scenario_limit=2,n=3,seed=20261031,output='results/pilot.csv'):
    # Keep the existing upper limits and further restrict to the historical unit-test fixture.
    if reps<2 or n<1 or scenario_limit is None or scenario_limit<1:
        raise ValueError('bad experiment configuration')
    if scenario_limit>MAX_PILOT_SCENARIOS or reps>MAX_PILOT_REPS:
        raise ValueError('Full study blocked; PI approval required')
    if (reps,scenario_limit,n,seed)!=(3,2,3,123):
        raise ValueError('Historical pilot disabled; use d1_gate.py plan/verify, pilot only after approval')
    path=Path(output).resolve()
    root=Path(__file__).resolve().parent
    if path==root or root in path.parents:
        raise ValueError('Historical fixture may write only outside the repository')
    path.parent.mkdir(parents=True,exist_ok=True)
    selected=list(scenarios())[:scenario_limit]
    fieldnames=['scenario_id','replication','policy','cost','failures','activations','capacity_violations','seed']
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=fieldnames);writer.writeheader()
        for s in selected:
            actual=make_problem(s,n);assumed=assumed_problem(actual,s['misspecification'])
            for r in range(reps):
                rng=random.Random(seed+1000003*s['scenario_id']+r)
                matrix=[[rng.random() for t in range(max(j.slack for j in actual.jobs))] for i in range(n)]
                uniform=lambda i,t,matrix=matrix:matrix[i][t]
                for name in POLICY_NAMES:
                    decision=build_policy(name)
                    policy=lambda prob,state,t,decision=decision:decision(assumed,state,t)
                    res=actual.sample(policy,uniform)
                    writer.writerow({'scenario_id':s['scenario_id'],'replication':r,'policy':name,**res,'seed':seed})
    manifest={'reps':reps,'scenario_count':len(selected),'scenario_factors':selected,'n':n,'seed':seed,
              'status':'historical unit-test fixture only; not a new pilot','python':sys.version,
              'platform':platform.platform(),'policy_names':list(POLICY_NAMES),'output':str(path),'git_commit':git_commit()}
    path.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf8')
    return manifest


def git_commit():
    try:return subprocess.check_output(['git','rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError):return 'not available'


if __name__=='__main__':
    raise SystemExit('Historical simulation CLI disabled. Run python d1_gate.py plan or verify. Pilot requires explicit PI approval.')
