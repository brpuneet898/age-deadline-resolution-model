"""D1 v1 active policy definitions. Historical policies.py is NOT used by the new pilot."""
from functools import lru_cache
from math import prod, ulp, isfinite
import random

PRIORITY = 'critical_cost_heuristic'
POLICIES = (PRIORITY, 'passive_failure_probability', 'passive_expected_failure_cost',
            'earliest_deadline', 'oldest_dwell', 'random_feasible', 'fcfs_cohort_order',
            'myopic_one_period', 'one_shot_then_passive', 'optimal_continuation_advantage', 'never_active')
TOL = 1e-9


def effective_q(model, age, slack, k):
    """Evaluate the effective TOTAL cost directly; avoid c+(k-c) cancellation."""
    if slack < 1 or not isfinite(k) or k < 0:
        raise ValueError('positive slack and finite nonnegative effective cost required')
    v = float(model.K)
    for a in range(age+slack-1, age, -1):
        p0,p1 = model.hazards(a)
        v = min((1-p0)*v, k+(1-p1)*v)
    p0,p1 = model.hazards(age)
    return (1-p0)*v, k+(1-p1)*v


@lru_cache(maxsize=100000)
def score_record(model, age, slack):
    if slack < 0 or age < 0:
        raise ValueError('negative state')
    q0,q1 = model.action_values(age, slack)
    common = dict(age=age, slack=slack, c=model.c, K=model.K,
                  base_q0=q0, base_q1=q1, base_residual=q0-q1, base_strict_active=slack>0 and q1<q0)
    if slack == 0:
        return dict(common, status='terminal_no_decision', lower=None, upper=None,
                    residual_lower=None, residual_upper=None, residual_estimate=None,
                    width=None, estimate=0.0, score=0.0, ulp_fallback=False, iterations=0)
    p0,p1 = model.hazards(age)
    bound = (p1-p0)*model.K
    def residual(k):
        x,y = effective_q(model,age,slack,k)
        return x-y  # positive = strictly active
    r0 = residual(0.0)
    rb = residual(bound)
    lo,hi = 0.0,bound
    iterations = 0
    if r0 <= 0:
        status = ('zero_gain' if p1==p0 else 'zero_penalty' if model.K==0 else
                  'empty_strict_active_region_zero_endpoint')
        est = 0.0
        lo=hi=0.0
    else:
        # Upper bound is exact mathematically; handle a floating-point positive residual conservatively.
        if rb > 0:
            hi = model.K + max(1.0, abs(model.K)*1e-12)
        if not isfinite(hi) or residual(hi)>0:
            raise ArithmeticError('failed to bracket passive upper endpoint')
        status='strict_active_boundary_bracket'
        while hi-lo>TOL and iterations<100:
            mid=lo+(hi-lo)/2
            if mid==lo or mid==hi: break
            if residual(mid)>0: lo=mid
            else: hi=mid
            iterations+=1
        if hi-lo>TOL or residual(lo)<=0 or residual(hi)>0:
            raise ArithmeticError('invalid numerical boundary bracket')
        est=lo+(hi-lo)/2
    # Keep original direct Bellman base admission (not a test on an approximate root).
    excess=est-model.c
    fallback=common['base_strict_active'] and excess<=0
    score=(excess if excess>0 else ulp(float(model.c))) if common['base_strict_active'] else 0.0
    return dict(common,status=status,lower=lo,upper=hi,residual_lower=residual(lo),
                residual_upper=residual(hi),residual_estimate=residual(est),width=hi-lo,
                theoretical_upper_bound=bound,residual_at_theoretical_upper=rb,residual_at_zero=r0,
                residual_at_domain_midpoint=residual(bound/2),upper_bound_roundoff_adjustment=rb>0,
                estimate=est,score=score,ulp_fallback=fallback,iterations=iterations)


@lru_cache(maxsize=100000)
def passive_failure(model, age, slack):
    return prod(1-model.hazards(age+j)[0] for j in range(slack))


@lru_cache(maxsize=200000)
def numeric_score(name, model, age, slack):
    if name==PRIORITY: return score_record(model,age,slack)['score']
    if name=='passive_failure_probability': return passive_failure(model,age,slack)
    if name=='passive_expected_failure_cost': return model.K*passive_failure(model,age,slack)
    p0,p1=model.hazards(age)
    if name=='myopic_one_period': return (p1-p0)*model.K-model.c
    if name=='one_shot_then_passive': return (p1-p0)*model.K*passive_failure(model,age+1,slack-1)-model.c
    if name=='optimal_continuation_advantage':
        q0,q1=model.action_values(age,slack)
        return q0-q1
    raise ValueError(name)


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
        return tuple(sorted((i for i in elig if scores[i]>0),key=lambda i:(-scores[i],i)))[:problem.capacity]
    return policy


def clear_caches():
    score_record.cache_clear();passive_failure.cache_clear();numeric_score.cache_clear()
