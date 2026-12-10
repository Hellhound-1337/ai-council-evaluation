from hashlib import sha256
import unittest

import evidence_council as e


class FormattingLineage(unittest.TestCase):
    def evaluate(self,*texts):
        s=[{"id":f"src-{i}","lineage":f"line-{i}","upstream":[],"text":t} for i,t in enumerate(texts)]
        claims=[]
        for i,x in enumerate(s):
            start=x["text"].index("bolt_packs=")
            item=x["text"][start:].splitlines()[0]
            claims.append({"id":f"seat-{i}","value":int(item.split("=")[1]),
                           "citation":{"source_id":x["id"],"quote":item,"start":start,"end":start+len(item)}})
        d={"schema":e.SCHEMA,"question":"Fictional box count?","metric":"bolt_packs","kind":"integer",
           "quorum":2,"sources":s,"viewpoints":claims}
        return e.add_attended_contract(d,e.evaluate(d),"resource-hold",[],[])

    def test_trivial_copies_cannot_make_a_quorum(self):
        a="Fictional tool basket\nbolt_packs=21\nExtra line.\n"
        b="\r\nFictional tool basket \t\r\nbolt_packs=21\r\nExtra line.  \r\n\r\n"
        r=self.evaluate(a,b)
        self.assertEqual(r["decision"]["reason"],"insufficient-distinct-support-components")
        self.assertEqual(r["formatting_copy_groups"],[["src-0","src-1"]])
        self.assertNotEqual(r["source_hashes"]["src-0"],r["source_hashes"]["src-1"])
        self.assertEqual(r["source_hashes"]["src-1"],sha256(b.encode()).hexdigest())
        self.assertEqual(r["runtime"]["provider_attempt_count"],0)
        self.assertEqual(r["challenge"]["removal_checks"][0]["removed"],["src-0","src-1"])

    def test_independent_input_and_dissent_are_not_lost(self):
        a,b="Fictional first source\nbolt_packs=21\n","Fictional second source\nbolt_packs=21\n"
        self.assertEqual(self.evaluate(a,b)["decision"]["value"],21)
        r=self.evaluate(a,b,"Fictional dissent\nbolt_packs=25\n")
        self.assertEqual(r["decision"]["reason"],"conflicting-explicit-source-values")
        self.assertEqual(r["challenge"]["conflicting_span_count"],3)
