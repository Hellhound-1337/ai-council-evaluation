import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import evidence_council as e


class RuntimeSeparation(unittest.TestCase):
    def packet(self):
        sources=[{"id":"bank-a","lineage":"independent-a","upstream":[],"text":"cleats=12\nNew mock dock log."},
                 {"id":"bank-b","lineage":"independent-b","upstream":[],"text":"cleats=12\nSeparate invented tally."}]
        return {"schema":e.SCHEMA,"question":"Fictional cleat inventory?","metric":"cleats","kind":"integer",
                "quorum":2,"sources":sources,"viewpoints":[{"id":f"claim-{i}","value":12,
                   "citation":{"source_id":x["id"],"start":0,"end":9,"quote":"cleats=12"}} for i,x in enumerate(sources)]}

    def test_invalid_config_cannot_prevent_held_operator_report_or_start_provider(self):
        with tempfile.TemporaryDirectory() as d, patch.object(e,"LocalLMStudio",side_effect=AssertionError) as provider:
            root=Path(d);packet=root/"fictional.json";bad=root/"bad.json";out=root/"review.json"
            packet.write_text(json.dumps(self.packet()))
            bad.write_text('{"malformed":"configuration only"}')
            e.main([str(packet),"--output",str(out),"--runtime-state","resource-hold","--provider-config",str(bad)])
            trace=json.loads(out.read_bytes())["runtime"]
            self.assertEqual(trace["operator_decision"],{"status":"supported-within-packet","value":12})
            self.assertIsNone(trace["model_assisted_final"]["value"])
            self.assertEqual(trace["provider_attempt_count"],0)
            self.assertEqual(trace["provider_configuration"]["status"],"refused_no_request")
            self.assertNotIn(str(bad),out.read_text())
            refused=root/"explicit-would-run.json"
            with self.assertRaises(SystemExit):
                e.main([str(packet),"--output",str(refused),"--runtime-state","qualified-attended",
                        "--execute-qualified-local","--provider-config",str(bad)])
            self.assertFalse(refused.exists())
            provider.assert_not_called()
