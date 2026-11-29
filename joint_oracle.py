"""Independent small-N contingent joint-action enumeration.

State is a bitmask of unresolved jobs, not the solver's status tuple.
Deadline penalties are posted at the next node, not on transition edges.
Enumerates every binary action and success mask, including idle actions.
No production transition, action-set, eligibility, or DP routines are used.
"""
from functools import lru_cache
from math import fsum, prod


def oracle(problem, *, cache=False):
    jobs=problem.jobs
    n=len(jobs)
    if n>4 or max(j.slack for j in jobs)>5:
        raise ValueError('oracle limited to N<=4, horizon<=5')
    calls=0
    def rec(t, unresolved):
        nonlocal calls
        calls+=1
        expired=[i for i,j in enumerate(jobs) if unresolved & (1<<i) and t>=j.slack]
        penalty=fsum(jobs[i].model.K for i in expired)
        live=unresolved-sum(1<<i for i in expired)
        if not live:
            return penalty, ()
        vals=[]
        ids=[i for i in range(n) if live & (1<<i)]
        for action in range(1<<n):
            if action & ~live or action.bit_count()>problem.capacity:
                continue
            selected=tuple(i for i in ids if action & (1<<i))
            ps={i:float((jobs[i].model.p1 if action & (1<<i) else jobs[i].model.p0)(jobs[i].age+t)) for i in ids}
            terms=[]
            for success in range(1<<n):
                if success & ~live:
                    continue
                p=prod(ps[i] if success & (1<<i) else 1-ps[i] for i in ids)
                if p:
                    terms.append(p*visit(t+1,live^success)[0])
            vals.append((penalty+fsum([*(jobs[i].model.c for i in selected),*terms]),selected))
        return min(vals,key=lambda row:(row[0],len(row[1]),row[1]))
    visit=lru_cache(None)(rec) if cache else rec
    v,first=visit(0,(1<<n)-1)
    return {'value':v,'initial_action':list(first),'nodes':calls,'memoized':cache}
