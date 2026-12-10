"""No-model, no-action localhost operator workspace and reproducible audit."""
import argparse
from hashlib import sha256
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import re
from urllib.parse import parse_qs
import evidence_council as council
import actual_review_summary as actual_review
import corroboration_hint
import attended_packets as attended

ROOT=Path(__file__).resolve().parent
DEMO=ROOT/"fixtures"/"operator-demo.json"
MAX_BODY=council.MAX_INPUT*3+512
MAX_ATTENDED=attended.CAP*12+512
CSP="default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'"


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()


def report(packet):
    a=council.add_attended_contract(packet,council.evaluate(packet),"resource-hold",[],[])
    a["verification"]={"schema":"a06-operator-replay-v1","packet_sha256":sha256(canonical(packet)).hexdigest(),
                      "audit_body_sha256":sha256(canonical(a)).hexdigest(),
                      "scope":"Reproducible operator decision; no authenticity proof, model, or source actions."}
    return a


def verify(packet,supplied):
    expected=report(packet)
    if not isinstance(supplied,dict) or canonical(supplied)!=canonical(expected):
        raise ValueError("Audit does not exactly replay against the same authorized packet.")
    return expected["verification"]


def render_form(packet="",error=""):
    e=lambda x:escape(x,quote=True)
    warning=f'<p role="alert" class="err">{e(error)}</p>' if error else ""
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>A06 · Operator evidence council</title>
<style>body{{font:16px/1.55 system-ui;background:#edf3f8;color:#172d40;max-width:66rem;margin:auto;padding:1rem}}section{{background:#fff;padding:1rem;border:1px solid #d5dfe9;border-radius:12px;margin-bottom:1rem}}textarea{{display:block;width:100%;box-sizing:border-box;padding:.45rem}}label{{display:block;margin:.55rem 0}}button,input,textarea{{font:inherit}}a{{color:#124c74}}:focus-visible{{outline:3px solid #975411}}.err{{color:#90280e}}code{{overflow-wrap:anywhere}}</style></head>
<body><main><section><p>A06 · NO-MODEL RESEARCH WORKSPACE</p><h1>Evidence council review</h1>
<p>Compare exact source spans, determine which support depends on shared records, and preserve dissent. Operator proposals are not models. No provider, source tool, or external service can run here.</p>
<p><a href="/attended">Run an attended role-packet review</a></p><p><a href="/fictional-example">Load fictional operator example</a> · <a href="/">Clear form</a> · <a href="/actual-review">View aggregate actual task comparison</a></p></section>
<section><h2>Review an authorized packet</h2>{warning}
<form method="post" action="/review"><label for="packet">Typed council JSON (question, sources with lineage, viewpoints and exact citation offsets)</label>
<textarea name="packet" id="packet" rows="18" maxlength="{council.MAX_INPUT}" required>{e(packet)}</textarea>
<label><input type="checkbox" name="attest" value="approved" required> I am authorized to analyze this packet locally. Its audit contains short source excerpts.</label>
<button name="output" value="html">Review evidence</button> <button name="output" value="json">Download verifiable audit</button>
</form><p>A packet stays within this request. It is not saved by the server. Empty, malformed and oversized input is refused. Fenced examples and detected action instructions do not grant execution permission.</p></section></main></body></html>'''


def render_result(a):
    v=a["verification"]
    footer=('<section><h2>Reproducible audit</h2><p>Same-input replay is not publisher authentication.</p>'
            f'<p>Packet SHA-256: <code>{v["packet_sha256"]}</code><br>Audit body SHA-256: <code>{v["audit_body_sha256"]}</code></p>'
            '<p><a href="/">Review a new packet</a> · Use your browser Back button to return to the same inputs and export them.</p></section>')
    return council.render(a).replace("</main>",footer+"</main>")


def attended_form(inputs=None,error="",audit=None,hint=None):
    inputs=inputs or {}
    e=lambda x:escape(str(x),quote=True)
    scope=inputs.get('scope','fictional')
    boxes=''.join(f'<label for="{name}">{label}</label><textarea id="{name}" name="{name}" rows="{rows}" maxlength="{attended.CAP}">{e(inputs.get(name,""))}</textarea>'
                  for name,label,rows in [('packet','Evidence-only JSON',10),('reader','Reader response JSON (optional)',4),
                      ('verifier','Verifier response JSON (optional)',4),('rebuttal','Bound rebuttal JSON (optional)',4)])
    warning=f'<p role="alert">{e(error)}</p>' if error else ''
    view=''
    if audit:
        cards=[]
        for role in audit['role_trace']:
            a=role.get('original',{})
            r=role.get('rebuttal',{}).get('check',{})
            protocol=role.get('citation_protocol',{})
            tag=f' Citation offsets: {e(protocol["offset_origin"])}.' if protocol else ''
            cards.append(f'<li><strong>{e(role["role"])}</strong>: {e(a.get("decision",role["state"]))} '
                         f'{e(a.get("reason",""))}. Rebuttal: {e(r.get("decision","not supplied"))} {e(r.get("reason",""))}.{tag}</li>')
        single=audit['single_seat_before_challenge'] or {}
        decision=audit['council_result']
        view=f'<section aria-labelledby="result"><h2 id="result">Attended audit</h2><p>Deterministic council: {e(decision["status"])} ({e(decision.get("value",decision.get("reason","")))}). Dissent: {"yes" if audit["dissent"] else "no"}.</p><p>Original reader alone: {e(single.get("decision","not supplied"))} {e(single.get("value",single.get("reason","")))}.</p><ol>{"".join(cards)}</ol><p>Workspace calls and cost: 0. External latency, tokens and cost not supplied. Same evidence is not proof of statistical independence.</p><details><summary>Inspect full trace and counterfactual evidence checks</summary><pre>{e(attended.exact(audit).decode())}</pre></details></section>'
    if hint:
        options=[]
        for item in hint['candidate_spans']:
            options.append(f'<li><strong>{e(item["source_id"])}</strong> in declared lineage {e(item["lineage"])}. '
                           f'Code-point span {item["start"]}–{item["end"]}: <code>{e(item["quote"])}</code> '
                           f'(SHA-256 of source <code>{e(item["source_sha256"])}</code>).</li>')
        view+=(f'<section aria-labelledby="corroboration-title"><h2 id="corroboration-title">Additional source lines to inspect</h2>'
               f'<p>Both roles cited {e(hint["cited_source"])}. {e(hint["limit"])}</p><ol>{"".join(options)}</ol></section>')
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>A06 Attended evidence review</title>
<style>body{{font:1rem/1.5 system-ui;max-width:65rem;margin:auto;padding:1rem;background:#edf3f8;color:#172d40}}section{{background:white;padding:1rem;border:1px solid #cad9e4;border-radius:.65rem;margin:1rem 0}}label{{display:block;margin-top:.75rem}}textarea{{width:100%;box-sizing:border-box}}button,select,textarea{{font:inherit}}button{{margin:.4rem .2rem .4rem 0}}pre{{white-space:pre-wrap;overflow-wrap:anywhere}}a{{color:#124c74}}:focus-visible{{outline:3px solid #975411}}.skip{{position:absolute;transform:translateY(-180%)}}.skip:focus{{position:static;transform:none}}</style></head>
<body><a class="skip" href="#main">Skip to attended review</a><main id="main" tabindex="-1"><section><a href="/">Evidence council home</a><h1>Attended evidence review</h1>
<p>Prepare a reader and a verifier packet. Save each approval separately. This workspace only exports and checks files; it never sends evidence or contacts a provider. Review and redact the evidence before giving any export to a reviewer.</p>
<p><a href="/attended-example">Use editable fictional evidence</a> · <a href="/attended">Clear all inputs</a></p>{warning}</section>
{view}<section><h2>Evidence and original responses</h2><form action="/attended" method="post">
<label for="scope">Evidence classification</label><select id="scope" name="scope"><option value="fictional" {'selected' if scope=='fictional' else ''}>Fictional</option><option value="authorized-redacted" {'selected' if scope=='authorized-redacted' else ''}>Authorized redacted</option></select>
{boxes}
<label><input type="checkbox" name="attest" value="approved" required> I authorize this local review and know exports can include the submitted evidence or excerpts.</label>
<button name="action" value="reader">Download reader packet</button><button name="action" value="verifier">Download verifier packet</button>
<button name="action" value="quote-reader">Download reader exact-quote packet</button><button name="action" value="quote-verifier">Download verifier exact-quote packet</button>
<button name="action" value="challenge-reader">Challenge refused reader claim</button><button name="action" value="challenge-verifier">Challenge refused verifier claim</button>
<p>Optional review views can limit which original records each role receives; every record still governs the final checks. See the README for the exact packet format. A challenge can address an invalid citation or two valid citations from one declared dependency component. Download the challenge, obtain a separate reply, then paste it with both original replies unchanged. Conflicting explicit values remain unresolved.</p>
<button name="action" value="review">Verify and show trace</button><button name="action" value="download">Download verifiable attended audit</button>
</form><p>Keep the exact exported bytes and imported responses for later replay, using UTF-8 and LF line endings (browser form CRLF is normalized to LF). If a reviewer abstains, record null for value and citation. No submission or browser result authenticates a reviewer, and inputs are not stored by the service.</p></section></main></body></html>"""


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.request.settimeout(5)

    def log_message(self,*args):
        pass

    def reply(self,status,text,kind="text/html",name=None):
        raw=text.encode() if isinstance(text,str) else text
        self.send_response(status)
        for k,v in (("Content-Type",kind+"; charset=utf-8"),("Content-Length",str(len(raw))),("Cache-Control","no-store"),
                    ("X-Content-Type-Options","nosniff"),("Referrer-Policy","same-origin"),("Content-Security-Policy",CSP)):
            self.send_header(k,v)
        if name:self.send_header("Content-Disposition",'attachment; filename="'+name+'"')
        self.end_headers()
        self.wfile.write(raw)

    def trusted(self):
        host=f"127.0.0.1:{self.server.server_port}"
        return (self.headers.get_all("Host")==[host] and (self.headers.get_all("Origin") or []) in ([],["http://"+host])
                and self.headers.get("Sec-Fetch-Site")!="cross-site")

    def do_GET(self):
        if not self.trusted():return self.reply(403,"Use the exact local address.","text/plain")
        if self.path=="/":return self.reply(200,render_form())
        if self.path=="/attended":return self.reply(200,attended_form())
        if self.path=="/attended-example":return self.reply(200,attended_form({"packet":attended.evidence_example()}))
        if self.path=="/fictional-example":
            return self.reply(200,render_form(json.dumps(council.bounded(DEMO),indent=2,ensure_ascii=False)))
        if self.path in ("/actual-review","/actual-review.json"):
            try:a=actual_review.load()
            except ValueError as exc:return self.reply(503,actual_review.page(error=str(exc)))
            if self.path.endswith(".json"):
                return self.reply(200,json.dumps(a,indent=2,sort_keys=True)+"\n","application/json","A06-actual-review-aggregate.json")
            return self.reply(200,actual_review.page(a))
        self.reply(404,render_form(error="Local route not found."))

    def do_POST(self):
        if not self.trusted():return self.reply(403,"Use the exact local address.","text/plain")
        if self.path=="/attended":return self.attended_post()
        if self.path!="/review":return self.reply(404,render_form(error="No execution, model or other POST route exists."))
        form=""
        try:
            l=self.headers.get_all("Content-Length") or []
            if len(l)!=1 or not re.fullmatch(r"[1-9][0-9]{0,5}",l[0]) or self.headers.get("Transfer-Encoding") or self.headers.get("Content-Encoding"):
                raise ValueError("Expected a bounded local form.")
            n=int(l[0])
            if n>MAX_BODY:return self.reply(413,render_form(error="Packet exceeds the local request limit."))
            if self.headers.get_content_type()!="application/x-www-form-urlencoded":
                return self.reply(415,render_form(error="Use the browser form."))
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Incomplete local form.")
            f=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,encoding="utf-8",errors="strict",max_num_fields=3)
            if set(f)!={"packet","attest","output"} or any(len(v)!=1 for v in f.values()) or f["attest"]!=["approved"] or f["output"][0] not in ("html","json"):
                raise ValueError("Confirm authorized local review and choose a supported format.")
            form=f["packet"][0]
            b=form.encode()
            if not 0<len(b)<=council.MAX_INPUT:raise ValueError("Packet is empty or exceeds 32 KiB.")
            a=report(council.unique_json(b))
            if f["output"]==["json"]:return self.reply(200,json.dumps(a,indent=2,ensure_ascii=False,allow_nan=False)+"\n","application/json","A06-verifiable-audit.json")
            return self.reply(200,render_result(a))
        except (UnicodeError,ValueError,TypeError,KeyError,RecursionError) as e:
            return self.reply(422,render_form(form[:council.MAX_INPUT],error=("Review refused: "+str(e))[:240]))
        except OSError:
            return


    def attended_post(self):
        f={}
        try:
            h=self.headers.get_all("Content-Length") or []
            if len(h)!=1 or not re.fullmatch(r"[1-9][0-9]{0,5}",h[0]) or self.headers.get("Transfer-Encoding") or self.headers.get("Content-Encoding"):
                raise ValueError("Expected a bounded local form.")
            n=int(h[0])
            if n>MAX_ATTENDED:return self.reply(413,attended_form(error="Attended request exceeds the size limit."))
            if self.headers.get_content_type()!="application/x-www-form-urlencoded":
                return self.reply(415,attended_form(error="Use the local browser form."))
            raw=self.rfile.read(n)
            if len(raw)!=n:raise ValueError("Incomplete form.")
            q=parse_qs(raw.decode("ascii"),keep_blank_values=True,strict_parsing=True,encoding="utf-8",errors="strict",max_num_fields=7)
            if set(q)!={"packet","reader","verifier","rebuttal","scope","action","attest"} or any(len(v)!=1 for v in q.values()) or q["attest"]!=["approved"]:
                raise ValueError("Confirm authorization and submit each field once.")
            f={k:v[0] for k,v in q.items()}
            blobs={k:f[k].replace("\r\n","\n").encode() for k in ("packet","reader","verifier","rebuttal")}
            if max(map(len,blobs.values()))>attended.CAP:raise ValueError("Each input is limited to 16 KiB.")
            packet=attended.review_input(blobs["packet"],f["scope"])
            a=f["action"]; scope=f["scope"]
            if a in attended.ROLES:
                obj=attended.role_packet(packet,scope,a)
                return self.attended_download(obj,a+"-packet")
            if a in ("quote-reader","quote-verifier"):
                role=a.split("-")[1]
                return self.attended_download(attended.quote_role_packet(packet,scope,role),role+"-quote-packet")
            if a in ("challenge-reader","challenge-verifier"):
                role=a.split("-")[1]
                originals={r:(attended.role_response(blobs[r],packet,scope,r),blobs[r])
                           for r in attended.ROLES if blobs[r]}
                obj=attended.operator_challenge(packet,scope,role,originals)
                return self.attended_download(obj,role+"-challenge")
            if a not in ("review","download"):raise ValueError("Unknown attended operation.")
            obj=attended.audit(blobs["packet"],scope,blobs["reader"],blobs["verifier"],blobs["rebuttal"])
            if a=="download":return self.attended_download(obj,"audit")
            hint=corroboration_hint.review_hint(packet,obj)
            return self.reply(200,attended_form(f,audit=obj,hint=hint))
        except (UnicodeError,ValueError,TypeError,KeyError,RecursionError) as exc:
            f={k:v[:attended.CAP] for k,v in f.items()}
            return self.reply(422,attended_form(f,error=("Review refused: "+str(exc))[:240]))
        except OSError:
            return

    def attended_download(self,obj,name):
        raw=attended.exact(obj)
        return self.reply(200,raw,"application/json","A06-attended-"+name+".json")


def main(argv):
    p=argparse.ArgumentParser(prog="operator_workspace.py",description=__doc__)
    p.add_argument("--port",type=int,default=0)
    a=p.parse_args(argv)
    if not 0<=a.port<=65535:p.error("Port out of range.")
    with HTTPServer(("127.0.0.1",a.port),Handler) as server:
        print(f"http://127.0.0.1:{server.server_port}/",flush=True)
        try:server.serve_forever()
        except KeyboardInterrupt:pass


def verification_main(argv):
    p=argparse.ArgumentParser(prog="operator_workspace.py verify-audit",description="Verify a local operator audit; no network.")
    p.add_argument("packet",type=Path);p.add_argument("audit",type=Path)
    a=p.parse_args(argv)
    try:
        if a.audit.is_symlink():raise ValueError("Use a regular local audit.")
        with a.audit.open("rb") as f:raw=f.read(131073)
        if len(raw)>131072:raise ValueError("Audit exceeds 128 KiB.")
        z=verify(council.bounded(a.packet),council.unique_json(raw))
    except (OSError,ValueError,TypeError,RecursionError,UnicodeError) as e:p.exit(2,f"Audit refused: {e}\n")
    print(json.dumps(z,sort_keys=True))


if __name__=="__main__":
    import sys
    if sys.argv[1:2]==["verify-audit"]:verification_main(sys.argv[2:])
    else:main(sys.argv[1:])
