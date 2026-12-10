import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from a06 import ABSTAIN,decide,run,score
ROOT=Path(__file__).resolve().parents[1]
def inputs():
    return [json.loads((ROOT/"fixtures"/n).read_text()) for n in ("cases.json","rubric.json")]

class CouncilTests(unittest.TestCase):
    def test_outputs_exact(self):
        r=run(*inputs(),4242)
        b,c=r["strategies"].values()
        self.assertEqual((b["points"],c["points"]),(15,15))
        self.assertEqual((b["answered"],c["answered"]),(7,4))
        self.assertEqual((b["wrong_answer_or_support_on_answered"],c["wrong_answer_or_support_on_answered"]),(3,1))
        self.assertEqual((b["supported_abstentions"],c["supported_abstentions"]),(0,2))
        self.assertEqual(r["position_invariant_cases"],8)
    def test_shared_wrong_answer_survives(self):
        r=run(*inputs(),4242)
        case=next(x for x in r["cases"] if x["id"]=="price-cents")
        self.assertEqual(case["selection_reason"],"agreement")
        self.assertEqual(case["council"]["points"],0)
    def test_citation_wrong(self):
        self.assertEqual(score({"value":10,"cite":"bad"},{"value":10,"cite":"p1"},{"p1":"10"})["points"],2)
        self.assertEqual(score({"value":11,"cite":"p1"},{"value":10,"cite":"p1"},{"p1":"10"})["points"],0)
    def test_abstention_type_and_order(self):
        a={"value":1,"cite":"p"}
        b={"value":"1","cite":"p"}
        self.assertEqual(decide([a,b]),decide([b,a]))
        self.assertEqual(decide([a,b])[0],ABSTAIN)
        self.assertNotEqual(score(a,b,{"p":"1"})["points"],3)
    def test_permuting_identity_does_not_change_strategy_scores(self):
        a=run(*inputs(),4242)
        b=run(*inputs(),1)
        self.assertNotEqual([x["source_labels_revealed_after_scoring"] for x in a["cases"]],[x["source_labels_revealed_after_scoring"] for x in b["cases"]])
        self.assertEqual(a["strategies"],b["strategies"])
        self.assertEqual(a,run(*inputs(),4242))
    def test_bad_input_rejected(self):
        c,r=inputs(); bad=copy.deepcopy(c); bad[0]["responses"][0]["model"]="favorite"
        with self.assertRaises(ValueError):run(bad,r,0)
        bad=copy.deepcopy(c); bad[0]["responses"][0]["value"]=True
        with self.assertRaises(ValueError):run(bad,r,0)
    def test_no_posthoc_rubric_drift(self):
        c,r=inputs()
        r["answer_points"]=3
        with self.assertRaises(ValueError):run(c,r,0)
    def test_cli_reproducible_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/"new"
            cmd=[sys.executable,str(ROOT/"a06.py"),"--output",str(target)]
            subprocess.run(cmd,check=True,capture_output=True)
            for n in ("report.html","report.json"):
                self.assertEqual((target/n).read_bytes(),(ROOT/"evidence/demo"/n).read_bytes())
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
