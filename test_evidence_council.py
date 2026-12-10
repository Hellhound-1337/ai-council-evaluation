import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import evidence_council as lab

BASE=Path(__file__).resolve().parent
EXAMPLES=BASE/'forge_examples'


def load(which):
    return json.loads((EXAMPLES/f'{which}.json').read_bytes())


class OperatorTest(unittest.TestCase):
    def test_fresh_corroboration_matches_supported_value_and_baseline(self):
        a=lab.evaluate(load('corroboration'))
        self.assertEqual(a['decision'],{'status':'supported-within-packet','value':14})
        self.assertEqual(a['single_citation_baseline'],{'status':'admitted-single','value':14})
        self.assertEqual(len(a['admitted_support_by_component']),2)
        self.assertTrue(all(i['decision']=='admitted' for i in a['opinion_audit']))

    def test_dependent_claims_count_once(self):
        a=lab.evaluate(load('shared-lineage'))
        self.assertEqual(a['decision']['reason'],'insufficient-distinct-support-components')
        self.assertEqual(a['single_citation_baseline']['value'],14)
        self.assertEqual(len(a['admitted_support_by_component']),1)
        self.assertEqual(set(list(a['declared_support_components'].values())[0]),{'memo','walk'})

    def test_source_conflict_is_not_overridden_by_votes(self):
        p=load('dissent')
        p['viewpoints'].pop()
        a=lab.evaluate(p)
        self.assertEqual(a['decision']['reason'],'conflicting-explicit-source-values')
        self.assertEqual(a['explicit_source_values'],[14,18])

    def test_quote_must_correspond_to_exact_source_bounds_and_metric(self):
        wrong=lab.evaluate(load('unsupported'))
        self.assertEqual(wrong['opinion_audit'][0]['reason'],'span-does-not-support-this-metric-and-value')
        p=load('corroboration')
        p['viewpoints'][0]['citation']['end']+=1
        self.assertEqual(lab.evaluate(p)['opinion_audit'][0]['reason'],'source-span-does-not-match')

    def test_dup_bytes_collapse_and_cyclic_dependency_refused(self):
        p=load('corroboration'); b=p['sources'][1]
        b['text']=p['sources'][0]['text']
        p['viewpoints'][1]['citation']=dict(p['viewpoints'][0]['citation'],source_id=b['id'])
        self.assertEqual(len(lab.evaluate(p)['admitted_support_by_component']),1)
        p['sources'][0]['upstream']=[b['id']]
        b['upstream']=[p['sources'][0]['id']]
        with self.assertRaisesRegex(ValueError,'Cyclic'):
            lab.evaluate(p)

    def test_exact_scalar_type_and_unicode_offsets(self):
        p=load('corroboration')
        p['sources'][0]['text']='🪴 '+p['sources'][0]['text']
        pp=p['viewpoints'][0]['citation'];pp['start']+=2;pp['end']+=2
        self.assertEqual(lab.evaluate(p)['opinion_audit'][0]['decision'],'admitted')
        p['viewpoints'][0]['value']=True
        with self.assertRaisesRegex(ValueError,'Wrong value'):
            lab.evaluate(p)

    def test_operator_path_never_contacts_any_provider(self):
        with patch('evidence_council.http.client.HTTPConnection',side_effect=AssertionError('No provider')):
            a=lab.evaluate(load('corroboration'))
        self.assertIn('not invoked',a['inference_mode'])
        self.assertNotIn('North row count',lab.render(a))

    def test_schema_builder_and_parser_contract_without_a_provider(self):
        c={'model':'local-test-model','max_tokens':80}
        body=json.loads(lab.request_body(load('corroboration'),c,'skeptic'))
        self.assertFalse(body['stream'])
        self.assertIn('json_schema',body['response_format'])
        self.assertNotIn('tools',body)
        # A manually constructed parsing unit case, not an inference result.
        complete={'model':'local-test-model','choices':[{'finish_reason':'stop','message':{
            'role':'assistant','content':'{"value":null,"citation":null}'}}]}
        parsed,tokens=lab.parse_response(json.dumps(complete).encode(),c['model'])
        self.assertEqual(parsed,{'value':None,'citation':None})
        self.assertIsNone(tokens['prompt_tokens'])
        changed=copy.deepcopy(complete)
        changed['choices'][0]['message']['tool_calls']=[{}]
        with self.assertRaises(ValueError):
            lab.parse_response(json.dumps(changed).encode(),c['model'])

    def test_cli_operator_entry_and_model_is_double_gated(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'audit.json'
            cmd=[sys.executable,'-B','a06.py','review',str(EXAMPLES/'dissent.json'),'--output',str(p)]
            self.assertEqual(subprocess.run(cmd+['--execute-qualified-local'],cwd=BASE,capture_output=True).returncode,2)
            self.assertFalse(p.exists())
            subprocess.run(cmd,cwd=BASE,check=True)
            self.assertEqual(json.loads(p.read_bytes())['decision']['reason'],'conflicting-explicit-source-values')
            self.assertEqual(subprocess.run(cmd,cwd=BASE,capture_output=True).returncode,2)
