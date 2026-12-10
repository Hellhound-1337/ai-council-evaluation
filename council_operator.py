"""A06 offline council stress workbench using disclosed fictional cases only."""
import argparse,csv,hashlib,io,json
import a06

ROLES=('reader','verifier','reviewer')
SCENARIOS=('mirrored','dependent','independent')
# (task ID, known answer, source A text, role answers). None is a deliberate abstention.
# Short disclosed author examples, never loaded from the sealed evaluator.
FIXTURE=[
 ('fern-01',31,'Quartz review holds 31 minutes.',[(31,'A'),(31,'A'),(31,'A')]),
 ('fern-02',14,'Orchid shelf accepts 14 trays.',[(18,'A'),(18,'A'),(14,'A')]),
 ('fern-03',7,'The Amber batch needs 7 labels.',[(7,'A'),(7,'B'),(7,'A')]),
 ('fern-04',None,'No distributor is named.',[(9,'A'),None,None]),
 ('fern-05',None,'The counter remained off.',[None,None,None]),
 ('fern-06',23,'Twenty-three boxes, recorded as 23.',[(23,'A'),None,(23,'A')]),
 ('fern-07',11,'The Blue desk tracks 11 folders.',[(11,'A'),(11,'A'),None]),
 ('fern-08',55,'The total is 55 vouchers.',[(35,'A'),(35,'A'),(35,'A')]),
]
def val(x):
    return dict(a06.ABSTAIN) if x is None else dict(value=x[0],cite=x[1])
def dedupe(xs,label):
    if len(set(xs))!=len(xs):raise ValueError(f'{label} must not repeat')
    return xs
def parse_map(mappings):
    out={}
    for token in mappings:
        role,sep,group=token.partition('=')
        if role not in ROLES or not sep or group not in ('g1','g2','g3') or role in out:
            raise ValueError('assign each role at most once using reader=g1, verifier=g2, or reviewer=g3 (g1–g3 allowed)')
        out[role]=group
    return out
def decide(votes,quorum):
    # This function never gets gold. Each provenance group can count once.
    groups={}
    for r in votes:
        if r['answer']['value'] is not None:
            groups.setdefault(r['group'],[]).append(r['answer'])
    group_votes={}
    for g,answers in sorted(groups.items()):
        group_votes[g]=answers[0] if all(a06.same(answers[0],x) for x in answers) else None
    if any(a is None for a in group_votes.values()):return val(None),'within-group-conflict',group_votes
    vs=list(group_votes.values())
    if len(vs)<quorum:return val(None),'insufficient-independent-groups',group_votes
    if not all(a06.same(vs[0],x) for x in vs):return val(None),'between-group-disagreement',group_votes
    return vs[0],'exact-citation-agreement',group_votes
def scenario(name, ids, disabled, removed, overrides, quorum):
    groups={'reader':'g1','verifier':'g1' if name in ('mirrored','dependent') else 'g2','reviewer':'g3'}
    groups.update(overrides)
    # Mirroring is an explicit forced copy, so an override cannot split those copies.
    if name=='mirrored' and groups['reader']!=groups['verifier']:
        raise ValueError('mirrored reader and verifier must have the same group; remove the conflicting override or exclude mirrored')
    out=[]
    for ident,answer,claim,responses in FIXTURE:
        if ids and ident not in ids:continue
        declared={'A':claim,'B':'The separate cover legend does not answer this question.'}
        present={k:v for k,v in declared.items() if k not in removed}
        x=list(responses)
        if name=='mirrored':x[1]=x[0]
        votes=[]
        for role,resp in zip(ROLES,x):
            vac=role in disabled or (name=='mirrored' and role=='verifier' and 'reader' in disabled)
            reason='role-unavailable' if vac else 'authored-abstention' if resp is None else 'source-unavailable' if resp[1] not in present else 'submitted'
            votes.append(dict(role=role,group=groups[role],status=reason,answer=val(resp if reason=='submitted' else None)))
        result,why,group_votes=decide(votes,quorum)
        gold=val((answer,'A')) if answer is not None else val(None)
        graded=a06.score(result,gold,declared)
        out.append(dict(case=ident,available_source_ids=sorted(present),votes=votes,group_votes=group_votes,
                        decision=result,reason=why,score=graded))
    totals=a06.totals([r['score'] for r in out]);n=totals['cases'];m=totals['answered'];e=totals['wrong_answer_or_support_on_answered']
    return dict(scenario=name,groups=groups,coverage=dict(numerator=m,denominator=n,rate=m/n),
                selective_error=dict(numerator=e,denominator=m,rate=e/m if m else None),
                confidence_interval=None,interval_unavailable='Fixed disclosed authored examples, not an independent population sample.',
                totals=totals,cases=out)
def eval_all(names,ids,disabled,removed,overrides,quorum):
    runs=[scenario(x,ids,disabled,removed,overrides,quorum) for x in names]
    per_case=[]
    for i in range(len(runs[0]['cases'])):
        decisions={r['scenario']:{k:r['cases'][i][k] for k in ('decision','reason')} for r in runs}
        per_case.append(dict(case=runs[0]['cases'][i]['case'],scenario_differences=decisions,
          changed_decision=len({json.dumps(v['decision'],sort_keys=True) for v in decisions.values()})>1))
    fixture_sha=hashlib.sha256(json.dumps(FIXTURE,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    return dict(scope='Fixed authored synthetic evaluation only. Zero model/provider calls; no superiority or independence claims.',
                fixture_sha256=fixture_sha,quorum=quorum,unavailable_roles=disabled,unavailable_sources=removed,
                scenarios=runs,per_case=per_case)
def exports(d):
    out=io.StringIO(newline='')
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['case','scenario','decision','cite','reason','rubric_points','scenarios_disagree','fixture_sha256'])
    by={i['case']:i['changed_decision'] for i in d['per_case']}
    for sc in d['scenarios']:
        for r in sc['cases']:
            w.writerow([r['case'],sc['scenario'],r['decision']['value'],r['decision']['cite'],r['reason'],r['score']['points'],by[r['case']],d['fixture_sha256']])
    return out.getvalue()
def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--scenario',choices=SCENARIOS,action='append')
    p.add_argument('--case',choices=[x[0] for x in FIXTURE],action='append',default=[])
    p.add_argument('--disable-role',choices=ROLES,action='append',default=[])
    p.add_argument('--remove-source',choices=('A','B'),action='append',default=[])
    p.add_argument('--group',action='append',default=[],help='Override provenance: role=g1, g2 or g3; repeat for other roles')
    p.add_argument('--quorum',type=int,choices=(2,3),default=2)
    p.add_argument('--format',choices=('json','csv'),default='json')
    a=p.parse_args(argv)
    try:
        settings=[dedupe(a.scenario or list(SCENARIOS),'scenario'),dedupe(a.case,'case'),dedupe(a.disable_role,'role'),dedupe(a.remove_source,'source'),parse_map(a.group),a.quorum]
        r=eval_all(*settings)
    except ValueError as e:p.exit(2,f'A06 operator: {e}\n')
    print(exports(r) if a.format=='csv' else json.dumps(r,indent=2,allow_nan=False),end='' if a.format=='csv' else '\n')
if __name__=='__main__':main()
