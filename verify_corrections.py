"""Seeded synthetic P1–P4 diagnostics; no mathematical proof claim."""
import json, random
from pathlib import Path
from itertools import product
from math import prod
from fractions import Fraction as F
from repair_evidence import independent_advantage, write_text
from m0 import M0, illustrative_model, counterexample_model, negative_charge_counterexample
from capacity_dp import CapacityProblem, Shipment
from policies import POLICY_NAMES, build_policy, critical_excess
from benchmark_capacity import example_problem
from joint_oracle import oracle

TOL=1e-10
SEED=20261130

def close(a,b):
    if abs(a-b)>=TOL: raise AssertionError((a,b))

def make_jobs(specs):
    return [Shipment(M0(lambda a,p=x['p0']:p[min(a,len(p)-1)],lambda a,p=x['p1']:p[min(a,len(p)-1)],x['c'],x['K']),x['age'],x['slack']) for x in specs]

def random_specs(rng,n,h):
    out=[]
    for i in range(n):
        p0=[rng.choice([0,.125,.25,.5,.75,1]) for _ in range(h+3)]
        p1=[rng.choice([x for x in [0,.125,.25,.5,.75,1] if x>=p]) for p in p0]
        out.append(dict(p0=p0,p1=p1,c=rng.choice([0,2,7,15,30]),K=rng.choice([0,40,80,100]),age=rng.randrange(3),slack=rng.randrange(h+1)))
    return out

def regression():
    rows=[]
    for c in (20,10,5):
        m=M0(lambda a:.1,lambda a:.2,c,100)
        p=CapacityProblem([Shipment(m,0,1)],1)
        selected=build_policy('critical_cost')(p,p.base_state,0)
        value=p.evaluate_policy(build_policy('critical_cost'))['value']
        close(value,min(90,c+80))
        assert abs(m.critical_cost(0,1)-10)<1e-8
        # Under exact binary64 inputs .2-.1 is slightly greater than decimal .1.
        # At c=10 the genuine positive advantage is 5/9007199254740992.
        advantage=independent_advantage((m.hazards(0),),m.K,F(float(c)))
        assert selected==((0,) if advantage>0 else ())
        rows.append(dict(c=c,k_crit=m.critical_cost(0,1),score=critical_excess(m,0,1),selected=list(selected),expected_cost=value,old_activating_cost=c+80))
    # Equal k_crit, different base costs: select larger net benefit, not first job.
    p=CapacityProblem([Shipment(M0(lambda a:.0,lambda a:.5,c,100),0,1) for c in (40,10)],1)
    assert build_policy('critical_cost')(p,p.base_state,0)==(1,)
    return rows

def continuation_oracle(m,a,l,k):
    # Independent forward expected activation count and terminal failure probability.
    candidates=[]
    for actions in product((0,1),repeat=l):
        survival=1.; A=0.
        for t,u in enumerate(actions):
            A+=survival*u
            survival*=1-(m.p1 if u else m.p0)(a+t)
        candidates.append(k*A+m.K*survival)
    return min(candidates)

def restricted():
    rng=random.Random(SEED)
    models=[illustrative_model(),counterexample_model(),M0(lambda a:0,lambda a:0,0,100),M0(lambda a:0,lambda a:1,8,0),M0(lambda a:0,lambda a:.5,8,100)]
    models += [j.model for j in make_jobs(random_specs(rng,24,5))]
    ks=(.125,.25,1,2,4,8,16,32,64,128,256)
    count=0; maxerr=0.; zero_cases=0
    for m in models:
        for a,l in product(range(3),range(1,6)):
            old_ratio=float('inf'); passive_seen=False
            for k in ks:
                charge=k-m.c
                cont=m.solve(a+1,l-1,charge=charge)[0]
                independent=continuation_oracle(m,a+1,l-1,k)
                close(cont,independent);maxerr=max(maxerr,abs(cont-independent))
                q0,q1=m.action_values(a,l,charge=charge)
                p0,p1=m.hazards(a);delta=p1-p0
                close(q0,(1-p0)*independent);close(q1,k+(1-p1)*independent)
                assert cont<=m.K+TOL and cont>=-TOL
                ratio=cont/k; assert ratio<=old_ratio+TOL;old_ratio=ratio
                act=m.solve(a,l,charge=charge)[1]
                exact=independent_advantage(tuple(m.hazards(a+t) for t in range(l)),m.K,F(float(m.c))+F(float(charge)))
                assert act==int(exact>0)
                # Rounded Q values are diagnostic only; retain the original check
                # when their separation is numerically material.
                if abs(q0-q1)>TOL: assert act==int(q1<q0)
                # Roundoff ambiguity excluded only for algebraically rearranged condition.
                if abs(k-delta*cont)>TOL: assert act==int(k<delta*cont)
                if passive_seen: assert act==0
                if not act: passive_seen=True
                if k>delta*m.K+TOL: assert act==0
                count+=1
            zero=m.solve(a,l,charge=-m.c)
            close(zero[0],continuation_oracle(m,a,l,0));zero_cases+=1
    m=M0(lambda a:0,lambda a:.5,8,100)
    assert [m.solve(0,1,charge=k-8)[1] for k in (49.5,50,50.5)]==[1,0,0]
    assert m.action_values(0,1,charge=42)==(100,100)
    assert m.solve(0,0,charge=42)==(100,0)
    assert m.solve(0,1,charge=-8)==(50,1)
    z=M0(lambda a:.25,lambda a:.25,8,100)
    assert z.solve(0,1,charge=-8)[1]==0
    # At k=0, zero continuation can cause passive tie despite positive delta.
    z=M0(lambda a:0,lambda a:.5 if a==0 else 1,8,100)
    assert z.solve(0,2,charge=-8)[1]==0
    assert z.solve(0,2,charge=1-8)[1]==0
    # Separate unresolved-only subsidy: Q0=-s+(1-p0)V; Q1=c+(1-p1)V.
    assert m.action_values(0,1,passive_subsidy=10)==(90,58)
    assert m.action_values(0,0,passive_subsidy=10)==(100,100)
    assert m.action_values(0,1,passive_subsidy=42)==(58,58)
    assert m.solve(0,1,passive_subsidy=42)[1]==0
    return dict(positive_state_charge_checks=count,zero_cost_checks=zero_cases,max_continuation_error=maxerr,positive_grid=list(ks),boundary_tests='passed; separate zero and subsidy checks; not a proof')

def unrestricted():
    rows=negative_charge_counterexample()
    for r in rows:
        k=r['k']; expected=100+2*min(0,k)
        close(r['V_1_2'],expected);close(r['Q_passive'],expected);close(r['Q_active'],k)
        close(r['V_0_3'],min(k,expected));close(r['enumeration'],r['V_0_3'])
        assert r['action']==int(-100<k<100)
    return rows

def joint():
    rng=random.Random(SEED);rows=[];examples=[]; maxerr=0.; feasibility=0
    specs_list=[]
    for idx in range(48): specs_list.append((f'N2_random_{idx}',random_specs(rng,2,3),1,False))
    for n in (3,4):
        for idx in range(16):
            specs=random_specs(rng,n,3)
            for i,s in enumerate(specs): s['slack']=1+i%3
            specs_list.append((f'N{n}_heterogeneous_{idx}',specs,idx%3,True))
    # Additional explicit counterexample: urgent small net saving versus less urgent larger
    # isolated excess; a second chance at the later deadline changes marginal value.
    specs_list.append(('two_job_urgent',[
        dict(p0=[0],p1=[1],c=8,K=40,age=0,slack=1),
        dict(p0=[0],p1=[.5],c=1,K=100,age=0,slack=2)],1,False))
    # At-most B: costly actions never required; zero-slack penalty charged once.
    specs_list.append(('idle_and_expired',[
        dict(p0=[0],p1=[0],c=5,K=10,age=0,slack=2),
        dict(p0=[0],p1=[1],c=1,K=20,age=0,slack=0)],1,False))
    for label,specs,b,cache in specs_list:
        p=CapacityProblem(make_jobs(specs),b)
        dp=p.exact();ref=oracle(p,cache=cache);err=abs(dp['value']-ref['value']);maxerr=max(maxerr,err);close(dp['value'],ref['value'])
        assert len(dp['initial_action'])<=b and all(specs[i]['slack']>0 for i in dp['initial_action'])
        # For every syntactically valid status pattern, check each policy's eligibility/capacity.
        for t in range(max(j.slack for j in p.jobs)):
            for state in product(*[((0,1) if t<j.slack else (-1,1)) for j in p.jobs]):
                allowed={i for i,j in enumerate(p.jobs) if state[i]==0 and t<j.slack}
                for name in POLICY_NAMES:
                    chosen=build_policy(name)(p,state,t)
                    assert len(chosen)==len(set(chosen)) and len(chosen)<=b and set(chosen)<=allowed
                    feasibility+=1
        vals={name:p.evaluate_policy(build_policy(name))['value'] for name in POLICY_NAMES}
        assert min(vals.values())>=dp['value']-TOL
        gap=vals['critical_cost']-dp['value']
        row=dict(case=label,N=len(specs),B=b,jobs=specs,exact=dp,oracle=ref,absolute_error=err,policy_values=vals,critical_cost_gap=gap,critical_initial=list(build_policy('critical_cost')(p,p.base_state,0)))
        rows.append(row)
        if gap>1e-8:examples.append(row)
        if label=='two_job_urgent':
            close(dp['value'],59);close(vals['critical_cost'],66.5);assert dp['initial_action']==[0] and row['critical_initial']==[1]
        if label=='idle_and_expired':close(dp['value'],30);assert dp['initial_action']==[]
    for n in (2,3,4):
        p=example_problem(n,1); dp=p.exact();ref=oracle(p,cache=True);close(dp['value'],ref['value']);maxerr=max(maxerr,abs(dp['value']-ref['value']))
        vals={name:p.evaluate_policy(build_policy(name))['value'] for name in POLICY_NAMES}
        row=dict(case=f'original_benchmark_N{n}',N=n,B=1,exact=dp,oracle=ref,absolute_error=abs(dp['value']-ref['value']),policy_values=vals,critical_cost_gap=vals['critical_cost']-dp['value'],critical_initial=list(build_policy('critical_cost')(p,p.base_state,0)))
        rows.append(row)
        if row['critical_cost_gap']>1e-8:examples.append(row)
    assert examples
    return dict(seed=SEED,case_count=len(rows),max_abs_error=maxerr,tolerance=TOL,feasibility_checks=feasibility,suboptimal_case_count=len(examples),cases=rows,counterexamples=examples)

def main():
    result=dict(regression=regression(),restricted=restricted(),unrestricted=unrestricted(),joint=joint())
    Path('evidence').mkdir(exist_ok=True)
    write_text(Path('evidence/corrections_verification.json'),json.dumps(result,indent=2)+'\n')
    print(json.dumps(dict(regression=result['regression'],restricted=result['restricted'],joint={k:v for k,v in result['joint'].items() if k not in ('cases','counterexamples')}),indent=2))
    return result
if __name__=='__main__':main()
