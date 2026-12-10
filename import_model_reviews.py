"""Import already-completed, operator-attested review files; never runs a model."""
import argparse
from hashlib import sha256
import hmac
import json
from pathlib import Path
import re

import a06

EVIDENCE='a06-external-evidence-only-v1'
REVIEW='a06-external-review-output-v1'
SEALED='a06-external-reviewed-pair-v1'
RESULT='a06-external-review-score-v1'
ATTEST='operator-attested-configured-task'
CONTROL='fictional-negative-control'
CAP=65536
HEX=re.compile('[a-f0-9]{64}',re.ASCII)
TOKEN=re.compile('[a-zA-Z0-9_][a-zA-Z0-9_.:/-]{0,95}',re.ASCII)
ID=re.compile('[a-z][a-z0-9_-]{0,31}',re.ASCII)
RUBRIC=Path(__file__).resolve().parent/'fixtures'/'rubric.json'
SEED=4242


def require(ok,msg):
    if not ok:raise ValueError(msg)


def digest(raw):return sha256(raw).hexdigest()


def canonical(x):return (json.dumps(x,sort_keys=True,ensure_ascii=False,allow_nan=False,indent=2)+'\n').encode()


def verify_digest(raw,claimed):
    require(isinstance(claimed,str) and HEX.fullmatch(claimed) and hmac.compare_digest(digest(raw),claimed),
            'Detached SHA-256 does not match exact supplied bytes.')


def read(path):
    require(path.is_file() and not path.is_symlink(),'Choose a regular authorized local file.')
    with path.open('rb') as f:b=f.read(CAP+1)
    require(0<len(b)<=CAP,'File must be 1–65,536 bytes.')
    return b


def jsondata(raw):
    def pairs(items):
        out={}
        for k,v in items:
            require(k not in out,'Duplicate JSON key.')
            out[k]=v
        return out
    def invalid(_):raise ValueError('Non-finite value refused.')
    return json.loads(raw,object_pairs_hook=pairs,parse_constant=invalid)


def keys(x,names):return type(x) is dict and set(x)==set(names.split())


def token(x,pattern=TOKEN):return type(x) is str and bool(pattern.fullmatch(x))


def printable(x,limit):
    if type(x) is not str or not 1<=len(x)<=limit:return False
    return all(y.isprintable() or y in '\n\t' for y in x)


def evidence(raw):
    obj=jsondata(raw)
    require(keys(obj,'schema cases') and obj['schema']==EVIDENCE,'Expected an evidence-only fictional packet with no labels or outputs.')
    require(type(obj['cases']) is list and 2<=len(obj['cases'])<=25,'Use 2–25 bounded cases.')
    ids=set()
    for c in obj['cases']:
        require(keys(c,'id query sources') and token(c['id'],ID) and c['id'] not in ids,
                'Invalid, duplicate, or labeled evidence case.')
        require(printable(c['query'],400) and type(c['sources']) is dict and 1<=len(c['sources'])<=8 and
                all(token(k,ID) and printable(v,1200) for k,v in c['sources'].items()),'Invalid evidence text or source key.')
        ids.add(c['id'])
    return obj['cases'],ids


def responses(x,ids):
    require(type(x) is dict and set(x)==ids,'Each response must match every case ID exactly once.')
    for r in x.values():
        require(a06.is_valid(r) and (r['cite'] is None or token(r['cite'],ID)) and
                (type(r['value']) is not str or printable(r['value'],160)) and
                (type(r['value']) is not int or abs(r['value'])<=10**9),
                'Use the exact typed value/citation schema or null/null.')
    return x


def review(raw,psha,ids):
    o=jsondata(raw)
    require(keys(o,'schema classification packet_sha256 task configured_model provider receipt_scope responses') and o['schema']==REVIEW,
            'Invalid completed review import envelope.')
    require(o['classification'] in (ATTEST,CONTROL) and o['packet_sha256']==psha and
            all(token(o[k]) for k in ('task','configured_model','provider')) and o['receipt_scope']=='operator-recorded',
            'Require matching exact evidence fingerprint and bounded operator-recorded task attribution.')
    require(o['classification']!=CONTROL or o['provider']=='fictional','Control cannot claim an actual provider.')
    require(o['classification']!=ATTEST or o['provider']!='fictional','Fictional receipt cannot claim real inference.')
    responses(o['responses'],ids)
    return o


def freeze(evidence_raw,first_raw,second_raw):
    _,ids=evidence(evidence_raw)
    ph=digest(evidence_raw)
    a,b=review(first_raw,ph,ids),review(second_raw,ph,ids)
    require(a['classification']==b['classification'],'Do not compare one model receipt to a control as two executed tasks.')
    require(a['task']!=b['task'],'Separate task references required; a mirrored output is not a second task.')
    require(a['classification']!=ATTEST or a['configured_model']!=b['configured_model'],
            'Distinct configured model identities required for this comparison.')
    return {'schema':SEALED,'packet_sha256':ph, 'review_raw_sha256':[digest(first_raw),digest(second_raw)],
            'review_files_utf8':[first_raw.decode('utf-8'),second_raw.decode('utf-8')],
            'classification':a['classification'],'same_declared_provider':a['provider']==b['provider'],
            'shared_identical_input':True,'provider_cryptographic_attestation':False,
            'statistical_independence_claimed':False,
            'baseline':'first dispatched task, predeclared independent of results'}


def bind(eraw,raw,expected):
    verify_digest(raw,expected)
    s=jsondata(raw)
    require(type(s) is dict and s.get('schema')==SEALED and type(s.get('review_files_utf8')) is list and
            len(s['review_files_utf8'])==2 and all(type(x) is str for x in s['review_files_utf8']),
            'Invalid imported review seal.')
    first,second=[x.encode() for x in s['review_files_utf8']]
    require(canonical(freeze(eraw,first,second))==raw,'Review seal does not deterministically reopen.')
    return s,first,second


def analyze(eraw,sraw,sealsha,keyraw,keysha):
    s,first,second=bind(eraw,sraw,sealsha)
    verify_digest(keyraw,keysha)
    cs,ids=evidence(eraw)
    a,b=[review(r,s['packet_sha256'],ids) for r in (first,second)]
    labels=responses(jsondata(keyraw),ids)
    require(all(labels[c['id']]['cite'] is None or labels[c['id']]['cite'] in c['sources'] for c in cs),
            'Scoring key references an unknown source.')
    data=[{**c,'reference':labels[c['id']],'responses':[a['responses'][c['id']],b['responses'][c['id']]]} for c in cs]
    rubric=jsondata(read(RUBRIC))
    scored=a06.run(data,rubric,SEED)
    reversed_seat=a06.run([{**c,'responses':c['responses'][::-1]} for c in data],rubric,SEED)
    strategies={'predeclared_single':scored['strategies']['single_baseline'],
                'second_single':reversed_seat['strategies']['single_baseline'],'agreement_or_abstention':scored['strategies']['council']}
    records=[]
    for c,r in zip(data,scored['cases']):
        records.append({'id':c['id'],'first':c['responses'][0],'second':c['responses'][1],
                        'reference':c['reference'],'selection':r['agreement_output'],'reason':r['selection_reason'],
                        'uncited_or_unknown_answer_sources':[i for i,out in enumerate(c['responses'],1)
                            if out['value'] is not None and out['cite'] not in c['sources']],
                        'position_invariant':r['position_invariant']})
    return {'schema':RESULT,'classification':s['classification'],'review_tasks':[
                 {k:entry[k] for k in ('task','configured_model','provider','receipt_scope')} for entry in (a,b)],
            'packet_sha256':s['packet_sha256'],'seal_sha256':sealsha,'answer_key_sha256':keysha,
            'review_raw_sha256':s['review_raw_sha256'],'original_rubric_sha256':digest(read(RUBRIC)),
            'original_scorer_sha256':digest(read(Path(a06.__file__))),
            'same_declared_provider':s['same_declared_provider'],'shared_identical_input':True,
            'provider_cryptographic_attestation':False,'statistical_independence_claimed':False,
            'scope':'Fictional evidence only and small authored sample. Configured task identities are recorded by an operator; not provider-signed. Shared evidence and provider can correlate failures. No inference was called by this importer.',
            'strategies':strategies,'positions_checked':scored['position_invariant_cases'],'cases':records}


def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='cmd',required=True)
    f=sub.add_parser('freeze')
    g=sub.add_parser('score')
    for m in (f,g):
        m.add_argument('--packet',type=Path,required=True)
        m.add_argument('--output',type=Path,required=True)
    for k in ('first','second'):f.add_argument('--'+k,type=Path,required=True)
    for k in ('seal','labels'):g.add_argument('--'+k,type=Path,required=True)
    for k in ('seal-sha256','labels-sha256'):g.add_argument('--'+k,required=True)
    a=p.parse_args(argv)
    try:
        eraw=read(a.packet)
        if a.cmd=='freeze':out=freeze(eraw,read(a.first),read(a.second))
        else:
            sraw=read(a.seal)
            # Bad pre-score seal cannot open the separately held reference key.
            bind(eraw,sraw,a.seal_sha256)
            out=analyze(eraw,sraw,a.seal_sha256,read(a.labels),a.labels_sha256)
        data=canonical(out)
        with a.output.open('xb') as f:f.write(data)
        print(digest(data))
    except (OSError,ValueError,UnicodeError,KeyError,TypeError,RecursionError) as exc:p.error(str(exc))

if __name__=='__main__':main()
