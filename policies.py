"""Feasible priority heuristics; no joint optimality or Whittle-index claim."""
from functools import lru_cache
from math import ulp

POLICY_NAMES=('critical_cost','failure_risk','earliest_deadline','myopic_benefit','never_active')

@lru_cache(maxsize=100000)
def critical_excess(model, age, slack):
    """Positive excess of total break-even cost over the base cost.

    Direct Bellman comparison is the admission guard (passive on ties).
    Bisection approximates k_crit to 1e-9; near its numerical boundary,
    a strictly active base decision gets a positive one-ULP fallback only
    if the approximate excess is nonpositive. It is not an exact ranking
    guarantee for near-identical scores.
    """
    if slack == 0:
        return 0.0
    q0, q1 = model.action_values(age, slack)
    if q1 >= q0:
        return 0.0
    excess = model.critical_cost(age, slack) - model.c
    return excess if excess > 0 else ulp(float(model.c))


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
            if name=='myopic_benefit':return (p1-p0)*m.solve(a+1,l-1)[0]-m.c
            return -float('inf')
        if name=='never_active':return ()
        scores={i:score(i) for i in elig}
        ranked=sorted(elig,key=lambda i:(-scores[i],i))
        if name=='earliest_deadline':return tuple(ranked[:problem.capacity])
        return tuple(i for i in ranked if scores[i]>0)[:problem.capacity]
    return policy
