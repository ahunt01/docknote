"""Regenerate the static review page from real local evaluation results."""
from html import escape as h
import json
from pathlib import Path

x=json.loads(Path('results.json').read_bytes())
trace=x['trace']
def render(k):
    status,missing,damage=json.loads(k)
    return status if missing is None else f'{status} · {missing} / {damage}'

def table(only_misses=False):
    return ''.join(
        f"""<tr><td>{h(row['name'])}<small>{h(row['note']) or 'Blank note'}</small></td>
        <td>{row['ordered']} → {row['docket']} → {row['count']}</td>
        <td class="{'wrong' if not row['old'] else ''}">{render(row['before'])}</td>
        <td>{render(row['after'])}</td><td>{'Pass' if row['new'] else 'Check'}</td></tr>"""
        for row in x['rows'] if not only_misses or not row['old'])

head="""<thead><tr><th>Test case</th><th>Order → sent → in</th>
<th>Order rule</th><th>Docket rule</th><th>Equals</th></tr></thead>"""
total=trace['spans'][-1]['duration_ms']
def timing(t):
    return f'{t:,.2f} ms' if t else 'Below timer resolution'
spans=''.join(f"""<li><div><em>{i:02}</em> {h(span['name'])}</div>
<span>{h(step['summary'])}</span><div class="measure"><b style="width:{100*span['duration_ms']/max(total,.001):.3f}%"></b>{timing(span['duration_ms'])}</div></li>"""
    for i,(span,step) in enumerate(zip(trace['spans'][:-1],trace['steps'],strict=True),1))
text=f"""<!DOCTYPE html>
<html lang="en"><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Docknote • Evaluation</title>
<style>
*{{box-sizing:border-box}}
body{{font:16px/1.5 'Segoe UI',sans-serif;color:#193935;background:#f8f6ef;margin:0}}
main{{max-width:1150px;margin:auto;padding:22px 32px 64px}}
nav,article,header{{display:flex;gap:24px;align-items:center;justify-content:space-between}}
nav{{border-bottom:1px solid #b6c7bd;padding-bottom:19px}}
a{{color:inherit;text-underline-offset:4px}}nav a{{font-weight:650}}
h1,h2,big{{font:normal clamp(38px,4.3vw,66px)/1.06 Georgia,serif;letter-spacing:-.04em;margin:12px 0}}
h2{{font-size:clamp(30px,3.1vw,44px)}}p{{max-width:76ch;margin:10px 0}}
header{{margin:32px 0}}header div:first-child{{max-width:610px}}
em,nav,th,.score,sub,summary{{font:600 12px/1.5 Consolas,monospace;text-transform:uppercase;letter-spacing:.055em}}
em,.wrong{{color:#aa491c}}.score{{padding:20px;background:#e3ebdf;min-width:180px}}
big{{display:block;margin:4px 0;font-size:52px}}.score:first-child{{background:#f3e6d9}}
section{{margin:30px 0 44px;scroll-margin:22px}}
.wrap{{overflow-x:auto;margin-top:16px}}
table{{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px;text-align:left}}
td,th{{padding:11px 13px;border-bottom:1px solid #d6d9cd}}
th{{background:#214e45;color:white}}
td:first-child{{font-weight:600}}td:last-child{{color:#146042;font-weight:600}}
small{{display:block;font-size:13px;font-weight:400;color:#526760}}
li{{padding:15px 10px;display:grid;gap:24px;grid-template-columns:1fr 2fr 1fr;border-top:1px solid #d6d9cd;font-size:15px}}
ul{{padding:0;list-style:none}}li div:first-child{{font-weight:650}}
.measure{{font:13px Consolas,monospace;position:relative;padding-bottom:7px}}
.measure b{{height:4px;background:#d5703a;display:block;position:absolute;bottom:2px}}
aside{{background:#e3ebdf;padding:16px 22px;margin-top:18px}}
summary{{padding:15px;border:1px solid #b6c7bd;cursor:pointer}}
@media(max-width:880px){{header{{display:block}}article{{margin-top:22px}}.score{{flex:1;min-width:0;padding:12px}}
main{{padding:18px}}big{{font-size:36px}}li{{grid-template-columns:1fr;gap:5px}}nav,article{{gap:8px}}}}
</style>
<main><nav><a href="/">← Docknote</a><span>Future AGI · Local evaluation</span><a href="#trace">View trace ↓</a></nav>
<header><div><em>32 labelled examples / Fictional deliveries</em><h1>Check the right count.</h1>
<p>What happens when a shop orders 24 cartons but the supplier sends 16 today? All 16 can arrive in perfect condition. Comparing receipts with the full order creates a claim for eight missing cartons.</p></div>
<article><div class="score">Order rule<big>{int(x['baseline'])}/{x['total']}</big>Exact matches</div>
<div class="score">Docket rule<big>{int(x['current'])}/{x['total']}</big>Exact matches</div></article></header>
<section id="fix"><em>01 · The correction</em><h2>Five errors came from split shipments.</h2>
<p>The revised agent checks shortages against the carrier docket and tracks the rest of the order separately. Each result shows the decision followed by missing / damaged cartons.</p>
<div class="wrap"><table>{head}{table(True)}</table></div>
<aside>Future AGI’s <strong>Equals</strong> compared each complete decision and both counts with a hand-labelled answer. The only change between runs was the quantity used for the shortage check.</aside></section>
<section id="trace"><em>02 · Future AGI traceAI · In-memory exporter</em>
<h2>One load, two separate problems.</h2>
<p>The carrier listed 20 cartons. The receiver counted 18, including two damaged cartons. This recorded run has one parent span and {len(trace['steps'])} child spans. Inference ran on the local CPU.</p>
<ul>{spans}</ul><aside><strong>Review delivery · {timing(total)}</strong> · {h(trace['headline'])}. Durations below clock resolution appear as zero in the raw data. Timings vary by machine.</aside></section>
<section id="method"><em>03 · Limits</em><h2>What the test measures</h2>
<p>These 32 development examples exercise decisions on five fictional loads. They include overcounts, absent evidence and conflicting notes. {x['held']} produced no draft. Scores measure exact decisions and quantities on this set. They do not measure real-world accuracy or the usefulness of the model’s suggested inspection.</p>
<p>MiniLM ranks handbook passages and possible follow-up questions. The application checks eligibility and calculates counts in code. Free-form notes outside the supported grammar trigger human review. Nothing is sent to a supplier.</p>
<details><summary>Inspect all 32 expected decisions</summary><div class="wrap"><table>{head}{table()}</table></div></details></section>
<a href="/">← Back to the receiving desk</a></main></html>"""
Path('evaluation.html').write_text(text,encoding='utf8',newline='\n')
