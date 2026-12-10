import unittest
import attended_packets as a

class QuoteProtocol(unittest.TestCase):
    text='Réseau / 🚦 instrument\ncount = 73'
    word='count = 73'
    second='Signed independent control\ncount = 73'
    def sample(self,first=None,second=None):
        return a.exact(dict(schema='a06-attended-evidence-views-v1',question='What batch count is established?',
           metric='count',kind='integer',quorum=2,review_views={'reader':['meter'],'verifier':['observer']},
           sources=[dict(id='meter',lineage='left',text=self.text if first is None else first,upstream=[]),
                    dict(id='observer',lineage='right',text=self.second if second is None else second,upstream=[])]))

    def make(self,raw,role='reader',source='meter',value=73,quote=None):
        p=a.review_input(raw,'fictional')
        q=a.quote_role_packet(p,'fictional',role)
        return a.exact(dict(schema=q['receipt_schema'],role=role,request_sha256=a.digest(a.exact(q)),
            task='test-'+role,configured_model='local-fixture',provider='fictional',value=value,
            citation=None if value is None else dict(source_id=source,quote=self.word if quote is None else quote)))

    def test_reconstruct_unicode_and_audit_keep_distinct_request(self):
        blob=self.sample()
        first=self.make(blob)
        second=self.make(blob,'verifier','observer')
        report=a.audit(blob,'fictional',first,second)
        row=report['role_trace'][0]
        self.assertEqual(report['council_result']['value'],73)
        self.assertEqual(row['original']['citation']['start'],self.text.index(self.word))
        self.assertEqual(row['receipt_sha256'],a.digest(first))
        self.assertEqual(row['citation_protocol']['offset_origin'],'deterministically reconstructed')
        self.assertEqual(report['role_packet_sha256']['reader'],a.read(first)['request_sha256'])
        self.assertEqual(a.verify(blob,'fictional',first,second,b'',a.exact(report)),report['audit_body_sha256'])

    def test_refuses_hidden_fenced_duplicate_wrong_metric_substring_and_fuzzy(self):
        for blob,source,quote in [
            (self.sample(),'observer',self.word),(self.sample(),'meter','73'),
            (self.sample(),'meter','count = 74'),(self.sample(),'meter','count = 73\ncount = 73'),
            (self.sample('Header\n~~~\ncount = 73\n~~~'),'meter',self.word),
            (self.sample(self.text+'\ncount = 73'),'meter',self.word),
            (self.sample(self.text+'\n~~~\ncount = 73\n~~~'),'meter',self.word),
            (self.sample('Header\nother_count = 73'),'meter','other_count = 73')]:
            with self.subTest(quote=quote):
                with self.assertRaises(ValueError):
                    a.audit(blob,'fictional',self.make(blob,source=source,quote=quote))
        with self.assertRaises(ValueError):
            blob=self.sample(); a.audit(blob,'fictional',self.make(blob,value=74))

    def test_strict_bad_offsets_are_not_normalized_and_format_mix_is_rejected(self):
        blob=self.sample()
        p=a.review_input(blob,'fictional'); q=a.role_packet(p,'fictional','reader')
        quote=a.read(self.make(blob))
        before=dict(quote,schema=q['receipt_schema'],request_sha256=a.digest(a.exact(q)),
                    citation=dict(quote['citation'],start=0,end=len(self.word)))
        r=a.audit(blob,'fictional',a.exact(before))
        self.assertEqual(r['role_trace'][0]['original']['reason'],'source-span-does-not-match')
        self.assertNotIn('citation_protocol',r['role_trace'][0])
        with self.assertRaisesRegex(ValueError,'exact quote request'):
            a.audit(blob,'fictional',a.exact(dict(quote,request_sha256=before['request_sha256'])))
        with self.assertRaisesRegex(ValueError,'exact quote request'):
            a.audit(blob+b' ','fictional',a.exact(quote))
        quote['citation']['start']=0
        with self.assertRaisesRegex(ValueError,'no offsets'):
            a.audit(blob,'fictional',a.exact(quote))

    def test_abstention_does_not_claim_reconstruction(self):
        blob=self.sample(); b=self.make(blob,value=None)
        r=a.audit(blob,'fictional',b)
        self.assertEqual(r['role_trace'][0]['citation_protocol']['offset_origin'],'none: abstention')
        self.assertEqual(r['role_trace'][0]['original']['decision'],'abstained')
