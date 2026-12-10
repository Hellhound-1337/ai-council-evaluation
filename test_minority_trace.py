"""New fictional receipts only. No provider is configured or invoked."""
from hashlib import sha256
import unittest

import evidence_council as e


def fresh_packet(include_dissent):
    a="Fictional sample rack log\n"+"vial_slots=34\n"*49
    b="Fictional double-check sheet\nvial_slots=34\n"
    c="Fictional alternate receiving count\nvial_slots=39\n"
    texts={"rack":a,"double":b,**({"alternate":c} if include_dissent else {})}
    opinions=[]
    for source in ("rack","double"):
        start=texts[source].index("vial_slots=34")
        opinions.append({"id":source+"-review","value":34,"citation":{
            "source_id":source,"start":start,"end":start+13,"quote":"vial_slots=34"}})
    # Exact span, wrong metric value: must not influence any outcome.
    opinions.append(dict(opinions[0],id="unsupported-review",value=89))
    return {"schema":e.SCHEMA,"question":"How many slots are in the fictional rack?",
            "metric":"vial_slots","kind":"integer","quorum":2,"viewpoints":opinions,
            "sources":[{"id":k,"lineage":k+"-origin","upstream":[],"text":v} for k,v in texts.items()]}


class MinorityTrace(unittest.TestCase):
    def test_unfiled_dissent_has_inspectable_quote_even_after_display_cap(self):
        packet=fresh_packet(True)
        result=e.add_attended_contract(packet,e.evaluate(packet),"resource-hold",[],[])
        self.assertEqual(result["decision"],{"status":"abstain","reason":"conflicting-explicit-source-values"})
        trace=result["challenge"]
        self.assertEqual(trace["conflicting_span_count"],51)
        self.assertEqual(len(trace["conflicting_spans"]),48)
        minority=next(x for x in trace["conflicting_spans"] if x["value"]==39)
        text=packet["sources"][-1]["text"]
        self.assertEqual(minority["source"],"alternate")
        self.assertEqual(text[minority["start"]:minority["end"]],"vial_slots=39")
        self.assertEqual(minority["quote_sha256"],sha256(b"vial_slots=39").hexdigest())
        self.assertIn("vial_slots=39",e.render(result))
        self.assertEqual(result["runtime"]["provider_attempt_count"],0)

    def test_unsupported_viewpoint_neither_adds_value_nor_changes_result(self):
        packet=fresh_packet(False)
        result=e.evaluate(packet)
        self.assertEqual(result["decision"],{"status":"supported-within-packet","value":34})
        self.assertEqual(result["explicit_source_values"],[34])
        self.assertEqual(result["opinion_audit"][-1]["reason"],"span-does-not-support-this-metric-and-value")
        self.assertEqual(result["decision"],e.evaluate(dict(packet,viewpoints=packet["viewpoints"][:-1]))["decision"])
