"""D1 v1 active policy definitions. Historical policies.py is NOT used by the new pilot."""
from functools import lru_cache
from math import prod, isfinite
from certified_bellman import boundary, base_certificate, certify, inputs, F
import random

PRIORITY = 'critical_cost_heuristic'
POLICIES = (PRIORITY, 'passive_failure_probability', 'passive_expected_failure_cost',
            'earliest_deadline', 'oldest_dwell', 'random_feasible', 'fcfs_cohort_order',
            'myopic_one_period', 'one_shot_then_passive', 'optimal_continuation_advantage', 'never_active')
TOL = 1e-9


def effective_q(model, age, slack, k):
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


@lru_cache(maxsize=100000)
def passive_failure(model, age, slack):
    return prod(1-model.hazards(age+j)[0] for j in range(slack))


@lru_cache(maxsize=200000)
def numeric_score(name, model, age, slack):
    if name==PRIORITY: return score_record(model,age,slack)['score']
    if name=='passive_failure_probability': return passive_failure(model,age,slack)
    if name=='passive_expected_failure_cost': return model.K*passive_failure(model,age,slack)
    if name in BENEFIT_POLICIES: return benefit(model,age,slack,name)[0]
    raise ValueError(name)


BENEFIT_POLICIES=('myopic_one_period','one_shot_then_passive','optimal_continuation_advantage')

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


SCORE_POLICIES = (PRIORITY, 'passive_failure_probability', 'passive_expected_failure_cost',
                  'myopic_one_period', 'one_shot_then_passive', 'optimal_continuation_advantage')


def build_policy(name, policy_seed=0):
    if name not in POLICIES: raise ValueError(name)
    def policy(problem,state,t):
        elig=problem.eligible(state,t)
        if name=='never_active' or problem.capacity==0: return ()
        if name=='random_feasible':
            # Fixed seeded permutation per epoch, independent of resolution RNG and call order.
            order=list(range(problem.n));random.Random(policy_seed*1009+t).shuffle(order)
            allowed=set(elig)
            return tuple(i for i in order if i in allowed)[:problem.capacity]
        if name=='fcfs_cohort_order': return tuple(sorted(elig))[:problem.capacity]
        if name=='earliest_deadline':
            return tuple(sorted(elig,key=lambda i:(problem.jobs[i].slack-t,i)))[:problem.capacity]
        if name=='oldest_dwell':
            return tuple(sorted(elig,key=lambda i:(-(problem.jobs[i].age+t),i)))[:problem.capacity]
        scores={i:numeric_score(name,problem.jobs[i].model,problem.jobs[i].age+t,problem.jobs[i].slack-t) for i in elig}
        def admit(i):
            j=problem.jobs[i];m=j.model;a=j.age+t;l=j.slack-t
            if name==PRIORITY: return score_record(m,a,l)['base_strict_active']
            if name in BENEFIT_POLICIES: return benefit(m,a,l,name)[1]>0
            return scores[i]>0
        return tuple(sorted((i for i in elig if admit(i)),key=lambda i:(-scores[i],i)))[:problem.capacity]
    return policy


def clear_caches():
    score_record.cache_clear();passive_failure.cache_clear();numeric_score.cache_clear();boundary.cache_clear();benefit.cache_clear()
