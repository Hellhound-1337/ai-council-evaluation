"""Read-only display of an exact aggregate historical model-task result."""
from hashlib import sha256
from html import escape
from pathlib import Path
import json

FILE=Path(__file__).resolve().parent/'fixtures'/'actual-review-aggregate.json'
PIN='23e02cca65c94e9cefe41032db34583cd26beff0742effc1c0f25bd689342417'
LABELS={'predeclared_single':'Predeclared single task','second_single':'Second task alone',
        'agreement_or_abstention':'Agreement / abstention council'}


def load(path=None):
    try:
        with (FILE if path is None else path).open('rb') as f:b=f.read(12001)
    except OSError as e:
        raise ValueError('Committed aggregate is unavailable. No replacement evidence used.') from e
    if not 0<len(b)<=12000 or sha256(b).hexdigest()!=PIN:
        raise ValueError('Committed aggregate fingerprint mismatch. No replacement evidence used.')
    return json.loads(b)


def page(data=None,error=None):
    e=lambda x:escape(str(x),quote=True)
    if error:
        body=f'<section role="alert"><h2>Archived result unavailable</h2><p>{e(error)}</p></section>'
    else:
        rows=''.join(f'<tr><th scope="row">{e(name)}</th><td>{data["strategies"][k]["points"]}/{data["strategies"][k]["max_points"]}</td>'
                     f'<td>{data["strategies"][k]["answered"]}/{data["fictional_case_count"]}</td>'
                     f'<td>{data["strategies"][k]["correct_unsupported_abstentions"]}</td></tr>'
                     for k,name in LABELS.items())
        provenance='; '.join(e(x['configured_model'])+' ('+e(x['role'])+')' for x in data['configured_seats'])
        body=f'''<section><h2>Actual task result</h2><p>{e(data["source"])};
configured seats: {provenance}. Same provider and identical fictional evidence.
Task configuration is operator-recorded, not verified or signed by a provider.
The operator-authored example is a separate exercise.</p>
<p><strong>{data["selection_counts"]["disagreement_review"]} disagreements · {data["points_uplift_vs_predeclared_single"]} points of uplift</strong>
against the predeclared single answer. {data["selection_counts"]["agreement"]} accepted agreements,
{data["selection_counts"]["both_abstained"]} paired abstentions; {data["position_invariant_cases"]} seat swaps checked.</p>
<div class="scroll" role="region" aria-labelledby="comparison" tabindex="0"><table><caption id="comparison">Original exact score and abstention</caption>
<thead><tr><th scope="col">Method</th><th scope="col">Points</th><th scope="col">Answered</th><th scope="col">Correct unsupported abstentions</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p>Ten authored fictional cases do not measure disagreement calibration, general model quality or live provider latency. Statistical independence not established.</p>
<p>Only aggregate counts are included. No transcripts, raw held cases, answer keys, credentials or runtime actions are available from this workspace.</p>
<p><a href="/actual-review.json">Download pinned aggregate JSON</a></p></section>'''
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>A06 · Actual task comparison</title>
<style>*{{box-sizing:border-box}}body{{font:1rem/1.55 system-ui;background:#edf3f8;color:#172d40;margin:0}}main{{max-width:66rem;margin:auto;padding:1rem}}
section{{background:#fff;padding:1rem;border:1px solid #d5dfe9;border-radius:12px;margin-bottom:1rem;min-width:0;overflow-wrap:anywhere}}
.scroll{{overflow:auto;max-width:100%}}table{{border-collapse:collapse;width:100%;min-width:28rem}}td,th,caption{{text-align:left;padding:.45rem;border-bottom:1px solid #becbd9}}
a{{color:#124c74}}:focus-visible{{outline:3px solid #975411}}.skip{{position:absolute;transform:translateY(-160%)}}.skip:focus{{position:static;transform:none}}</style></head>
<body><a class="skip" href="#main">Skip to actual task evidence</a><main id="main" tabindex="-1"><p><a href="/">Return to no-model operator workspace</a></p>
<h1>Actual task comparison</h1><p>This view replays already completed evidence only. No model is invoked here.</p>{body}</main></body></html>'''
