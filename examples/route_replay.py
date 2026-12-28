"""Create a self-contained, offline replay of the measured prompt and answer pairs."""

import argparse
import json
from pathlib import Path

from .route_scores import COLUMNS, graded, summary


def build(directory):
    answers = json.loads((directory / "answers.json").read_text())
    measured = json.loads((directory / "summary.json").read_text())
    measured.pop("seconds")
    if summary(answers) != measured:
        raise ValueError("Recorded answers and counts differ")
    outputs = {}
    rows = []
    for r in answers:
        ids, correct = [], []
        for key in COLUMNS:
            value = tuple(r["answers"][key])
            ids.append(outputs.setdefault(value, len(outputs)))
            correct.append(None if r["target"] is None else graded(r, key))
        rows.append([r["task"], r["kind"], r["prediction"], r["reason"], r["prompt"],
                     r["target"], ids, correct, r["exact"]])
    return {"columns": COLUMNS, "outputs": list(outputs), "rows": rows}


def render(directory):
    payload = json.dumps(build(directory), separators=(",", ":"), allow_nan=False)
    return PAGE.replace("__DATA__", payload.replace("<", r"\u003c"))


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'">
<title>RankSpool · Automatic selection</title>
<style>
*{box-sizing:border-box}
body{background:#f6f5ed;color:#18312e;font:16px/1.5 -apple-system,BlinkMacSystemFont,system-ui,sans-serif;margin:0 auto;max-width:1160px;padding:16px 4% 42px}
header,.flex,nav{display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap}
header{padding-bottom:15px;border-bottom:1px solid #cad4cc}
b{font-weight:680} header b{font-size:19px}
small,.label{font:12px/1.5 ui-monospace,Menlo,monospace;letter-spacing:.065em;text-transform:uppercase}
h1{font-size:clamp(30px,4vw,50px);letter-spacing:-.046em;line-height:1.08;margin:26px 0 8px}
h2{font-size:18px;margin:0} p{margin:6px 0} .dim,small{color:#4b625d}
.metrics{display:grid;grid-template-columns:repeat(3,1fr);gap:1px;background:#cfdbd2;border:1px solid #cfdbd2;border-radius:15px;overflow:hidden;margin:20px 0}
.metrics div{background:#e1f0e5;padding:14px 18px} strong{font-size:clamp(23px,4vw,34px);display:block;letter-spacing:-.04em;line-height:1.2}
.main{display:grid;grid-template-columns:1fr 1.35fr;gap:17px;margin-top:15px}
section{background:#fffef9;border:1px solid #d3dad2;border-radius:16px;padding:19px;min-width:0}
button,select{font:inherit;color:inherit;padding:9px 12px;border:1px solid #b9cbc0;border-radius:9px;background:#fffef9;cursor:pointer}
button:hover,select:hover{background:#e0eee4}button:focus-visible,select:focus-visible{outline:3px solid #496eb4;outline-offset:2px}
button:disabled{opacity:.45;cursor:default}
nav{gap:8px}nav div{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
pre{font:14px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap;overflow-wrap:anywhere;margin:5px 0}
#prompt{font:600 20px/1.4 -apple-system,system-ui,sans-serif;margin:10px 0 22px}
#reference{padding:10px;border-radius:8px;background:#eef3ed}
.row{padding:11px 0;border-top:1px solid #e2e6df}.row:last-child{padding-bottom:0}
.good{color:#00654c}.bad{color:#9b3720}#why{font-size:15px;margin-bottom:22px}
footer{font-size:14px;color:#4b625d;margin-top:16px}
@media(max-width:740px){.main{grid-template-columns:1fr}.metrics div{padding:12px 8px}.metrics{font-size:13px}section{padding:15px}header small{font-size:10px}}
</style></head><body>
<header><b>RankSpool</b><small>Qwen3 0.6B · Offline replay</small></header>
<h1>Which skill did it choose?</h1>
<p class="dim">Explore the second blind test. Each example shows the request, the chosen skill and the recorded answers.</p>
<div class="metrics">
<div><strong id="accuracy"></strong>Correct routes</div><div><strong id="model"></strong>Correct without calculator</div>
<div><strong id="final"></strong>Correct with calculator</div></div>
<nav aria-label="Questions"><div>
<select id="task" aria-label="Task"><option value="">Every task</option><option value="math">Math</option>
<option value="python">Python</option><option value="json">JSON</option><option value="control">Control</option>
<option value="unknown">Unsupported or unclear</option></select>
<select id="filter" aria-label="Filter"><option value="all">All outcomes</option><option value="miss">Wrong route</option>
<option value="help">Calculator fixed</option><option value="wrong">Wrong final answer</option>
<option value="lost">Previous answer lost</option></select></div>
<div><button id="prev">Previous</button><span id="index"></span><button id="next">Next</button></div></nav>
<div class="main" id="cards" aria-live="polite">
<section><small id="kind"></small><pre id="prompt"></pre>
<h2 id="picked"></h2><p id="why"></p><small>Expected answer</small><pre id="reference"></pre><p id="note" class="dim"></p></section>
<section><div class="flex"><h2>Recorded answers</h2><small id="case"></small></div><div id="answers"></div></section>
</div>
<p id="empty" hidden>No cases match these filters. Choose another task or outcome.</p>
<footer>Route accuracy includes requests that should use the base model. Answer totals cover math, Python and JSON only.
Labelled rows supply the intended task. Automatic rows infer it from the question. The calculator only handles supported integer problems.
Code is displayed as text. A one-word response is required for the control score.</footer>
<script id="data" type="application/json">__DATA__</script>
<script>
'use strict';
const el=id=>document.getElementById(id);
const data=JSON.parse(el('data').textContent), rows=data.rows;
const isSkill=r=>!['control','unknown'].includes(r[0]);
const routed=r=>r[2]===(isSkill(r)?r[0]:'unknown');
const total=rows.filter(isSkill);
const names={python:'Python',json:'JSON',math:'Math',control:'Control',unknown:'Base model'};
el('accuracy').textContent=rows.filter(routed).length+' / '+rows.length;
for(const [id,k] of [['model',4],['final',5]])el(id).textContent=total.filter(r=>r[7][k]).length+' / '+total.length;
const filters={all:r=>true,miss:r=>!routed(r),help:r=>r[7][4]===false&&r[7][5],wrong:r=>r[7][5]===false,lost:r=>r[7][1]&&!r[7][5]};
const labels=['Base · labelled','Prior skills · labelled','New skills · labelled','Prior skills · automatic','New skills · automatic','Automatic with checks'];
const views=labels.map(label=>{
 const row=document.createElement('div'), bar=document.createElement('div');
 row.className='row';bar.className='flex';
 const name=document.createElement('b'), flag=document.createElement('span'), answer=document.createElement('pre');
 name.textContent=label;bar.append(name,flag);row.append(bar,answer);el('answers').append(row);
 return {answer,flag};
});
let selected=[],position=0;
function draw(){
 const empty=selected.length===0;
 el('cards').style.display=empty?'none':'';el('empty').hidden=!empty;
 el('index').textContent=empty?'0 / 0':(position+1)+' / '+selected.length;
 el('prev').disabled=el('next').disabled=selected.length<=1;
 if(empty)return;
 const r=selected[position], [type,kind,route,reason,prompt,target,ids,correct,exact]=r;
 el('case').textContent='Case '+(rows.indexOf(r)+1);
 el('kind').textContent=names[type]+' · '+kind;
 el('prompt').textContent=prompt;el('reference').textContent=target??'Route only';
 el('picked').textContent=names[route]+' · '+(routed(r)?'correct route':'wrong route');
 el('picked').className=routed(r)?'good':'bad';el('why').textContent=reason;
 el('note').textContent=exact===null?'No calculation applied.':'Independent calculation returned '+exact+'.';
 views.forEach(({answer,flag},i)=>{
   const [text,cut]=data.outputs[ids[i]];
   answer.textContent=(text||'(empty)')+(cut?' [cut short]':'');
   flag.textContent=correct[i]===null?'Ungraded':correct[i]?'Correct':'Incorrect';
   flag.className=correct[i]===null?'dim':correct[i]?'good':'bad';
 });
}
function refresh(){
 selected=rows.filter(r=>(!el('task').value||r[0]===el('task').value)&&filters[el('filter').value](r));
 position=0;draw();
}
el('prev').onclick=()=>{if(selected.length){position=(position+selected.length-1)%selected.length;draw()}};
el('next').onclick=()=>{if(selected.length){position=(position+1)%selected.length;draw()}};
el('task').onchange=el('filter').onchange=refresh;
refresh();
</script></body></html>"""


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("directory", type=Path)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    args.output.write_text(render(args.directory), encoding="utf-8")
