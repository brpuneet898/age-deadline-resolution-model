# D1 theorem status and proof-obligation ledger

| Statement | Status | Evidence / next step |
|---|---|---|
| Single-shipment Bellman timing and implementation | Computationally verified within tests | `m0.py`, `verify.py`, `tests/test_m0.py` |
| Restricted positive-effective-cost passive-set nesting | Derivation checked; **awaiting PI mathematical validation** | Section 2; `verify_corrections.py` |
| Zero effective cost endpoint | Separate derivation/diagnostic; **awaiting PI mathematical validation** | Section 3 |
| Unrestricted real-charge passive-set nesting | False in general | Explicit analytic counterexample, Section 4 |
| Unresolved-only passive-subsidy indexability | **Awaiting PI mathematical validation**; no equivalence asserted | Section 5 |
| Age monotonicity / threshold and slack nesting | **Awaiting PI mathematical validation** under explicit hazard assumptions; no general claim | Section 6 |
| Joint exact DP under independent outcomes | Bounded computational verification | Independent joint oracle and N=2/3/4 evidence |
| Optimality of critical-cost priority under joint capacity | False in general | Explicit two-job example, Section 7 |
| 432-cell study design and transportation effectiveness | Not established; study blocked | Section 8 |

## 1. Timing and Bellman terms

At the start of an interval, a shipment is unresolved at age a and remaining slack l>0. Choose u in {0,1}; pay activation cost k for u=1. Resolution occurs in that interval with probability p_u(a). If resolution succeeds the shipment exits and continuation cost is zero. Otherwise age advances, slack decreases by one; terminal unresolved cost K is charged once at l=0. Success during the last interval is timely. Assumptions: finite horizon, 0<=p0<=p1<=1, K>=0, base c>=0, fixed hazards independent of k, no other costs in this charge-only model. Tie: passive; terminal is no decision, represented by action 0 in code.

V_k(a,0)=K; Q0=(1-p0(a)) V_k(a+1,l-1); Q1=k+(1-p1(a)) V_k(a+1,l-1); V_k=min(Q0,Q1). The difference Q1-Q0=k-delta(a)V_k(a+1,l-1), delta=p1-p0. Active iff Q1<Q0; equality passive. In `m0.py`, `charge=lambda=k-c`, `passive_subsidy=0`. `solve` and `action_values` use exactly these terms.

## 2. Restricted k>0 argument (PI review pending)

For any fixed admissible continuation policy pi, A_pi is the expected number of activations until resolution/deadline; F_pi is its probability of terminal failure. Both are nonnegative, independent of k for fixed pi, and finite. The deterministic unresolved-path sequences suffice: the only continuing single-job history is nonresolution; randomization cannot improve a finite minimum. Thus

    V_k(a+1,l-1) = min_pi (k A_pi + K F_pi)
    V_k(a+1,l-1)/k = min_pi (A_pi + (K/k) F_pi), k>0.

Each term is nonincreasing in k, hence so is its pointwise minimum over the fixed admissible set. If passive at k0>0, delta V_k0/k0<=1. Nonnegative delta and the ratio monotonicity imply delta V_k/k<=1 for every k>=k0. Active iff delta V_k/k>1. The all-passive comparator has cost K times a survival probability <=K, and nonnegative costs imply 0<=V_k<=K. In particular k>=delta K implies passive (including equality). This argument gives restricted positive-cost passive-set nesting, not a global real-charge Whittle theorem or a joint capacity optimality result.

`verify_corrections.py::restricted` independently enumerates action sequences and computes A and F, checks Q terms, monotone ratios, passive nesting, upper bound, ties and terminal values on a fixed seeded grid. Floating-point comparisons use 1e-10 absolute tolerance for independent values and rearranged inequality; direct Q comparison determines ties. Numerical grid tests do not prove the universal statement.

## 3. k=0 is separate (no division)

At k=0, V_0>=0 and Q1-Q0=-delta V_0. Active iff delta V_0>0. If delta=0 or K=0, passive follows. If delta>0 and K>0 but continuation V_0=0, the finite optimal continuation has zero terminal failure. With age-only hazards and deterministic unresolved progression, its survival product must contain a zero factor: some p_u=1. All-passive until that interval and at most one activation there gives zero failure and expected activation count <=1, hence V_k<=k for k>0. Since delta<=1, the current state remains passive. This endpoint argument is separate from the ratio proof and awaits PI review; `critical_cost` uses the zero-cost active check to bracket a threshold. It assumes the exact finite M0 model, not arbitrary history-dependent hazards. At l=0 no decision exists.

## 4. Unrestricted counterexample

K=100, c=8 (only sets lambda=k-8), p0(a)=0, p1(0)=1, p1(a>=1)=0; starting (0,3). In the two later intervals activation never resolves, so V_k(1,2)=100+2 min(0,k). At (0,3), Q0=V_k(1,2), Q1=k. For k<0, Q1<Q0 iff k> -100. For k>=0, Q1<Q0 iff k<100. Therefore passive on k<=-100, active on -100<k<100, passive on k>=100. Both boundary ties passive.

| k | lambda | V(1,2)=Q0 | Q1 | V(0,3) | action |
|---:|---:|---:|---:|---:|---|
| -150 | -158 | -200 | -150 | -200 | passive |
| -100 | -108 | -100 | -100 | -100 | passive (tie) |
| -50 | -58 | 0 | -50 | -50 | active |
| 0 | -8 | 100 | 0 | 0 | active |
| 99 | 91 | 100 | 99 | 99 | active |
| 100 | 92 | 100 | 100 | 100 | passive (tie) |
| 150 | 142 | 100 | 150 | 100 | passive |

Negative effective k is essential to this reversal: negative activation payments make remaining unresolved profitable. Negative lambda alone need not imply negative k. On k>0 the passive set is nested in this example; it does not contradict Section 2. Computed and independent exhaustive values in `results/negative_charge_counterexample.json` and `evidence/corrections_verification.json`.

## 5. Separate subsidy and capacity relaxation

For an unresolved-only passive subsidy s, Q0=-s+(1-p0)V_s, Q1=c+(1-p1)V_s, terminal V_s=K; no subsidy is collected after completion or at zero slack. This is not generally equivalent to a charge k=c+s plus a state-independent constant because the number of unresolved intervals is policy-dependent. `m0.py` rejects simultaneous nonzero charge and subsidy. For the at-most-B per-epoch capacity constraint, nonnegative multipliers lambda_t yield Lagrangian sum of activation charges c+lambda_t minus the constant sum_t lambda_t B (assuming the constraint at each modeled epoch). Fixed lambda gives the isolated constant-charge subproblem; general time-dependent multipliers are different. This is a relaxation, not an unrestricted Whittle theorem. Resolved/terminal jobs are not arms eligible for intervention or passive-subsidy collection.

## 6. Structural statements not established

p1>=p0 is enough for the restricted argument, not a general age or slack threshold. Any stronger age-monotonicity, switching structure, slack nesting or index interpretation needs precisely specified hazard and penalty assumptions and PI proof. `counterexample_search.py` preserves a finite age-upper-set violation search. Do not infer general claims from example trajectories. `critical_cost` bisection returns a numerical boundary for the isolated model; not a theorem about joint ranking. `policies.py` subtracts c and uses strict Q comparison to guard approximation-induced tie errors.

## 7. Joint capacity counterexample (corrected heuristic)

Two unresolved jobs, B=1, age 0, independent outcomes. A: slack 1, p0=0,p1=1,c=8,K=40. B: slack 2,p0=0,p1=.5,c=1,K=100 (constant hazards). A's isolated critical total cost is 40, net 32; B's is 50, net 49. Heuristic selects B first, leaving A to fail. Its cost = 40+1+.5(1+50)=66.5. Optimal selects A first, B next, cost = 8+1+50=59. Idle first is no better (A fails and B has one chance). Positive gap 7.5, despite correct admission. The independent oracle enumerates all feasible binary actions and outcome masks with different state representation and deadline accounting. For randomized N=2 cases it uses uncached action-tree recursion, N=3/4 uses independent memoization; comparisons are limited to small N/horizons. Independent Bernoulli outcomes are assumed. No inference of operational optimality.

## 8. Design and governance

The seven illustrative factor levels in `scenario_grid.py` multiply to 432. This does not establish charter correspondence. The five prior pilot cells vary only a subset of factors and are for debugging, not study inference. Do not run 432*500 until the PI approves a charter mapping, corrected policy, pilot design/quality checks, seeds and replication/precision targets. No FedEx confidential material, observational causal analysis or operational validation is included. Maintain CONDITIONAL GO for debugging only. All remaining mathematical wording and proof obligations are awaiting PI mathematical validation.
