"""New authored typed controls. No prior held data or model calls."""
import unittest
import attended_packets as a
import corroboration_hint as hint

LINE='spares = 46'

def source(i,origin,text,up=()):
    return {'id':i,'lineage':origin,'text':text,'upstream':list(up)}

def scenario(mode='fresh'):
    alpha=source('rack','west','Workshop counted inventory\n'+LINE)
    conditions={
        'fresh':source('bay','east','Storeroom reconciliation log\n'+LINE),
        'copy':source('bay','east','Workshop counted inventory\r\n'+LINE+'  '),
        'upstream':source('bay','east','Storeroom reconciliation log\n'+LINE,('rack',)),
        'conflict':source('bay','east','Storeroom reconciliation log\nspares = 52'),
        'lookalike':source('bay','east','Storeroom reconciliation log\nprojected_spares = 46'),
        'ambiguous':source('bay','east','Storeroom reconciliation log\n'+LINE+'\n'+LINE),
        'transport_titles':source('bay','east','Workshop COUNTED inventory!\n'+LINE),
    }
    return a.exact({'schema':'a06-attended-evidence-v1','question':'What spare count is recorded in this fictional exercise?',
                    'metric':'spares','kind':'integer','quorum':2,'sources':[alpha,conditions[mode]]})

def receipts(raw):
    p=a.review_input(raw,'fictional')
    s=p['sources'][0]; start=s['text'].index(LINE)
    out=[]
    for role in a.ROLES:
        o={'schema':'a06-attended-role-response-v1','role':role,
           'request_sha256':a.digest(a.exact(a.role_packet(p,'fictional',role))),
           'task':'authored-control-'+role,'configured_model':'fixture','provider':'fictional','value':46,
           'citation':{'source_id':s['id'],'start':start,'end':start+len(LINE),'quote':LINE}}
        out.append(a.exact(o))
    return out

class ContextHint(unittest.TestCase):
    def test_two_same_source_roles_never_increase_vote(self):
        blob=scenario();r,s=receipts(blob)
        report=a.audit(blob,'fictional',r,s)
        self.assertEqual(report['council_result'],{'status':'abstain','reason':'insufficient-distinct-support-components'})
        checked=hint.review_hint(a.review_input(blob,'fictional'),report)
        self.assertEqual(checked['cited_source'],'rack')
        self.assertEqual(checked['candidate_spans'][0]['source_id'],'bay')
        self.assertIn('No reviewer cited',checked['limit'])
        self.assertFalse(checked['adjudication_changed'])
        self.assertNotIn('candidate_spans',report)
        self.assertEqual(report['audit_body_sha256'],a.verify(blob,'fictional',r,s,b'',a.exact(report)))

    def test_copies_conflicts_uncertain_spans_and_missing_role_yield_no_hint(self):
        for mode in ('copy','upstream','conflict','lookalike','ambiguous','transport_titles'):
            with self.subTest(mode=mode):
                blob=scenario(mode);r,s=receipts(blob)
                self.assertIsNone(hint.review_hint(a.review_input(blob,'fictional'),a.audit(blob,'fictional',r,s)))
        blob=scenario();r,_=receipts(blob)
        self.assertIsNone(hint.review_hint(a.review_input(blob,'fictional'),a.audit(blob,'fictional',r)))
