import sys,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from verify_corrections import regression,restricted,unrestricted,joint
from simulation import run
from m0 import M0
from policies import critical_excess,build_policy
from capacity_dp import Shipment, CapacityProblem

class CorrectionsTests(unittest.TestCase):
    def test_professor_regression_and_net_ranking(self):
        self.assertEqual(regression()[0]['expected_cost'],90)
    def test_bisection_roundoff_admission(self):
        m=M0(lambda a:0.,lambda a:.5,50.-1e-12,100.)
        self.assertGreater(critical_excess(m,0,1),0)
        m=M0(lambda a:0.,lambda a:.5,50.,100.)
        self.assertEqual(critical_excess(m,0,1),0)
        m=M0(lambda a:0.,lambda a:.5,50.+1e-12,100.)
        self.assertEqual(critical_excess(m,0,1),0)
    def test_restricted_boundaries(self):
        self.assertGreater(restricted()['positive_state_charge_checks'],4000)
    def test_unrestricted_negative_charge(self):
        self.assertEqual([r['action'] for r in unrestricted()],[0,0,1,1,1,0,0])
    def test_independent_joint_oracle_and_feasibility(self):
        result=joint()
        self.assertLess(result['max_abs_error'],1e-10)
        self.assertGreater(result['suboptimal_case_count'],0)
        self.assertEqual(result['case_count'],85)
    def test_full_study_blocked_without_writing(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'blocked.csv'
            for reps,scenarios in [(500,432),(10,432),(500,2),(10,None)]:
                with self.assertRaises(ValueError):run(reps,scenarios,3,123,str(p))
                self.assertFalse(p.exists())
    def test_idle_even_with_capacity(self):
        m=M0(lambda a:0.,lambda a:.5,60.,100.)
        p=CapacityProblem([Shipment(m,0,1),Shipment(m,0,1)],2)
        self.assertEqual(build_policy('critical_cost')(p,p.base_state,0),())
        self.assertEqual(p.evaluate_policy(build_policy('critical_cost'))['value'],200.)
if __name__=='__main__':unittest.main()
