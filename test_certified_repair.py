"""Targeted bounded regressions; authorization fixtures exist only in memory."""
import math,sys,unittest
from pathlib import Path
from fractions import Fraction as F
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from m0 import M0
from d1_gate_policies import PRIORITY,score_record,build_policy
from capacity_dp import Shipment,CapacityProblem
from certified_bellman import base_certificate,certify,inputs
from repair_evidence import independent_advantage
import d1_gate as gate

class CertifiedRepairTests(unittest.TestCase):
    def check_case(self,p0,p1,c,expected,slack=1,K=100):
        m=M0(lambda a:p0,lambda a:p1,c,K)
        exact=independent_advantage(inputs(m,0,slack),K,F(float(c)))
        self.assertEqual((exact>0)-(exact<0),expected)
        self.assertEqual(base_certificate(m,0,slack)['sign'],expected)
        self.assertEqual(m.solve(0,slack)[1],int(expected>0))
        row=score_record(m,0,slack)
        self.assertEqual(row['base_strict_active'],expected>0)
        self.assertFalse(row['ulp_fallback'])
        problem=CapacityProblem([Shipment(m,0,slack)],1)
        self.assertEqual(build_policy(PRIORITY)(problem,problem.base_state,0),(0,) if expected>0 else ())
        return m,row

    def test_professor_false_active(self):
        m,row=self.check_case(.28,.34,6,-1)
        self.assertEqual(independent_advantage(inputs(m,0,1),100,F(6)),F(-1,4503599627370496))
        self.assertEqual(row['base_certificate']['method'],'exact_rational')

    def test_genuine_binary64_positive(self):
        m,row=self.check_case(.1,.2,10,1)
        self.assertEqual(independent_advantage(inputs(m,0,1),100,F(10)),F(5,9007199254740992))
        self.assertEqual(row['base_certificate']['method'],'exact_rational')

    def test_adjacent_costs_and_exact_tie(self):
        for c,sign in [(math.nextafter(50.,-math.inf),1),(50.,0),(math.nextafter(50.,math.inf),-1)]:
            with self.subTest(c=c): self.check_case(0.,.5,c,sign)

    def test_multiperiod_exact_ties(self):
        self.check_case(.25,.5,12.5,1,slack=2) # V(1)=62.5 -> advantage 3.125
        self.check_case(0.,.5,0.,0,slack=2,K=0)
        m=M0(lambda a:0.,lambda a:.5 if a==0 else 1.,0.,100.)
        self.assertEqual(m.solve(0,2)[1],0)
        self.assertEqual(score_record(m,0,2)['status'],'empty_strict_active_region_zero_endpoint')

    def test_charge_and_subsidy_exact_input_convention(self):
        m=M0(lambda a:0.,lambda a:.5,50.,100.)
        self.assertEqual(m.solve(0,1,charge=-2.**-52)[1],1)
        self.assertEqual(m.solve(0,1,charge=2.**-52)[1],0)
        self.assertEqual(m.solve(0,1,passive_subsidy=-2.**-52)[1],1)
        self.assertEqual(m.solve(0,1,passive_subsidy=2.**-52)[1],0)

    def test_certificates_against_independent_exact_recursion(self):
        h=((.28,.34),(.2,.5),(.75,.875),(.125,.25))
        for n in range(1,len(h)+1):
            for k in (0.,6.,math.nextafter(6.,-math.inf),10.,100.,-150.):
                exact=independent_advantage(h[:n],100,F(k))
                r=certify(h[:n],100,0,effective=k)
                self.assertEqual(r['sign'],(exact>0)-(exact<0))
                if r['bounds'] is not None:
                    self.assertLessEqual(F(r['bounds'][0]),exact)
                    self.assertLessEqual(exact,F(r['bounds'][1]))

    def test_exact_endpoint_false_passive_regression(self):
        m=M0(lambda a:.28,lambda a:.34,6,100)
        row=score_record(m,0,1);h=inputs(m,0,1)
        self.assertGreater(independent_advantage(h,100,F(row['lower'])),0)
        self.assertLessEqual(independent_advantage(h,100,F(row['upper'])),0)
        self.assertLessEqual(F(row['upper'])-F(row['lower']),F(1e-9))
        # A rounded-down mathematical upper bound can still be active.
        m=M0(lambda a:.1,lambda a:.2,10,100)
        self.assertGreater(independent_advantage(inputs(m,0,1),100,F(10)),0)
        r=score_record(m,0,1)
        self.assertTrue(r['upper_bound_roundoff_adjustment'])
        self.assertLessEqual(independent_advantage(inputs(m,0,1),100,F(r['upper'])),0)

    def test_negative_authorization_checks(self):
        identity={'git_commit':'source-fixture','source_sha256':{'m0.py':'hash-fixture'}}
        plan=dict(identity)
        manifest=dict(identity,status='PASS: bounded verification only; no pilot executed',output_sha256={'fixture-output':'output-hash'})
        approval=dict(decision='APPROVE_BOUNDED_PILOT',plan_sha256='plan-hash',source_commit='source-fixture',reviewer='Neelesh',approval_reference='IN-MEMORY NEGATIVE TEST ONLY',approval_date='2000-01-01',full_study_authorized=False)
        cases=[('wrong decision',{'decision':'REVISE'}, {}, {}, {},'PI approval'),
               ('wrong plan hash',{'plan_sha256':'stale'}, {}, {}, {},'PI approval'),
               ('wrong source approval',{'source_commit':'stale'}, {}, {}, {},'PI approval'),
               ('missing reviewer',{'reviewer':''}, {}, {}, {},'actual PI'),
               ('future date',{'approval_date':'9999-01-01'}, {}, {}, {},'future'),
               ('full study',{'full_study_authorized':True}, {}, {}, {},'full study'),
               ('stale source',{}, {}, {}, {'source_sha256':{'m0.py':'changed'}},'source/config'),
               ('different plan source',{}, {'git_commit':'other'}, {}, {},'same committed'),
               ('failed verification',{}, {}, {'status':'FAILED'}, {},'verification not passed'),
               ('tampered evidence',{}, {}, {'output_sha256':{'fixture-output':'wrong'}}, {},'outputs changed')]
        with self.assertRaisesRegex(ValueError,'approval'):gate.approval_check(None)
        for name,aa,pp,vv,ii,msg in cases:
            with self.subTest(name=name):
                p=dict(plan,**pp);v=dict(manifest,**vv);a=dict(approval,**aa);i=dict(identity,**ii)
                def fake_load(path):
                    if path==gate.PLAN:return p
                    if path==gate.EVID/'verification_manifest.json':return v
                    return a
                def fake_digest(path):return 'plan-hash' if path==gate.PLAN else 'output-hash'
                with patch.object(gate,'load',side_effect=fake_load),patch.object(gate,'digest',side_effect=fake_digest),patch.object(gate,'source_identity',return_value=i),patch.object(gate,'make_plan',return_value=p):
                    with self.assertRaisesRegex(ValueError,msg):gate.approval_check('memory-fixture-never-written')

if __name__=='__main__':unittest.main()
