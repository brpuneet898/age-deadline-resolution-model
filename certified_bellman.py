"""Binary64-input Bellman sign certificates (outward intervals, exact fallback).

Each evaluated hazard, c, K, charge and subsidy is interpreted as its exact
binary64 rational. Addition of c and charge is mathematical addition, not a
new rounded input. A direct effective-cost k is a separate binary64 input.
Hazards must be deterministic functions of age. No tolerance decides admission.
"""
from fractions import Fraction
from math import nextafter, inf, isfinite
from functools import lru_cache


def F(x):
    return Fraction.from_float(float(x))


def down(x): return nextafter(x, -inf)
def up(x): return nextafter(x, inf)
def point(x): return (float(x), float(x))
def add(a,b): return (down(a[0]+b[0]), up(a[1]+b[1]))
def neg(a): return (-a[1],-a[0])
def sub(a,b): return add(a,neg(b))
def mul(a,b):
    xs=[x*y for x in a for y in b]
    if not all(isfinite(x) for x in xs): raise ArithmeticError('interval overflow')
    return down(min(xs)),up(max(xs))
def minimum(a,b): return min(a[0],b[0]),min(a[1],b[1])


def inputs(model,age,slack):
    return tuple(model.hazards(a) for a in range(age,age+slack))


def exact_q(hazards,K,c,charge=0.,subsidy=0.,effective=None):
    """Exact backwards recursion on the already evaluated input snapshot."""
    k=F(c)+F(charge) if effective is None else F(effective)
    s=F(subsidy);v=F(K)
    q0=q1=v
    for p0,p1 in reversed(hazards):
        q0=(1-F(p0))*v-s
        q1=(1-F(p1))*v+k
        v=min(q0,q1)
    return q0,q1


def certify(hazards,K,c,charge=0.,subsidy=0.,effective=None):
    if not hazards:
        return dict(q0=float(K),q1=float(K),sign=0,residual=0.,method='terminal',bounds=[0.,0.])
    bounds=None
    try:
        k=add(point(c),point(charge)) if effective is None else point(effective)
        s=point(subsidy);v=point(K)
        # Nominal values are for reporting, never the admission decision.
        kn=float(c)+float(charge) if effective is None else float(effective)
        vn=float(K)
        for p0,p1 in reversed(hazards):
            q0=sub(mul(sub(point(1.),point(p0)),v),s)
            q1=add(mul(sub(point(1.),point(p1)),v),k)
            v=minimum(q0,q1)
            n0=(1-p0)*vn-float(subsidy);n1=(1-p1)*vn+kn
            vn=min(n0,n1)
        lo,hi=sub(q0,q1)
        if not all(isfinite(x) for x in (lo,hi,n0,n1)): raise ArithmeticError('nonfinite interval')
        bounds=[lo,hi]
        if lo>0 or hi<0:
            sign=1 if lo>0 else -1
            residual=n0-n1
            if not lo<=residual<=hi: residual=lo if sign>0 else hi
            return dict(q0=n0,q1=n1,sign=sign,residual=residual,method='outward_binary64_interval',bounds=bounds)
    except ArithmeticError:
        pass
    q0,q1=exact_q(hazards,K,c,charge,subsidy,effective)
    r=q0-q1
    return dict(q0=float(q0),q1=float(q1),sign=(r>0)-(r<0),residual=float(r),
                method='exact_rational',bounds=bounds,exact_residual=str(r))


def base_certificate(model,age,slack,charge=0.,subsidy=0.):
    return certify(inputs(model,age,slack),model.K,model.c,charge,subsidy)


@lru_cache(maxsize=100000)
def boundary(model,age,slack,tol=1e-9):
    if not isfinite(tol) or tol<=0: raise ValueError('positive finite tolerance required')
    h=inputs(model,age,slack)
    base=certify(h,model.K,model.c)
    common=dict(age=age,slack=slack,c=model.c,K=model.K,base_q0=base['q0'],base_q1=base['q1'],
                base_residual=base['residual'],base_strict_active=slack>0 and base['sign']>0,
                base_certificate=base,hazard_hex=[[p.hex() for p in pair] for pair in h],
                ulp_fallback=False)
    if not h:
        return dict(common,status='terminal_no_decision',lower=None,upper=None,width=None,
                    residual_lower=None,residual_upper=None,residual_estimate=None,estimate=0.,score=0.,iterations=0)
    def cert(k): return certify(h,model.K,model.c,effective=k)
    zero=cert(0.);p0,p1=h[0]
    bound=(p1-p0)*float(model.K)
    bcert=cert(bound)
    lo=0.;hi=bound;iterations=0
    if zero['sign']<=0:
        status='zero_gain' if p1==p0 else 'zero_penalty' if model.K==0 else 'empty_strict_active_region_zero_endpoint'
        lo=hi=est=0.
        lc=hc=ec=zero
    else:
        status='strict_active_boundary_bracket'
        lc=zero;hc=bcert
        if hc['sign']>0:
            # K is an exact safe upper bound for k>=0; not a fabricated residual.
            hi=float(model.K);hc=cert(hi)
        if hc['sign']>0: raise ArithmeticError('no certified passive upper endpoint')
        while F(hi)-F(lo)>F(tol):
            mid=lo+(hi-lo)/2
            if mid==lo or mid==hi or iterations>=200:
                raise ArithmeticError('cannot reach requested bracket tolerance on binary64 grid')
            mc=cert(mid)
            if mc['sign']>0: lo,lc=mid,mc
            else: hi,hc=mid,mc
            iterations+=1
        if lc['sign']<=0 or hc['sign']>0: raise ArithmeticError('invalid certified bracket')
        est=lo+(hi-lo)/2;ec=cert(est)
    # Ranking uses the certified passive upper endpoint (upward error <= tolerance
    # under the restricted nesting property). Admission is a separate exact sign.
    score=hi-float(model.c) if common['base_strict_active'] else 0.
    if common['base_strict_active'] and not score>0:
        raise ArithmeticError('base active but not below certified upper endpoint')
    return dict(common,status=status,lower=lo,upper=hi,width=hi-lo,
                residual_lower=lc['residual'],residual_upper=hc['residual'],residual_estimate=ec['residual'],
                lower_certificate=lc,upper_certificate=hc,estimate_certificate=ec,
                theoretical_upper_bound=bound,residual_at_theoretical_upper=bcert['residual'],
                residual_at_zero=zero['residual'],residual_at_domain_midpoint=cert(bound/2)['residual'],
                upper_bound_roundoff_adjustment=bcert['sign']>0,estimate=est,score=score,iterations=iterations)
