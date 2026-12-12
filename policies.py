"""Feasible priority heuristics; no joint optimality or Whittle-index claim."""
from functools import lru_cache
from certified_bellman import boundary, base_certificate

POLICY_NAMES=('critical_cost','failure_risk','earliest_deadline','myopic_benefit','never_active')

@lru_cache(maxsize=100000)
def critical_excess(model, age, slack):
    """Historical comparator: same net-boundary heuristic, certified base admission."""
    return boundary(model,age,slack)['score']


def build_policy(name):
    if name not in POLICY_NAMES:
        raise ValueError(f'Unknown policy {name}; choose from {POLICY_NAMES}')
    def policy(problem,state,t):
        elig=problem.eligible(state,t)
        def score(i):
            job=problem.jobs[i];m=job.model;a=job.age+t;l=job.slack-t
            if name=='critical_cost':return critical_excess(m,a,l)
            p0,p1=m.hazards(a)
            if name=='failure_risk':
                surv=1.
                for j in range(l):surv*=1-m.probability(0,a+j)
                return surv*m.K
            if name=='earliest_deadline':return -l
            if name=='myopic_benefit':return base_certificate(m,a,l)['residual']
            return -float('inf')
        if name=='never_active':return ()
        scores={i:score(i) for i in elig}
        ranked=sorted(elig,key=lambda i:(-scores[i],i))
        if name=='earliest_deadline':return tuple(ranked[:problem.capacity])
        def admit(i):
            j=problem.jobs[i]
            if name in ('critical_cost','myopic_benefit'):
                return base_certificate(j.model,j.age+t,j.slack-t)['sign']>0
            return scores[i]>0
        return tuple(i for i in ranked if admit(i))[:problem.capacity]
    return policy
