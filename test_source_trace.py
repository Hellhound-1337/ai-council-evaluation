from hashlib import sha256
import unittest

import evidence_council as e


class Trace(unittest.TestCase):
    def test_two_spans_refusal_and_one_dependency_count(self):
        text=["Synthetic · report\nvalve_bins=23\nObserved","Second fictional archive\nvalve_bins=27\n"]
        sources=[{"id":f"check-{i}","lineage":f"line-{i}","upstream":[],"text":v} for i,v in enumerate(text)]
        claims=[]
        for i,s in enumerate(sources):
            val=[23,27][i]
            quote=f"valve_bins={val}"
            start=s["text"].index(quote)
            claims.append({"id":f"claim-{i}","value":val,
                           "citation":{"source_id":s["id"],"start":start,"end":start+len(quote),"quote":quote}})
        claims.append({"id":"none","value":None,"citation":None})
        packet={"schema":e.SCHEMA,"question":"Count for the fictional test?","metric":"valve_bins",
                "kind":"integer","quorum":2,"sources":sources,"viewpoints":claims}
        result=e.add_attended_contract(packet,e.evaluate(packet),"resource-hold",[],[])
        self.assertEqual(result["decision"]["reason"],"conflicting-explicit-source-values")
        first=result["opinion_audit"][0]
        self.assertEqual(first["evidence_binding"]["source_sha256"],sha256(text[0].encode()).hexdigest())
        self.assertEqual(first["evidence_binding"]["quote_sha256"],sha256(b"valve_bins=23").hexdigest())
        self.assertNotIn("evidence_binding",result["opinion_audit"][-1])
        self.assertEqual(result["runtime"]["provider_attempt_count"],0)
        html=e.render(result)
        self.assertIn('href="#source-check-0"',html)
        self.assertIn('id="source-check-0"',html)
        self.assertIn("No verified citation",html)
        self.assertNotIn("Synthetic · report",html)
