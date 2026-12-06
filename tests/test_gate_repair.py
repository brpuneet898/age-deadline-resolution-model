"""Bounded deterministic unit tests; no new pilot trajectories are generated."""
import csv,json,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from m0 import M0
from capacity_dp import Shipment,CapacityProblem
from d1_gate_policies import (PRIORITY,POLICIES,build_policy,score_record,numeric_score,passive_failure)
from d1_gate import config,grid,select_pilot,seed,make_plan,model_for,reachable_states,report,FIELDS,approval_check

class GateRepairTests(unittest.TestCase):
    def test_primary_grid_and_pilot_coverage(self):
        c=config();rows=grid(c);cells=select_pilot(c,rows)
        self.assertEqual(len(rows),432);self.assertEqual(len(cells),12)
        self.assertEqual({s['N'] for s in rows},{100});self.assertEqual({s['K'] for s in rows},{100})
        self.assertEqual({s['B'] for s in rows},{5,20,50});self.assertEqual({s['c'] for s in rows},{1,5,20})
        self.assertEqual({s['initial_slack'] for s in rows},{2,5,10,20})
        self.assertEqual(len({(s['hazard_shape'],s['response_strength']) for s in cells}),12)
        self.assertFalse(c['full_study_authorized'])
    def test_seed_partition_and_plan(self):
        p=make_plan({'git_commit':'unit fixture','source_sha256':{}})
        self.assertEqual(len(set(p['pilot_seed_ids'])),600)
        self.assertEqual(p['reserved_final_seed_count'],216000)
        self.assertLess(max(p['pilot_seed_ids']),p['reserved_final_seed_min'])
        with self.assertRaises(ValueError):seed(config(),1,50)
        with self.assertRaises(ValueError):seed(config(),1,500,'final')
    def test_hazard_validity_and_reachable_states(self):
        c=config()
        for s in grid(c):
            m=model_for(s)
            for a,l in reachable_states(c,s):
                p0,p1=m.hazards(a);self.assertTrue(0<=p0<=p1<=1)
    def test_score_bracket_and_base_tie(self):
        for c in (0,49,50-1e-12,50,50+1e-12,60):
            m=M0(lambda a:0.,lambda a:.5,c,100)
            row=score_record(m,0,1)
            self.assertLessEqual(row['width'],1e-9);self.assertGreater(row['residual_lower'],0)
            self.assertLessEqual(row['residual_upper'],0);self.assertAlmostEqual(row['estimate'],50,places=8)
            self.assertEqual(row['score']>0,c<50)
    def test_degenerate_flat_tie_and_terminal(self):
        m=M0(lambda a:0.,lambda a:1.,0,100)
        r=score_record(m,0,2);self.assertEqual(r['status'],'empty_strict_active_region_zero_endpoint');self.assertEqual(r['score'],0)
        self.assertEqual(score_record(m,0,0)['status'],'terminal_no_decision')
        self.assertEqual(score_record(M0(lambda a:.5,lambda a:.5,0,100),0,1)['status'],'zero_gain')
        self.assertEqual(score_record(M0(lambda a:0,lambda a:1,0,0),0,1)['status'],'zero_penalty')
    def test_comparator_formula_distinctions(self):
        m=M0(lambda a:0.,lambda a:.5,1,100)
        self.assertEqual(passive_failure(m,0,2),1)
        self.assertEqual(numeric_score('passive_failure_probability',m,0,2),1)
        self.assertEqual(numeric_score('passive_expected_failure_cost',m,0,2),100)
        self.assertEqual(numeric_score('myopic_one_period',m,0,2),49)
        self.assertEqual(numeric_score('one_shot_then_passive',m,0,2),49)
        self.assertEqual(numeric_score('optimal_continuation_advantage',m,0,2),24.5)
        m=M0(lambda a:.5,lambda a:.75,1,100)
        self.assertEqual(numeric_score('myopic_one_period',m,0,2),24)
        self.assertEqual(numeric_score('one_shot_then_passive',m,0,2),11.5)
    def test_probability_and_cost_can_rank_differently(self):
        p=CapacityProblem([Shipment(M0(lambda a:.1,lambda a:.2,1,10),0,1),Shipment(M0(lambda a:.5,lambda a:.6,1,100),0,1)],1)
        self.assertEqual(build_policy('passive_failure_probability')(p,p.base_state,0),(0,))
        self.assertEqual(build_policy('passive_expected_failure_cost')(p,p.base_state,0),(1,))
    def test_ordering_random_feasibility_and_idle(self):
        m=M0(lambda a:0,lambda a:.5,60,100)
        p=CapacityProblem([Shipment(m,0,2),Shipment(m,7,2),Shipment(m,9,0),Shipment(m,1,1)],1)
        self.assertEqual(build_policy('oldest_dwell')(p,p.base_state,0),(1,))
        self.assertEqual(build_policy('fcfs_cohort_order')(p,p.base_state,0),(0,))
        self.assertEqual(build_policy('earliest_deadline')(p,p.base_state,0),(3,))
        self.assertEqual(build_policy(PRIORITY)(p,p.base_state,0),())
        q=build_policy('random_feasible',123)
        self.assertEqual(q(p,p.base_state,0),q(p,p.base_state,0))
        for name in POLICIES:
            chosen=build_policy(name,123)(p,p.base_state,0)
            self.assertLessEqual(len(chosen),1);self.assertNotIn(2,chosen)
            self.assertEqual(build_policy(name)(CapacityProblem(p.jobs,0),p.base_state,0),())
    def test_approval_missing_blocks(self):
        with self.assertRaisesRegex(ValueError,'approval'):approval_check(None)
    def test_complete_pairing_and_difference_sign(self):
        # Fabricated accounting rows solely to test the reporting code, never experimental evidence.
        c=config();s=select_pilot(c,grid(c))[0];sid=s['scenario_id'];p={'pilot_cells':[s],'replications_per_cell':50}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fake.csv';out=Path(d)/'report';rows=[]
            for r in range(50):
                z=seed(c,sid,r)
                for name in POLICIES:
                    failure=1 if name==PRIORITY else 2
                    rows.append(dict(scenario_id=sid,replication=r,seed=z,policy_seed=z+1000000000,N=100,policy=name,
                                     cost=100*failure,failures=failure,activations=0,capacity_violations=0,runtime_seconds=.001))
            def write(data):
                with path.open('w',newline='',encoding='utf8') as f:
                    w=csv.DictWriter(f,fieldnames=FIELDS);w.writeheader();w.writerows(data)
            write(rows);report(path,p,out);result=json.loads((out/'paired_report.json').read_text())
            self.assertTrue(result['complete_paired_rows']);self.assertEqual(result['raw_rows'],550)
            self.assertEqual(result['paired_comparisons'][0]['cost_per_shipment']['mean'],1)
            self.assertAlmostEqual(result['paired_comparisons'][0]['failure_rate']['mean'],.01)
            write(rows[:-1]);self.assertRaisesRegex(ValueError,'incomplete',report,path,p,out)
            write(rows+[rows[0]]);self.assertRaisesRegex(ValueError,'duplicate',report,path,p,out)
            bad=[dict(row) for row in rows];bad[0]['seed']+=1;write(bad)
            self.assertRaisesRegex(ValueError,'seed',report,path,p,out)

if __name__=='__main__': unittest.main()
