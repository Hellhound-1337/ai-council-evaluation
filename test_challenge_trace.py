from pathlib import Path
import json,subprocess,sys,tempfile,unittest
from challenge_trace import trace

class Review(unittest.TestCase):
    def test_rebuttal_and_public_record(self):
        x=trace('cobalt-count','declared',2)
        self.assertEqual(x['decision_value'],12)
        self.assertEqual(x['decision_evidence'],['A','B'])
        self.assertEqual(x['steps'][0]['proposal']['value'],17)
        self.assertEqual(x['steps'][0]['challenge'],'source-contradicts-claim')
        self.assertEqual(x['steps'][0]['rebuttal_check'],'source-supports-claim')
        self.assertEqual(x['source_group_votes'],{'g1':12,'g2':12})
    def test_disagreement_distinct_from_quorum(self):
        self.assertEqual(trace('moss-count','declared',2)['reason'],'between-group-disagreement')
        self.assertEqual(trace('moss-count','shared-audit',2)['reason'],'within-group-conflict')
        x=trace('moss-count','declared',3)
        self.assertTrue(x['dissent']);self.assertIsNone(x['decision_value'])
    def test_provenance_and_missing(self):
        self.assertEqual(trace('opal-count','shared-audit',2)['source_group_votes'],{'g1':8})
        self.assertIsNone(trace('opal-count','shared-audit',2)['decision_value'])
        self.assertEqual(trace('opal-count','without-audit',2)['steps'][-1]['challenge'],'source-unavailable')
        self.assertEqual(trace('reed-count','declared',2)['steps'][-1]['challenge'],'source-has-no-number')
    def test_separate_optional_truth(self):
        def cli(*args):
            return subprocess.run([sys.executable,'-B','challenge_trace.py',*args],capture_output=True,text=True,check=True).stdout
        unscored=json.loads(cli());self.assertNotIn('evaluation',unscored)
        scored=json.loads(cli('--score')); ev=scored.pop('evaluation')
        self.assertEqual(scored,unscored)
        self.assertEqual([x['answered'] for x in ev['by_scenario'].values()],[2,0,0])
        self.assertEqual(ev['by_scenario']['declared']['correct_answered'],2)
