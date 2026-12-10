import unittest

import attended_packets as a
from test_exact_quote import QuoteProtocol


class RecordedQuote(unittest.TestCase):
    def setUp(self):
        self.t=QuoteProtocol()
        self.raw=self.t.sample()
        self.p=a.review_input(self.raw,'fictional')
        self.req=a.exact(a.quote_role_packet(self.p,'fictional','reader'))
        self.dispatch=a.quote_dispatch(self.req,'reader','task-1','model-1','fictional')
        self.reply=b'{ "value": 73, "citation": {"source_id":"meter","quote":"count = 73"} }'

    def test_exact_assignment_and_raw_feedback_in_trace(self):
        wrapped=a.wrap_recorded_quote(self.dispatch,self.reply)
        report=a.audit(self.raw,'fictional',a.exact(wrapped))
        trace=report['role_trace'][0]
        self.assertEqual(trace['original']['decision'],'admitted')
        self.assertEqual(trace['citation_protocol']['input_schema'],a.RECORDED_SCHEMA)
        self.assertEqual(trace['citation_protocol']['raw_reply_sha256'],a.digest(self.reply))
        self.assertEqual(trace['citation_protocol']['dispatch_sha256'],a.digest(a.exact(self.dispatch)))
        self.assertEqual(a.verify(self.raw,'fictional',a.exact(wrapped),b'',b'',a.exact(report)),report['audit_body_sha256'])

    def test_cross_role_changed_full_input_wrong_digest_or_scope_fail(self):
        wrapped=a.wrap_recorded_quote(self.dispatch,self.reply)
        for raw,f,s in [(self.raw,b'',a.exact(wrapped)),
                        (self.raw+b' ',a.exact(wrapped),b''),
                        (self.raw,a.exact(wrapped|{'raw_reply_utf8':self.reply.decode()+' '}),b'')]:
            with self.subTest(raw=raw,first=f,second=s):
                with self.assertRaises(ValueError):a.audit(raw,'fictional',f,s)
        hidden=b'{"value":73,"citation":{"source_id":"observer","quote":"count = 73"}}'
        with self.assertRaisesRegex(ValueError,'outside'):
            a.audit(self.raw,'fictional',a.exact(a.wrap_recorded_quote(self.dispatch,hidden)))
        differing=a.read(self.raw)
        differing['quorum']=3
        with self.assertRaisesRegex(ValueError,'exact current'):
            a.audit(a.exact(differing),'fictional',a.exact(wrapped))

    def test_refuse_non_view_packet_and_old_direct_reply(self):
        raw=a.read(self.raw)
        del raw['review_views']
        raw['schema']='a06-attended-evidence-v1'
        plain=a.review_input(a.exact(raw),'fictional')
        with self.assertRaisesRegex(ValueError,'evidence-views'):
            a.quote_dispatch(a.exact(a.quote_role_packet(plain,'fictional','reader')),'reader','task-1','model-1','fictional')
        with self.assertRaisesRegex(ValueError,'only value'):
            a.wrap_recorded_quote(self.dispatch,self.t.make(self.raw))
