"""Paired synthetic pilot ONLY; full study is blocked pending PI design approval."""
import argparse,csv,json,random,sys,platform,subprocess
from pathlib import Path
from scenario_grid import scenarios,make_problem,assumed_problem
from policies import POLICY_NAMES,build_policy

MAX_PILOT_SCENARIOS=12
MAX_PILOT_REPS=50

def run(reps=10,scenario_limit=2,n=3,seed=20261031,output='results/pilot.csv'):
    if reps<2 or n<1 or scenario_limit is None or scenario_limit<1:raise ValueError('bad experiment configuration')
    if scenario_limit>MAX_PILOT_SCENARIOS or reps>MAX_PILOT_REPS:
        raise ValueError('Full study blocked: freeze charter factors, corrected policy and pilot with PI first')
    path=Path(output);path.parent.mkdir(parents=True,exist_ok=True)
    selected=list(scenarios())[:scenario_limit]
    fieldnames=['scenario_id','replication','policy','cost','failures','activations','capacity_violations','seed']
    with path.open('w',newline='',encoding='utf8') as f:
        writer=csv.DictWriter(f,fieldnames=fieldnames);writer.writeheader()
        for s in selected:
            actual=make_problem(s,n)
            assumed=assumed_problem(actual,s['misspecification'])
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
        'scenario_grid_source':'illustrative, MUST be checked against charter',
        'status':'synthetic debugging pilot only; not charter study',
        'critical_cost_policy':'positive excess over base c; direct passive tie guard',
        'python':sys.version,'platform':platform.platform(),'policy_names':list(POLICY_NAMES),
        'output':str(path),'git_commit':git_commit()}
    path.with_suffix('.manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest

def git_commit():
    try:return subprocess.check_output(['git','rev-parse','HEAD'],stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError):return 'not available'

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--reps',type=int,default=10)
    p.add_argument('--scenarios',type=int,default=2,help='debugging pilot only (max 12)')
    p.add_argument('--n',type=int,default=3)
    p.add_argument('--seed',type=int,default=20261031)
    p.add_argument('--output',default='results/pilot.csv')
    a=p.parse_args();print(json.dumps(run(a.reps,a.scenarios,a.n,a.seed,a.output),indent=2))
