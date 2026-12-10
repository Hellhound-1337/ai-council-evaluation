from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import actual_review_summary as a
import operator_workspace as workspace

class ActualAggregateReview(unittest.TestCase):
    def test_actual_aggregate_explicit_limit_and_original_entry(self):
        r=a.load()
        self.assertEqual(r['points_uplift_vs_predeclared_single'],0)
        self.assertEqual(r['selection_counts'],{'agreement':7,'both_abstained':3,'disagreement_review':0})
        self.assertTrue(all(s['points']==30 and s['answered']==7 for s in r['strategies'].values()))
        self.assertFalse(r['statistical_independence'])
        self.assertIsNone(r['live_provider_latency'])
        out=a.page(r)
        self.assertIn('0 disagreements',out)
        self.assertIn('not measure disagreement calibration',out)
        self.assertNotIn('k01',out)
        self.assertIn('/actual-review',workspace.render_form())

    def test_missing_and_tampered_aggregate_fail_closed(self):
        with TemporaryDirectory() as d:
            p=Path(d)/'new.json'
            with self.assertRaisesRegex(ValueError,'unavailable'):
                a.load(p)
            p.write_bytes(a.FILE.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError,'fingerprint mismatch'):
                a.load(p)
