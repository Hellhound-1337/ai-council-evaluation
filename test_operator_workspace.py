from copy import deepcopy
from hashlib import sha256
import http.client
import json
import threading
import unittest
from urllib.parse import urlencode

import evidence_council as e
import operator_workspace as w


def demo():
    return e.bounded(w.DEMO)


def insert(p, key, text, line='vial_slots=17'):
    p['sources'].append(dict(id=key,lineage=key,upstream=[],text=text))
    if line in text:
        i=text.index(line)
        p['viewpoints'].append(dict(id=key,value=json.loads(line.split('=',1)[1]),citation=dict(source_id=key,start=i,end=i+len(line),quote=line)))


def fresh_cases():
    base=demo()
    yield 'agrees-within-separate-declared-components',base,'supported-within-packet',2
    p=deepcopy(base);p['sources'][1]['upstream']=['copy-log'];yield 'transitively-dependent',p,'insufficient-distinct-support-components',1
    p=deepcopy(base);insert(p,'unfiled-minority','Fictional alternate count\nstock_bins=17\n',line='no-proposal')
    yield 'unproposed-dissent',p,'conflicting-explicit-source-values',2
    p=deepcopy(base);p['viewpoints'][1]['citation']['start']+=1;yield 'offset-tamper',p,'insufficient-distinct-support-components',1
    p=deepcopy(base);p['sources'][1]['text']=base['sources'][0]['text'].replace('\n',' \r\n')
    quote='stock_bins=11 ';offset=p['sources'][1]['text'].index(quote)
    p['viewpoints'][1]['citation'].update(start=offset,end=offset+len(quote),quote=quote)
    yield 'format-companion',p,'insufficient-distinct-support-components',1
    p=deepcopy(base)
    p['sources'][3]['text']='````text\n``` not a valid close\nstock_bins=99\n'
    quote='stock_bins=99';i=p['sources'][3]['text'].index(quote)
    p['viewpoints'][3]['citation'].update(start=i,end=i+len(quote),quote=quote)
    yield 'fenced-fake-close',p,'supported-within-packet',2


def independent_edges(packet):
    sources=packet['sources']
    nodes={s['id']:set() for s in sources}
    comparable=lambda s:tuple(x.rstrip(' \t') for x in s.splitlines()[next((i for i, line in enumerate(s.splitlines()) if line.strip(' \t')),0):] if x!='')
    for a in sources:
        for b in sources:
            if a['id']==b['id']:continue
            match=a['lineage']==b['lineage'] or a['id'] in b['upstream'] or b['id'] in a['upstream']
            # Independent comparison on these frozen fictional cases, not a general equality oracle.
            layout=comparable(a['text'])==comparable(b['text'])
            if match or layout:nodes[a['id']].add(b['id'])
    groups=set()
    for node in nodes:
        pending=[node];found={node}
        while pending:
            at=pending.pop()
            for y in nodes[at]-found:
                found.add(y);pending.append(y)
        groups.add(tuple(sorted(found)))
    return groups


class OperatorWorkspace(unittest.TestCase):
    def test_fresh_cases_and_independent_graph_and_citations(self):
        for name,packet,status,n in fresh_cases():
            with self.subTest(case=name):
                a=w.report(packet)
                self.assertIn(status,a['decision'].values())
                self.assertEqual(len(a['admitted_support_by_component']),n)
                self.assertEqual(independent_edges(packet),{tuple(x) for x in a['declared_support_components'].values()})
                self.assertEqual(a['action_guard']['action_attempts'],0)
                self.assertEqual(a['runtime']['provider_attempt_count'],0)
                self.assertEqual(w.verify(packet,a),a['verification'])
                texts={x['id']:x['text'] for x in packet['sources']}
                for row in a['opinion_audit']:
                    if row['decision']!='admitted':continue
                    c=row['citation'];raw=texts[c['source_id']]
                    self.assertEqual(raw[c['start']:c['end']],c['quote'])
                    self.assertEqual(sha256(c['quote'].encode()).hexdigest(),row['evidence_binding']['quote_sha256'])

    def test_digest_tamper_and_explicit_tool_refusal(self):
        p=demo();a=w.report(p)
        self.assertEqual(a['action_guard']['tagged_directive_count'],1)
        a['decision']['value']=17
        a['verification']['audit_body_sha256']=sha256(w.canonical({k:v for k,v in a.items() if k!='verification'})).hexdigest()
        with self.assertRaisesRegex(ValueError,'exactly replay'):w.verify(p,a)
        fake=dict(model='fictional-model',choices=[dict(finish_reason='stop',message=dict(role='assistant',content='{"value":null,"citation":null}',tool_calls=[{'name':'fictional-write'}]))])
        with self.assertRaisesRegex(ValueError,'safe schema response'):e.parse_response(w.canonical(fake),'fictional-model','integer')

    def test_loopback_guard_attestation_and_verifiable_export(self):
        with w.HTTPServer(('127.0.0.1',0),w.Handler) as h:
            t=threading.Thread(target=h.serve_forever,daemon=True);t.start()
            try:
                url=f'http://127.0.0.1:{h.server_port}'
                def send(route,fields=None,origin=None):
                    conn=http.client.HTTPConnection('127.0.0.1',h.server_port,timeout=3)
                    hdr={'Content-Type':'application/x-www-form-urlencoded','Origin':origin or url}
                    try:
                        conn.request('GET' if fields is None else 'POST',route,None if fields is None else urlencode(fields),headers=hdr)
                        rr=conn.getresponse()
                        return rr.status,rr.read(),rr.getheader('Content-Disposition')
                    finally:conn.close()
                self.assertEqual(send('/fictional-example')[0],200)
                from contextlib import closing
                with closing(http.client.HTTPConnection('127.0.0.1',h.server_port,timeout=3)) as conn:
                    conn.request('GET','/fictional-example')
                    response=conn.getresponse()
                    self.assertEqual(response.getheader('Referrer-Policy'),'same-origin')
                    response.read()
                fields=dict(packet=json.dumps(demo()),attest='approved',output='json')
                self.assertEqual(send('/review',fields,origin='https://foreign.invalid')[0],403)
                self.assertEqual(send('/review',fields,origin='null')[0],403)
                self.assertEqual(send('/execute',fields)[0],404)
                self.assertEqual(send('/review',{**fields,'attest':'no'})[0],422)
                code,data,name=send('/review',fields)
                self.assertEqual(code,200)
                self.assertIn('A06-verifiable-audit.json',name)
                self.assertEqual(w.verify(demo(),json.loads(data)),w.report(demo())['verification'])
            finally:h.shutdown();t.join(3)


if __name__=='__main__':
    unittest.main()
