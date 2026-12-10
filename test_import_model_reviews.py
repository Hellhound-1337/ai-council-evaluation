import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import import_model_reviews as v

EVIDENCE={'schema':v.EVIDENCE,'cases':[
 {'id':'x01','query':'Fictional CONTROL answer?', 'sources':{'approved':'FINAL tally 8','copy':'Copied from elsewhere'}},
 {'id':'x02','query':'Fictional CONTROL missing datum?', 'sources':{'approved':'No value listed'}}]}
KEY={'x01':{'value':8,'cite':'approved'},'x02':{'value':None,'cite':None}}
PB=v.canonical(EVIDENCE)
KB=v.canonical(KEY)

def row(task='seat-a',model='synthetic-a',classification=v.CONTROL,provider='fictional',replies=None):
    return v.canonical({'schema':v.REVIEW,'classification':classification,
           'packet_sha256':v.digest(PB),'task':task,'configured_model':model,'provider':provider,
           'receipt_scope':'operator-recorded','responses':(KEY if replies is None else replies)})

class ImportedReviewControls(unittest.TestCase):
    def test_typed_original_score_and_single_predeclared(self):
        wrong={'x01':{'value':8,'cite':'copy'},'x02':{'value':17,'cite':'invented'}}
        frozen=v.canonical(v.freeze(PB,row(),row('seat-b','synthetic-b',replies=wrong)))
        out=v.analyze(PB,frozen,v.digest(frozen),KB,v.digest(KB))
        self.assertEqual(out['classification'],v.CONTROL)
        self.assertEqual(out['strategies']['predeclared_single']['points'],6)
        self.assertEqual(out['strategies']['second_single']['points'],2)
        self.assertEqual(out['strategies']['agreement_or_abstention']['points'],3)
        self.assertEqual(out['cases'][1]['uncited_or_unknown_answer_sources'],[2])
        self.assertEqual(out['positions_checked'],2)
        self.assertFalse(out['provider_cryptographic_attestation'])
        self.assertFalse(out['statistical_independence_claimed'])

    def test_mirrored_and_model_configuration_ambiguity_refused(self):
        with self.assertRaisesRegex(ValueError,'Separate task'):
            v.freeze(PB,row(),row())
        a=row('seat-a','configured-a',v.ATTEST,'vendor')
        b=row('seat-b','configured-a',v.ATTEST,'vendor')
        with self.assertRaisesRegex(ValueError,'Distinct configured model'):
            v.freeze(PB,a,b)
        with self.assertRaisesRegex(ValueError,'control'):
            v.freeze(PB,a,row('seat-b','synthetic-b'))

    def test_detached_bad_seal_stops_before_reference_read(self):
        with TemporaryDirectory() as d:
            root=Path(d)
            paths={k:root/k for k in ['packet','first','second','seal','key','output']}
            paths['packet'].write_bytes(PB)
            first,second=row(),row('seat-b','synthetic-b')
            raw=v.canonical(v.freeze(PB,first,second))
            paths['seal'].write_bytes(raw+b'\n')
            real=v.read
            seen=[]
            def watched(p):
                seen.append(p.name)
                if p==paths['key']:raise AssertionError('reference opened early')
                return real(p)
            with patch.object(v,'read',side_effect=watched):
                with patch('sys.stderr',io.StringIO()):
                    with self.assertRaises(SystemExit):
                        v.main(['score','--packet',str(paths['packet']),'--seal',str(paths['seal']),
                                '--labels',str(paths['key']),'--output',str(paths['output']),
                                '--seal-sha256',v.digest(raw),'--labels-sha256',v.digest(KB)])
            self.assertEqual(seen,['packet','seal'])
            self.assertFalse(paths['output'].exists())
