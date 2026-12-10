"""Closed fictional challenge/rebuttal trace. No models or outside I/O."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import a06
from council_operator import decide, val

HOME=Path(__file__).parent/'fixtures'
ROLES=('reader','verifier','reviewer')
MODES=('declared','shared-audit','without-audit')
CASES={
  # ID: typed records (number, lineage), submissions, optional rebuttal.
 'cobalt-count':({'A':(12,'g1'),'B':(12,'g2')}, ((17,'A'),(12,'A'),(12,'B')), (12,'A')),
 'moss-count':({'A':(20,'g1'),'B':(23,'g2')}, ((20,'A'),(20,'A'),(23,'B')), None),
 'opal-count':({'A':(8,'g1'),'B':(8,'g2')}, ((8,'A'),(8,'A'),(8,'B')), None),
 'reed-count':({'A':(None,'g1'),'B':(None,'g2')}, (None,None,(9,'B')), None),
}

def trace(ident,mode,quorum):
    facts, submissions, rebuttal=CASES[ident]
    sources={s:{'value':v,'declared_lineage':'g1' if mode=='shared-audit' and s=='B' else g}
             for s,(v,g) in facts.items() if not (mode=='without-audit' and s=='B')}
    def verify(candidate):
        if candidate is None:return 'no-claim'
        value,cite=candidate
        record=sources.get(cite)
        if record is None:return 'source-unavailable'
        if record['value'] is None:return 'source-has-no-number'
        return 'source-contradicts-claim' if record['value']!=value else 'source-supports-claim'
    stages=[]; active=[]
    for role,claim in zip(ROLES,submissions):
        first=verify(claim)
        decision=claim if first=='source-supports-claim' else None
        reply=rebuttal if role=='reader' and first=='source-contradicts-claim' else None
        reply_result=verify(reply) if reply else None
        if reply_result=='source-supports-claim':decision=reply
        stages.append(dict(role=role,proposal=val(claim),challenge=first,
                           rebuttal=val(reply) if reply else None,rebuttal_check=reply_result,
                           admitted=val(decision)))
        if decision:
            number,cite=decision
            # The unchanged engine requires exact value+reference agreement.
            # Map to one stable *internal* claim citation, and retain submitted
            # original source IDs separately. Equality across corroborating
            # source letters thus means equal numbers, not identical letters.
            active.append(dict(role=role, group=sources[cite]['declared_lineage'],
                               answer=val((number,'typed-claim'))))
    choice,reason,groups=decide(active,quorum)
    evidence_sources=sorted({s['admitted']['cite'] for s in stages if s['admitted']['value']==choice['value']
                       and s['admitted']['cite'] is not None})
    return dict(case=ident,scenario=mode,evidence=sources,steps=stages,
                source_group_votes={g:None if v is None else v['value'] for g,v in groups.items()},
                decision_value=choice['value'],decision_evidence=evidence_sources,
                reason=reason,dissent=(any(v is None for v in groups.values()) or
                    len({v['value'] for v in groups.values() if v is not None})>1))

def choices(items,allowed):
    if len(set(items))!=len(items) or any(x not in allowed for x in items):
        raise ValueError('select distinct closed cases and scenarios')
    return items

def score(records):
    raw=(HOME/'challenge-truth.json').read_bytes()
    labels=json.loads(raw)
    if set(labels)!=set(CASES) or any(type(v) not in (type(None),int) for v in labels.values()):
        raise ValueError('invalid separate truth fixture')
    out={}
    for row in records:
        v=row['decision_value']; ref=labels[row['case']]
        totals=out.setdefault(row['scenario'],dict(cases=0,answered=0,correct_answered=0,
                                                 wrong_answered=0,correct_unsupported_abstentions=0))
        totals['cases']+=1;totals['answered']+=v is not None
        totals['correct_answered']+=v is not None and v==ref
        totals['wrong_answered']+=v is not None and v!=ref
        totals['correct_unsupported_abstentions']+=v is None and ref is None
    return dict(truth_sha256=hashlib.sha256(raw).hexdigest(),by_scenario=out)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--case',action='append',choices=tuple(CASES))
    p.add_argument('--scenario',action='append',choices=MODES)
    p.add_argument('--quorum',type=int,choices=(2,3),default=2)
    p.add_argument('--score',action='store_true',help='read separate disclosed fictional labels after all decisions')
    a=p.parse_args()
    try:
        cases=choices(a.case or list(CASES),CASES); modes=choices(a.scenario or list(MODES),MODES)
        records=[trace(i,m,a.quorum) for m in modes for i in cases]
        obj=dict(scope='Authored typed fictional science; no models, tools, autonomy or actual independence claims.',
            rules='Exact numbers and typed source support; copies of one declared lineage count once; disagreement or inadequate provenance abstains.',
            quorum=a.quorum,records=records)
        if a.score:obj['evaluation']=score(records)
        print(json.dumps(obj,indent=2,allow_nan=False))
    except (ValueError,OSError) as e:p.exit(2,f'A06 challenge: {e}\n')
if __name__=='__main__':main()
