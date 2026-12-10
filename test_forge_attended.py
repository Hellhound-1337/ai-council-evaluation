import copy
from email.message import Message
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import evidence_council as ec

ROOT=Path(__file__).resolve().parent
PACKET=ROOT/'forge_attended'/'harbor-fiction.json'


def wire(content, finish='stop', **extra):
    return json.dumps({'model':'approved-fixture-name',
        'choices':[{'finish_reason':finish,'message':{'role':'assistant','content':content,**extra}}]}).encode()


class AttendedTest(unittest.TestCase):
    def test_missing_truncated_refusal_and_real_null_are_distinct(self):
        c=ROOT/'forge_attended'/'provider-example.json'
        config=ec.provider_config(c)
        packet=ec.bounded(PACKET)
        body=json.loads(ec.request_body(packet,config,'reader'))
        self.assertFalse(body['stream'])
        self.assertEqual(body['model'],'approved-fixture-name')
        self.assertEqual(body['response_format']['type'],'json_schema')
        for envelope in (wire(None),wire('  '),wire('{"value":', 'length'),
                         wire('{"value":null,"citation":null}', refusal='declined'),
                         wire('{"value":8,"citation":null}')):
            with self.assertRaises(ValueError):
                ec.parse_response(envelope,config['model'],packet['kind'])
        valid,_=ec.parse_response(wire('{"value":null,"citation":null}'),
                                 config['model'],packet['kind'])
        self.assertEqual(valid,{'value':None,'citation':None})

    def test_zero_call_on_resource_hold_even_with_config_and_fail_closed_on_mismatch(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(ec.LocalLMStudio,'propose',side_effect=AssertionError) as attempted:
            out=Path(tmp)/'receipt.json'
            cfg=ROOT/'forge_attended/provider-example.json'
            args=[str(PACKET),'--output',str(out),'--provider-config',str(cfg),'--runtime-state','resource-hold']
            ec.main(args)
            d=json.loads(out.read_bytes())
            self.assertEqual(d['runtime']['provider_attempt_count'],0)
            self.assertEqual(d['runtime']['roles'][0]['status'],'not-attempted')
            self.assertEqual(d['runtime']['model_assisted_final'],
                              {'status':'withheld','reason':'runtime-not-authorized','value':None})
            with self.assertRaises(SystemExit):
                ec.main(args[:2]+[str(Path(tmp)/'no-call')]+args[3:]+['--execute-qualified-local'])
            attempted.assert_not_called()

    def test_cli_real_operator_review_components_spans_and_sensitivity(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths={}
            for fmt in ('json','html'):
                out=Path(tmp)/('result.'+fmt)
                cmd=[sys.executable,'-B',str(ROOT/'a06.py'),'review',str(PACKET),'--output',str(out),'--format',fmt]
                subprocess.run(cmd,check=True,capture_output=True)
                paths[fmt]=out.read_text()
            d=json.loads(paths['json'])
            self.assertEqual(d['decision'],{'status':'abstain','reason':'conflicting-explicit-source-values'})
            self.assertEqual(d['single_citation_baseline']['value'],8)
            r=d['challenge']['removal_checks']
            self.assertEqual(r[0]['removed'],['crew-a','shift-summary'])
            self.assertEqual(r[1]['removed'],['gate-register'])
            self.assertTrue(all(x['changes_outcome'] for x in r))
            self.assertTrue(all(x['outcome']['reason']=='insufficient-distinct-support-components' for x in r))
            self.assertEqual(d['challenge']['conflicting_span_count'],3)
            self.assertIn('Leave one whole source component out',paths['html'])
            self.assertIn('provider attempts: 0',paths['html'])

    def test_packet_supported_but_failed_model_stage_remains_empty(self):
        packet=ec.bounded(PACKET)
        packet['sources'][2]['text']=packet['sources'][2]['text'].replace('=6','=8')+'\nIndependent gate log.'
        packet['viewpoints'][1]['value']=8
        packet['viewpoints'][1]['citation']['quote']='lantern_stations=8'
        failure=[{'id':'local-reader','origin':'local-lmstudio','failure':'incomplete'}]
        d=ec.add_attended_contract(packet,ec.evaluate(packet,failure),'qualified-attended',['reader','skeptic'],failure)
        self.assertEqual(d['runtime']['operator_decision']['value'],8)
        self.assertIsNone(d['runtime']['model_assisted_final']['value'])
        self.assertEqual(d['runtime']['model_assisted_final']['reason'],'requested-model-stage-incomplete')
        self.assertEqual(d['runtime']['roles'],[{'role':'reader','status':'incomplete'},{'role':'skeptic','status':'not-attempted'}])
        self.assertTrue(all(x['outcome']['status']=='abstain' for x in d['challenge']['removal_checks']))
