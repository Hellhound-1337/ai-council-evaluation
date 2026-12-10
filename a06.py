"""A06 synthetic evaluation: known-answer grading, agreement, and abstention."""
import argparse
from html import escape
import hashlib
import json
from pathlib import Path
import random
import sys

ROOT=Path(__file__).parent
RUBRIC={"answer_points":2,"support_points":1}
ABSTAIN={"value":None,"cite":None}

def is_valid(x):
    return (type(x) is dict and set(x)=={"value","cite"}
            and ((x["value"] is None and x["cite"] is None)
                 or (type(x["value"]) in {int,str} and isinstance(x["cite"],str)
                     and 0<len(x["cite"])<=32
                     and (type(x["value"]) is int or 0<len(x["value"])<=160))))

def same(x,y):
    return type(x["value"]) is type(y["value"]) and x["value"]==y["value"] and x["cite"]==y["cite"]

def decide(blind):
    # Selection uses submitted outputs only, not reference answers.
    a,b=blind
    if same(a,b):
        return a.copy(),"agreement" if a["value"] is not None else "both_abstained"
    return ABSTAIN.copy(),"disagreement_review"

def score(candidate,reference,sources):
    answer=type(candidate["value"]) is type(reference["value"]) and candidate["value"]==reference["value"]
    cite=(candidate["cite"]==reference["cite"] and (candidate["cite"] in sources or reference==ABSTAIN))
    # Evidence must support the answer being scored; a correct source alone earns no credit on wrong answers.
    support=cite and answer
    return {"answer_match":answer,"support_match":support,"max_points":3,
            "points":2*answer+support,"abstained":candidate==ABSTAIN,"supported_case":reference!=ABSTAIN}

def check(cases,rubric):
    if type(cases) is not list or not 2<=len(cases)<=100 or rubric.get("revision")!="fixture-rubric-1" or not rubric.get("abstain_on_disagreement") or any(rubric.get(x)!=y for x,y in RUBRIC.items()):
        raise ValueError("unexpected case/rubric fixture")
    ids=set()
    for c in cases:
        if (set(c)!={"id","query","sources","reference","responses"} or not isinstance(c["id"],str)
            or c["id"] in ids or not isinstance(c["query"],str) or type(c["sources"]) is not dict or not c["sources"] 
            or not all(isinstance(k,str) and isinstance(v,str) for k,v in c["sources"].items()) or not is_valid(c["reference"])
            or (c["reference"]!=ABSTAIN and c["reference"]["cite"] not in c["sources"])
            or type(c["responses"]) is not list or len(c["responses"])!=2 or not all(is_valid(x) for x in c["responses"])):
            raise ValueError("invalid case shape")
        ids.add(c["id"])

def totals(scoring):
    n=len(scoring)
    answered=sum(not d["abstained"] for d in scoring)
    supported_answered=[d for d in scoring if d["supported_case"] and not d["abstained"]]
    return {"cases":n,"points":sum(d["points"] for d in scoring),"max_points":3*n,
            "exact_decisions":sum(d["points"]==3 for d in scoring),"answered":answered,
            "wrong_answer_or_support_on_answered":sum(d["points"]!=3 for d in scoring if not d["abstained"]),
            "precision_on_answered":round(sum(d["points"]==3 for d in supported_answered)/answered,4) if answered else None,
            "supported_abstentions":sum(d["supported_case"] and d["abstained"] for d in scoring),
            "correct_unsupported_abstentions":sum(not d["supported_case"] and d["abstained"] for d in scoring)}

def run(cases,rubric,seed):
    check(cases,rubric)
    rng=random.Random(seed)
    rows=[]
    for c in cases:
        # Separate identity map from scorer/selector. A/B labels are randomized per item.
        order=[0,1]
        rng.shuffle(order)
        blind=[c["responses"][i].copy() for i in order]
        chosen,why=decide(blind)
        rev,rev_why=decide(blind[::-1])
        results=[score(x,c["reference"],c["sources"]) for x in blind]
        seq_recheck=[score(x,c["reference"],c["sources"]) for x in blind[::-1]]
        rows.append({"id":c["id"],"question":c["query"],"evidence":c["sources"],"reference":c["reference"],
           "blind_inputs":blind,"blind_scores":results,"source_labels_revealed_after_scoring":order,
           "position_invariant":same(chosen,rev) and why==rev_why and results==seq_recheck[::-1],
           "agreement_output":chosen,"selection_reason":why,"council":score(chosen,c["reference"],c["sources"]),
           "single_baseline":results[order.index(0)]})
    return {"lab":"Synthetic fixtures, no LLM, no judge API, no model-performance claims",
           "fixture_seed":seed,"rubric":rubric,"cases":rows,"position_invariant_cases":sum(r["position_invariant"] for r in rows),
           "strategies":{key:totals([r[key] for r in rows]) for key in ("single_baseline","council")},
           "resource_note":"Fixture candidates are not models or model samples. Zero API calls and cost incurred. A real single-vs-council latency or cost delta is not measured."}

def render(result):
    def tr(xs):return "<tr>"+"".join("<td>"+escape(str(x))+"</td>" for x in xs)+"</tr>"
    rows=result["cases"]
    entries=[tr((k,v["points"],v["max_points"],v["answered"],v["wrong_answer_or_support_on_answered"],v["supported_abstentions"])) for k,v in result["strategies"].items()]
    detail=[tr((r["id"],r["selection_reason"],r["single_baseline"]["points"],r["council"]["points"],r["position_invariant"])) for r in rows]
    return """<!doctype html><html lang=en><meta charset=utf-8><title>A06 Offline Council Evaluation</title>
<style>body{font:16px system-ui;max-width:65rem;margin:3rem auto;padding:0 1rem}th,td{padding:.6rem;text-align:left;border-bottom:1px solid #bbc}</style>
<h1>A06 · Offline Council Evaluation</h1><p>Hand-authored synthetic responses, no model inference or model-performance claim.</p>
<table><thead><tr><th>Strategy</th><th>Points</th><th>Max</th><th>Answered</th><th>Wrong / unsupported answers</th><th>Missed answerable cases</th></tr></thead><tbody>"""+ "".join(entries)+"""</tbody></table>
<h2>Case evidence</h2><table><thead><tr><th>Case</th><th>Selection</th><th>Baseline points</th><th>Council points</th><th>Same after seat swap</th></tr></thead><tbody>"""+ "".join(detail)+"""</tbody></table>
<p><a href=report.json>Blind answers, references, and full scoring audit</a></p><p>Agreement does not establish correctness. Model latency and costs were not measured.</p></html>
"""

def main():
    if sys.argv[1:2]==['review']:
        from evidence_council import main as review_main
        return review_main(sys.argv[2:])
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output",type=Path,required=True)
    ap.add_argument("--seed",type=int,default=4242)
    args=ap.parse_args()
    names=("cases.json","rubric.json")
    paths=[ROOT/"fixtures"/f for f in names]
    out=run(*(json.loads(p.read_text(encoding="utf-8")) for p in paths),args.seed)
    out["input_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
    args.output.mkdir(parents=True,exist_ok=False)
    (args.output/"report.json").write_text(json.dumps(out,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    (args.output/"report.html").write_text(render(out),encoding="utf-8")
    print(args.output/"report.html")

if __name__=="__main__":
    main()
