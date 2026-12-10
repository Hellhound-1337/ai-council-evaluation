import csv,io,json,subprocess,sys,unittest
import council_operator as x
def cli(*args):return subprocess.run([sys.executable,'-B','council_operator.py',*args],capture_output=True)
class Operator(unittest.TestCase):
    def test_known_counts_and_dissent(self):
        p=cli();self.assertEqual(p.returncode,0,p.stderr)
        d=json.loads(p.stdout)
        by={s['scenario']:s for s in d['scenarios']}
        self.assertEqual([by[s]['coverage']['numerator'] for s in x.SCENARIOS],[4,3,4])
        self.assertEqual([by[s]['selective_error']['numerator'] for s in x.SCENARIOS],[1,1,1])
        self.assertEqual([by[s]['coverage']['rate'] for s in x.SCENARIOS],[.5,.375,.5])
        self.assertTrue(all(s['confidence_interval'] is None for s in by.values()))
        a={r['case']:r for r in d['per_case']}
        self.assertTrue(a['fern-03']['changed_decision'])
        self.assertTrue(a['fern-07']['changed_decision'])
        self.assertEqual(by['mirrored']['cases'][7]['decision']['value'],35)  # shared wrong answers remain wrong
    def test_role_and_sources_controls(self):
        no=json.loads(cli('--remove-source','A').stdout)
        self.assertTrue(all(r['coverage']['numerator']==0 and r['selective_error']['rate'] is None for r in no['scenarios']))
        n=json.loads(cli('--scenario','mirrored','--disable-role','reader').stdout)
        self.assertEqual(n['scenarios'][0]['cases'][0]['votes'][1]['status'],'role-unavailable')
        self.assertEqual(n['scenarios'][0]['coverage']['numerator'],0)
        n=json.loads(cli('--scenario','independent','--quorum','3').stdout)
        self.assertEqual(n['scenarios'][0]['coverage']['numerator'],2)
    def test_selection_error_recovery_and_byte_stability(self):
        for args in [('--group','reader=w'),('--group','verifier=g2'),('--disable-role','reader','--disable-role','reader')]:
            out=cli(*args);self.assertEqual(out.returncode,2);self.assertFalse(out.stdout)
        self.assertEqual(cli().stdout,cli().stdout)
        a=cli('--format','csv');self.assertEqual(a.stdout,cli('--format','csv').stdout)
        self.assertEqual(len(list(csv.DictReader(io.StringIO(a.stdout.decode())))),24)
        self.assertEqual(cli('--scenario','independent','--group','verifier=g2').returncode,0)
