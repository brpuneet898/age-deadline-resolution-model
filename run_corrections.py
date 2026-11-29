"""Run the bounded correction evidence workflow; never launch a full study."""
import hashlib,json,os,platform,shutil,subprocess,sys
from datetime import datetime,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parent
BASE='3fba089bde852ed123167c30d4b4e40285caed01'
SOURCES=['m0.py','capacity_dp.py','policies.py','benchmark_capacity.py','joint_oracle.py',
         'verify.py','verify_corrections.py','counterexample_search.py','experiment.py',
         'scenario_grid.py','simulation.py','analysis.py','figures.py','run_all.ps1',
         'run_corrections.py','configs/experiment.json','README.md','theory/proof_scope.md',
         'evidence/checkpoint_template.md','evidence/correction_index.md','evidence/SUPERSEDED.md']
COMMANDS=[
 ('tests.log',['-m','unittest','discover','-s','tests','-v']),
 ('verification_stdout.log',['verify.py']),
 ('corrections_stdout.log',['verify_corrections.py']),
 ('counterexample_stdout.log',['counterexample_search.py']),
 ('benchmark_stdout.log',['benchmark_capacity.py','--n','3','--capacity','1']),
 ('benchmark_n2_stdout.log',['benchmark_capacity.py','--n','2','--capacity','1','--output','results/capacity_benchmark_n2.json']),
 ('benchmark_n4_stdout.log',['benchmark_capacity.py','--n','4','--capacity','1','--output','results/capacity_benchmark_n4.json']),
 ('smoke_stdout.log',['experiment.py']),
 ('pilot_stdout.log',['simulation.py','--reps','10','--scenarios','5','--n','3','--seed','20261031','--output','results/pilot.csv']),
 ('analysis_stdout.log',['analysis.py','results/pilot.csv','--output','results/pilot_analysis.json']),
 ('figures_stdout.log',['figures.py']),
]
GENERATED=[
 'smoke_results.json','results/capacity_benchmark.json','results/capacity_benchmark_n2.json',
 'results/capacity_benchmark_n4.json','results/negative_charge_counterexample.json',
 'results/structural_search.json','results/pilot.csv','results/pilot.manifest.json',
 'results/pilot_analysis.json','figures/capacity_policy_gaps.svg','figures/counterexample_value.svg',
 'evidence/verification.json','evidence/corrections_verification.json','evidence/run_manifest.json',
 *('evidence/'+name for name,_ in COMMANDS),
]

def utc():return datetime.now(timezone.utc).isoformat()

def git(*args):
    try:return subprocess.check_output(['git',*args],cwd=ROOT,stderr=subprocess.DEVNULL,text=True).strip()
    except (OSError,subprocess.CalledProcessError):return None

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def write_json(path,obj):path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf8')

def archive_old():
    existing=[rel for rel in GENERATED if (ROOT/rel).is_file()]
    if not existing:return None
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    archive=ROOT/'evidence'/'superseded'/stamp
    archive.mkdir(parents=True,exist_ok=False)
    hashes={}
    for rel in existing:
        src=ROOT/rel;dst=archive/rel;dst.parent.mkdir(parents=True,exist_ok=True)
        hashes[rel]=sha(src);shutil.move(str(src),str(dst))
    write_json(archive/'SUPERSEDED.json',{'status':'SUPERSEDED; historical only, not verified by current run',
        'archived_at_utc':utc(),'prior_file_sha256':hashes,
        'note':'Original provenance is in prior manifests or git history; this is not a new validation.'})
    return archive.relative_to(ROOT).as_posix()

def main():
    os.chdir(ROOT)
    if not __debug__:raise RuntimeError('Do not run with Python -O; assertions are part of verification')
    if sys.version_info<(3,10):raise RuntimeError('Python 3.10+ required')
    head=git('rev-parse','HEAD');status=git('status','--porcelain') if head else None
    files=SOURCES+sorted(p.relative_to(ROOT).as_posix() for p in (ROOT/'tests').glob('test_*.py'))
    hashes={rel:sha(ROOT/rel) for rel in files}
    for sub in ('evidence','results','figures'):(ROOT/sub).mkdir(exist_ok=True)
    archived=archive_old()
    manifest={'status':'RUNNING; not final evidence','reviewed_base_commit':BASE,
      'git_commit':head,'git_status_before_run':status,'python':sys.version,'platform':platform.platform(),
      'start_utc':utc(),'scope':'synthetic debugging/verification only; full study blocked',
      'source_sha256':hashes,'archive':archived,'commands':[]}
    path=ROOT/'evidence/run_manifest.json';write_json(path,manifest)
    env=dict(os.environ,PYTHONUTF8='1',PYTHONOPTIMIZE='0')
    try:
        for log,args in COMMANDS:
            printable='python '+' '.join(args)
            print('\n>>> '+printable,flush=True)
            started=utc()
            proc=subprocess.run([sys.executable,'-u',*args],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,encoding='utf8',errors='replace')
            (ROOT/'evidence'/log).write_text('COMMAND: '+printable+'\nSTART UTC: '+started+'\n'+proc.stdout+'\nEXIT CODE: '+str(proc.returncode)+'\n',encoding='utf8')
            print(proc.stdout,end='',flush=True)
            manifest['commands'].append({'command':printable,'log':'evidence/'+log,'exit_code':proc.returncode,'started_utc':started,'ended_utc':utc()})
            write_json(path,manifest)
            if proc.returncode:raise RuntimeError('Failed: '+printable)
        manifest['status']='PASS: bounded computational checks only; CONDITIONAL GO for debugging'
    except BaseException:
        manifest['status']='FAILED/INCOMPLETE; do not cite as verified';raise
    finally:
        manifest['end_utc']=utc()
        manifest['output_sha256']={rel:sha(ROOT/rel) for rel in GENERATED if rel!='evidence/run_manifest.json' and (ROOT/rel).is_file()}
        write_json(path,manifest)
    print('\nALL BOUNDED D1 CORRECTION CHECKS PASSED; full grid remains blocked.')

if __name__=='__main__':main()
