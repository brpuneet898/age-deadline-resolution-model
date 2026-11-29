"""Fixed-seed single-shipment synthetic smoke test, using current M0 API."""
import json,random,statistics,math
from pathlib import Path
from m0 import illustrative_model

def run(n=25000,seed=20261018):
    m=illustrative_model();age,slack=3,5
    val,act=m.solve(age,slack)
    actions=[m.solve(age+t,slack-t)[1] for t in range(slack)]
    rng=random.Random(seed);costs=[];failures=0
    for _ in range(n):
        cost=0.
        for t,u in enumerate(actions):
            cost+=u*m.c
            if rng.random()<m.probability(u,age+t):break
        else:
            cost+=m.K;failures+=1
        costs.append(cost)
    mu=statistics.mean(costs);se=statistics.stdev(costs)/math.sqrt(n)
    err=max(abs(m.solve(a,l)[0]-m.exhaustive(a,l)) for a in (0,2,5) for l in range(1,7))
    ordering_errors=[];reversals=[]
    for a in range(21):
        for l in range(1,11):
            q0,q1=m.action_values(a,l)
            if m.solve(a,l)[1]!=int(q1<q0):ordering_errors.append([a,l])
    for a in range(10):
        for l in range(1,8):
            acts=[m.solve(a,l,charge=k-m.c)[1] for k in (0,4,8,12,20,32,58,108)]
            if acts!=sorted(acts,reverse=True):reversals.append([a,l])
    res={'label':'SYNTHETIC M0 SMOKE; no transportation/FedEx findings','seed':seed,'n':n,
         'model':{'K':m.K,'c':m.c,'p0':'0.32 exp(-0.075 a)','p1':'p0+(1-p0)*0.35'},
         'example':{'age':age,'slack':slack,'value_dp':val,'first_action':act,'mc_mean_cost':mu,'mc_se':se,'mc_failure_fraction':failures/n,'absolute_mc_gap':abs(mu-val),'mc_tolerance_5se':5*se},
         'exhaustive_agreement_max':err,'ordering_diagnostic':{'definition':'action vs direct Bellman comparison','errors':ordering_errors},
         'charge_reversals_on_test_grid':reversals,'limitation':'Finite diagnostic only; not mathematical proof or causal validation.'}
    assert abs(mu-val)<=5*se and err<1e-10 and not ordering_errors and not reversals
    Path('smoke_results.json').write_text(json.dumps(res,indent=2),encoding='utf8')
    print(json.dumps(res,indent=2));return res
if __name__=='__main__':run()
