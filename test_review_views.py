import unittest
import attended_packets as a
from test_attended_packets import AttendedPackets

class ReviewedViews(unittest.TestCase):
    def setUp(self):
        self.t=AttendedPackets(); self.t.setUp()
        self.data=a.read(self.t.raw)
        self.ids=[s['id'] for s in self.data['sources']]
        self.data.update(schema='a06-attended-evidence-views-v1',
                         review_views={'reader':self.ids,'verifier':self.ids[1:]})

    def go(self):
        raw=a.exact(self.data)
        self.t.p=a.review_input(raw,'fictional')
        p={r:a.role_packet(self.t.p,'fictional',r) for r in a.ROLES}
        replies=[]
        for i,r in enumerate(a.ROLES):
            old=a.read(self.t.response(r,i,'viewtest-'+r))
            old['schema']='a06-attended-role-response-v1'
            old['request_sha256']=a.digest(a.exact(p[r]))
            replies.append(a.exact(old))
        return raw,p,replies

    def test_visibility_and_exact_original_replay(self):
        raw,p,(r,v)=self.go()
        self.assertEqual(p['verifier']['full_evidence_packet_sha256'],a.digest(raw))
        self.assertEqual([x['id'] for x in p['verifier']['sources']],self.ids[1:])
        self.assertNotIn(self.data['sources'][0]['text'].encode(),a.exact(p['verifier']))
        result=a.audit(raw,'fictional',r,v)
        self.assertEqual(result['council_result']['value'],12)
        self.assertEqual(a.verify(raw,'fictional',r,v,b'',a.exact(result)),result['audit_body_sha256'])
        with self.assertRaisesRegex(ValueError,'exact request bytes'):
            a.audit(raw+b' ','fictional',r,v)
        wrong=a.read(v)
        wrong['citation']=a.read(r)['citation']
        with self.assertRaisesRegex(ValueError,'outside'):
            a.audit(raw,'fictional',r,a.exact(wrong))

    def test_full_sources_govern_legacy_conflict_and_dependence(self):
        self.data['sources'][0]['upstream']=[self.ids[1]]
        raw,_,(r,v)=self.go()
        self.assertEqual(a.audit(raw,'fictional',r,v)['council_result']['reason'],'insufficient-distinct-support-components')
        self.data['sources'][0]['upstream']=[]
        self.data['sources'][0]['text']='Separate past register\ncount = 21'
        raw,_,(r,v)=self.go()
        self.assertEqual(a.audit(raw,'fictional',r,v)['council_result']['reason'],'conflicting-explicit-source-values')

    def test_invalid_or_uncovered_views_are_refused(self):
        for x in (None,{}, {'reader':self.ids[1:],'verifier':self.ids[1:]},
                  {'reader':self.ids,'verifier':['not-a-source']},
                  {'reader':self.ids,'verifier':self.ids*2}):
            with self.subTest(x=x):
                with self.assertRaises(ValueError):
                    a.review_input(a.exact(self.data|{'review_views':x}),'fictional')

if __name__=='__main__':
    unittest.main()
