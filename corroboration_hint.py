"""Read-only provenance hint. Does not enter the council audit or vote."""
import re
import unicodedata

import evidence_council as council


def context(text,start,end):
    txt=unicodedata.normalize('NFKC',text[:start]+text[end:]).casefold()
    return tuple(re.findall(r'[^\W_]+',txt, re.UNICODE))


def review_hint(packet,audit):
    decision=audit['council_result']
    if (audit['dissent'] or decision.get('status')!='abstain'
        or decision.get('reason')!='insufficient-distinct-support-components'):
        return None
    roles=audit['role_trace']
    if len(roles)!=2 or any(r.get('rebuttal') or r.get('original',{}).get('decision')!='admitted' for r in roles):
        return None
    a,b=(r['original'] for r in roles)
    if (a['citation']['source_id']!=b['citation']['source_id'] or a['value']!=b['value']
        or a['component']!=b['component']):
        return None
    sources={s['id']:s for s in packet['sources']}
    key=a['citation']['source_id']; anchor=sources[key]
    if anchor['upstream']:return None
    metric,kind=packet['metric'],packet['kind']
    allfacts={k:council.operator_facts(s['text'],metric,kind) for k,s in sources.items()}
    anchor_facts=allfacts[key]
    if len(anchor_facts)!=1:return None
    if any(v!=a['value'] for facts in allfacts.values() for _,v in facts.values()):return None
    lineage={member:component for component,members in audit['support_components'].items() for member in members}
    surrounding=context(anchor['text'],a['citation']['start'],a['citation']['end'])
    if len(surrounding)<2:return None
    candidates={}
    for k,src in sources.items():
        if lineage[k]==a['component'] or src['upstream'] or len(allfacts[k])!=1:continue
        (start,end),(quote,value)=next(iter(allfacts[k].items()))
        candidate_context=context(src['text'],start,end)
        if value!=a['value'] or candidate_context==surrounding or len(candidate_context)<2:continue
        candidates.setdefault(lineage[k],{'source_id':k,'lineage':src['lineage'],'component':lineage[k],
                             'start':start,'end':end,'quote':quote,'source_sha256':council.sha(src['text']),
                             'quote_sha256':council.sha(quote)})
    if not candidates:return None
    return {'cited_source':key,'candidate_spans':list(candidates.values())[:4],'adjudication_changed':False,
            'limit':'The workspace found matching explicit records in distinct declared source groups. No reviewer cited these candidate lines. Declared separation is not proof of original or statistically independent evidence. The council did not change its abstention.'}
