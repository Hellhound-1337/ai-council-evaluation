import json
import unittest
import attended_packets as a


class AttendedPackets(unittest.TestCase):
    def setUp(self):
        self.raw=a.evidence_example().encode()
        self.scope='fictional'
        self.p=a.review_input(self.raw,self.scope)

    def response(self,role,index,task,value=12,request=None):
        phase='rebuttal' if request else 'role'
        request=request or a.role_packet(self.p,self.scope,role)
        text=self.p['sources'][index]['text']; start=text.index('count')
        cite=dict(source_id=self.p['sources'][index]['id'],start=start,end=len(text),quote=text[start:])
        return a.exact(dict(schema='a06-attended-'+phase+'-response-v1',role=role,request_sha256=a.digest(a.exact(request)),
                            task=task,configured_model='fictional-check',provider='fictional',value=value,
                            citation=cite if value is not None else None))

    def test_exact_refused_rebuttal_and_replay(self):
        r=self.response('reader',0,'first',99)
        v=self.response('verifier',1,'second')
        incomplete=a.audit(self.raw,self.scope,r,v)
        self.assertEqual(incomplete['council_result']['status'],'abstain')
        self.assertEqual(incomplete['single_seat_before_challenge']['decision'],'refused')
        request=a.role_packet(self.p,self.scope,'reader')
        p=a.challenge_packet(self.p,self.scope,'reader',a.response(r,request,'reader','role',self.scope),r)
        self.assertEqual(p['original_response_sha256'],a.digest(r))
        rb=self.response('reader',0,'third',request=p)
        result=a.audit(self.raw,self.scope,r,v,rb)
        self.assertEqual(result['council_result'],{'status':'supported-within-packet','value':12})
        self.assertEqual(result['role_trace'][0]['rebuttal']['check']['decision'],'admitted')
        self.assertEqual(a.verify(self.raw,self.scope,r,v,rb,a.exact(result)),result['audit_body_sha256'])
        with self.assertRaisesRegex(ValueError,'exact request'):
            a.audit(self.raw,self.scope,r+b' ',v,rb)
        with self.assertRaisesRegex(ValueError,'does not replay'):
            a.verify(self.raw,self.scope,r,v,rb,a.exact(result)+b' ')
        self.assertIsNone(result['measurement']['external_cost'])
        self.assertEqual(result['measurement']['workspace_provider_calls'],0)

    def test_quorum_challenge_binds_both_originals_and_requires_distinct_cite(self):
        r=self.response('reader',0,'first')
        v=self.response('verifier',0,'second')
        originals={role:(a.read(raw),raw) for role,raw in zip(a.ROLES,(r,v))}
        before=a.audit(self.raw,self.scope,r,v)
        self.assertEqual(before['council_result']['reason'],'insufficient-distinct-support-components')
        c=a.operator_challenge(self.p,self.scope,'verifier',originals)
        self.assertEqual(c['challenge']['reason'],'same-component-no-quorum')
        self.assertEqual(c['peer_response_sha256'],a.digest(r))
        rb=self.response('verifier',1,'third',request=c)
        after=a.audit(self.raw,self.scope,r,v,rb)
        self.assertEqual(after['council_result'],{'status':'supported-within-packet','value':12})
        self.assertEqual(after['single_seat_before_challenge'],before['single_seat_before_challenge'])
        self.assertEqual(after['role_trace'][1]['receipt_sha256'],a.digest(v))
        self.assertEqual(a.verify(self.raw,self.scope,r,v,rb,a.exact(after)),after['audit_body_sha256'])
        with self.assertRaisesRegex(ValueError,'outside'):
            a.audit(self.raw,self.scope,r,v,self.response('verifier',0,'third',request=c))
        with self.assertRaisesRegex(ValueError,'exact request'):
            a.audit(self.raw,self.scope,r+b' ',v,rb)
        self.assertEqual(a.audit(self.raw,self.scope,r,v,self.response('verifier',1,'third',None,request=c))['council_result']['status'],'abstain')
        for form in ('copied','conflicting'):
            blob=a.read(self.raw)
            if form=='copied':
                blob['sources'][1]['upstream']=[blob['sources'][0]['id']]
            else:
                blob['sources'][1]['text']='Unrelated log\ncount = 13'
            p=a.review_input(a.exact(blob),self.scope)
            with self.assertRaises(ValueError):
                a.operator_challenge(p,self.scope,'verifier',originals)

    def test_roles_copies_abstention_dissent_and_data_boundaries(self):
        empty=a.audit(self.raw,self.scope)
        self.assertEqual(empty['role_trace'][0]['state'],'not-supplied')
        with self.assertRaisesRegex(ValueError,'exact request'):
            a.audit(self.raw,self.scope,self.response('verifier',1,'second'))
        with self.assertRaisesRegex(ValueError,'mirrored'):
            a.audit(self.raw,self.scope,self.response('reader',0,'same'),self.response('verifier',1,'same'))
        for change in ('lineage','dissent','fenced'):
            raw=json.loads(self.raw)
            if change=='lineage':raw['sources'][1]['lineage']=raw['sources'][0]['lineage']
            elif change=='dissent':raw['sources'][1]['text']='South register\ncount = 13'
            else:raw['sources'][1]['text']='South register\n```\ncount = 12'
            self.p=a.review_input(a.exact(raw),self.scope)
            report=a.audit(a.exact(raw),self.scope,self.response('reader',0,'first'),
                           self.response('verifier',1,'second',13 if change=='dissent' else 12))
            self.assertEqual(report['council_result']['status'],'abstain')
            self.assertEqual(report['dissent'],change=='dissent')
        with self.assertRaisesRegex(ValueError,'evidence|answers'):
            a.review_input(a.exact(raw|{'label':12}),self.scope)
        with self.assertRaises(ValueError):
            a.review_input(self.raw,'external-send')

    def test_role_packet_contains_no_answers_or_results(self):
        for role in a.ROLES:
            r=a.role_packet(self.p,self.scope,role)
            self.assertNotIn('answers',r)
            self.assertNotIn('challenge',r)
            self.assertNotIn('provider',r)
            valid=self.response(role,0,'example',None)
            self.assertIsNone(a.response(valid,r,role,'role',self.scope)['value'])
        self.assertNotEqual(a.digest(a.exact(a.role_packet(self.p,self.scope,'reader'))),
                            a.digest(a.exact(a.role_packet(self.p,self.scope,'verifier'))))
