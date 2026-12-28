"""Build a self-contained, offline comparison from a completed three-skill test.

python3.11 -m examples.skills_replay --eval runs/trio-v2/eval --output Compare.html
"""

import argparse
import json
from pathlib import Path

TASKS = ("math", "python", "json", "control")
VARIANTS = {
    "0,0,0": "Original", "1,0,0": "Math", "0,1,0": "Python", "0,0,1": "JSON",
    "1,1,0": "Math + Python", "1,0,1": "Math + JSON", "0,1,1": "Python + JSON",
    "1,1,1": "All three", "resolved": "Chosen plan",
}


def _summary(rows, answers):
    if not rows or len(rows) != len(answers):
        raise ValueError("Missing or incomplete test cases")
    counts = dict(cases=len(rows), correct=0, valid=0, capped=0, kinds={})
    for row, result in zip(rows, answers, strict=True):
        kind = counts["kinds"].setdefault(row["kind"], dict(cases=0, correct=0))
        correct, valid, reason = result["correct"], result["valid"], result["reason"]
        if (type(correct) is not bool or type(valid) is not bool
                or correct != (reason == "ok") or valid != (reason in ("ok", "wrong_value"))
                or not isinstance(result["output"], str)):
            raise ValueError("Inconsistent recorded answer")
        counts["correct"] += correct
        counts["valid"] += valid
        counts["capped"] += reason == "token_limit"
        kind["cases"] += 1
        kind["correct"] += correct
    return counts


def replay(directory):
    """Recompute totals, then retain only representative examples and distinct outputs."""
    def read(name):
        return json.loads((directory / name).read_text(encoding="utf-8"))

    report, policy = read("test.json"), read("policy.json")
    if report["split"] != "test" or report["skills"] != list(TASKS[:3]):
        raise ValueError("Expected the three-skill test report")
    if any(report[k] != policy[k] for k in ("skills", "model_id", "packages")):
        raise ValueError("Policy and test identify different skills, models or packages")
    variants = VARIANTS.copy()
    if "confirmation" in policy:
        selected = variants.pop("resolved")
        variants.update(proposal="First plan", resolved=selected)
    data = dict(decision=policy["decision"], routes=policy["routes"], names=list(variants.values()),
                prefill=report.get("prefill", {}), limits=report["limits"], tasks={}, examples=[])
    if (directory.parent / "calibration.json").is_file():
        calibration = read("../calibration.json")
        if calibration["model_id"] != report["model_id"] or calibration["split"] != "valid":
            raise ValueError("Math calibration belongs to a different run")
        data["mathScale"] = calibration["scale"]
    outputs, questions = {}, {}

    def output(answer):
        pair = (answer["output"], answer["reason"])
        return outputs.setdefault(pair, len(outputs))

    for task in TASKS:
        log = read(f"test-{task}.json")
        rows, answers = log["cases"], log["answers"]
        if log["scores"] != report["tasks"][task] or set(answers) != set(variants):
            raise ValueError(f"Incomplete or mismatched {task} test")
        base = answers["0,0,0"]
        scores = []
        for key in variants:
            series = answers[key]
            totals = _summary(rows, series)
            if totals != log["scores"][key]:
                raise ValueError(f"Score does not match recorded answers for {task} at {key}")
            fixed, broken, misses = [], [], []
            for i, (old, new) in enumerate(zip(base, series, strict=True)):
                if old["correct"] and not new["correct"]:
                    broken.append(i)
                elif not old["correct"]:
                    (fixed if new["correct"] else misses).append(i)
            picks = []
            for group in ([0], fixed, broken, misses):
                if not group:
                    picks.append(None)
                    continue
                i = group[0]
                if (task, i) not in questions:
                    row = rows[i]
                    questions[task, i] = len(data["examples"])
                    data["examples"].append([i+1, row["kind"], row["prompt"], row["target"], output(base[i])])
                picks.append([questions[task, i], output(series[i])])
            scores.append(dict(right=totals["correct"], valid=totals["valid"], capped=totals["capped"],
                               counts=[len(fixed), len(broken), len(misses)], picks=picks))
        data["tasks"][task] = dict(size=len(rows), scores=scores)
    data["outputs"] = list(outputs)
    return data


def render(directory):
    # Model text is opaque data. It cannot close the JSON script element.
    payload = json.dumps(replay(directory), separators=(",", ":"), allow_nan=False)
    return _PAGE.replace("__RESULTS__", payload.replace("<", r"\u003c"))


_PAGE = r"""<!doctype html>
<html lang="en">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>Three skills, one model · RankSpool</title>
<style>
:root{--paper:#f6f5ed;--ink:#182d2a;--mint:#daeee0;--leaf:#006248;--muted:#4a635b;--rule:#ccd6cd;--rust:#9e361d;--mono:ui-monospace,Menlo,monospace}
*{box-sizing:border-box}
body{margin:auto;padding:0 4%;max-width:1390px;background:var(--paper);color:var(--ink);font:16px/1.45 -apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}
header,.brand,.row,.tools,footer{display:flex;align-items:center;justify-content:space-between;gap:10px;flex-wrap:wrap}
header,footer{padding:16px 0;border-bottom:1px solid var(--rule)}
.brand{font-size:20px;font-weight:720;letter-spacing:-.65px}
.label{font:600 12px/1.45 var(--mono);letter-spacing:.07em;text-transform:uppercase;color:var(--muted)}
h1,h2,h3,p,pre{margin:0}
h1{font:normal clamp(38px,4.5vw,60px)/1.03 Georgia,serif;letter-spacing:-.045em;text-wrap:balance}
h2{font-size:18px;letter-spacing:-.02em}
h3{font-size:15px}
p,footer{color:var(--muted)}
.intro,.grid,.pair,.notes{display:grid;gap:19px}
.intro{grid-template-columns:1.65fr 1fr;align-items:center;margin:26px 0}
.intro p{font-size:16px;max-width:710px;margin-top:10px}
.plan{border-left:3px solid var(--leaf);padding-left:20px}
.plan p{font-size:15px;margin-top:5px}
.grid{grid-template-columns:1fr 1.08fr;align-items:start}
section{background:white;border:1px solid #becdc2;border-radius:16px;min-width:0;overflow:hidden;box-shadow:0 4px 22px #18382d06}
.inner{padding:18px 20px}
.caption{font-size:14px;line-height:1.5}
table{width:100%;border-collapse:collapse;font-size:14px;white-space:nowrap;font-variant-numeric:tabular-nums}
td,th{text-align:right;padding:9px 7px;border-bottom:1px solid #dee5dd}
th:first-child{text-align:left;padding-left:0}
thead th{font-size:13px;color:var(--muted)}
tbody th{padding:3px 0}
tbody tr:last-child>*{border-bottom:none}
tbody tr.selected{background:#e7f4eb}
td{position:relative;min-width:55px}
td.on,th.on{color:var(--leaf);font-weight:750}
td:after{content:"";position:absolute;height:3px;bottom:3px;right:7px;width:var(--bar);background:#a9c7b8}
td.on:after{background:var(--leaf)}
button{line-height:1.25;font-family:inherit;font-size:14px;font-weight:600;color:var(--ink);background:#fff;border:1px solid #b9cabe;border-radius:8px;cursor:pointer;padding:9px 11px}
th button{width:100%;text-align:left;border-color:transparent;background:none}
button:enabled:hover{background:#edf4eb}
button[aria-pressed=true],button[aria-pressed=true]:hover{color:white;background:var(--ink);border-color:var(--ink)}
button:focus-visible,summary:focus-visible{outline:3px solid #ca6b00;outline-offset:1px}
button:disabled{cursor:default;background:#f3f5f2;color:#566961;border-color:#e1e6e0}
.tools{justify-content:flex-start;gap:6px}
#tasks{margin:12px 0}
#stats{font-size:14px;margin:4px 0 14px}
#score{font:normal 34px/1.1 Georgia,serif;font-variant-numeric:lining-nums;letter-spacing:-.03em}
#delta{font-weight:650;font-size:14px}
.good{color:var(--leaf)}.bad{color:var(--rust)}
#line{margin-top:16px;border-top:1px solid var(--rule);padding-top:14px}
#prompt{white-space:pre-wrap;font:normal 22px/1.25 Georgia,serif;margin:7px 0 12px}
#reference{font:14px/1.5 var(--mono);padding:6px 0 12px}
.pair{grid-template-columns:1fr 1fr;gap:9px}
.pair article:only-child,.pair article:first-child:has(+[hidden]){grid-column:1/-1}
.pair article{background:#f1f4ef;padding:13px;border-radius:10px;min-width:0}
.pair article:last-child{background:#e3f1e5}
.pair article.missed{background:#fcf0e9}
.verdict{font-size:13px;font-weight:650;margin:9px 0 0}
pre{font:14px/1.5 var(--mono);white-space:pre-wrap;overflow-wrap:anywhere;unicode-bidi:plaintext}
.pair pre{margin-top:8px}
#tip{margin-top:12px}
.notes{grid-template-columns:repeat(3,1fr);gap:22px;margin:20px 0}
.notes p{font-size:14px;margin-top:3px}
footer{border-top:1px solid var(--rule);font-size:13px;border-bottom:none}
.sr{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden;white-space:nowrap}
.scroll{overflow-x:auto;padding:4px;margin:0 -4px}
@media(max-width:1080px){body{padding:0 2.5%}.inner{padding:15px 13px}.grid{gap:10px}.tools button,th button{font-size:13px;padding:8px}td,th{padding-inline:5px}}
@media(max-width:920px){body{padding:0 5%}.grid,.intro,.notes{grid-template-columns:1fr}.notes{gap:13px}.intro{margin:18px 0}.inner{padding:18px}.tools button{padding:10px 12px}}
@media(max-width:520px){.pair{grid-template-columns:1fr}.inner{padding:14px 11px}table{font-size:12px}td,th{padding-inline:2px}td{min-width:42px}th button{font-size:12px;padding:8px 4px}.tools button{font-size:13px;padding:9px 7px}}
</style>
<header><div class="brand"><svg width="29" height="32" viewBox="0 0 32 34" aria-hidden="true"><g fill="none" stroke="#00684b" stroke-width="3"><ellipse cx="16" cy="8" rx="13" ry="5"/><path d="M3 8v18c0 7 26 7 26 0V8M3 14c0 7 26 7 26 0M3 20c0 7 26 7 26 0"/></g></svg>RankSpool</div><span class="label">Offline replay · Held-out test</span></header>
<main>
<div class="intro">
<div><h1>Can three skills share one model?</h1>
<p>Pick a row to see what changed when we added small sets of learned weights called adapters. Each setup answered the same synthetic questions.</p></div>
<div class="plan"><span class="label">Chosen before testing</span><p id="decision"></p><p id="tags"></p></div>
</div>
<noscript>Enable JavaScript locally to compare the recorded answers. No internet connection is needed.</noscript>
<div class="grid">
<section class="inner" aria-labelledby="board"><h2 id="board">Correct answers</h2>
<p class="caption">Select a setup. Bars show the share correct in each column.</p>
<div class="scroll">
<table aria-label="Correct answers by setup and task"><thead><tr id="columns"><th scope="col">Setup</th></tr></thead><tbody id="scores"></tbody></table>
</div>
<p class="caption">“Other” checks unrelated questions about capitals and opposites. “All three” uses each package at its full setting. <span id="calibration"></span></p>
</section>
<section class="inner" aria-labelledby="compare">
<div class="row"><h2 id="compare">Compare answers</h2><span id="chosen" class="label"></span></div>
<div id="tasks" class="tools" role="group" aria-label="Task"></div>
<div class="row"><strong id="score"></strong><span id="delta"></span></div>
<p id="stats"></p>
<div id="filters" class="tools" role="group" aria-label="Show the first example in a category"></div>
<div id="line"><div id="case" class="label"></div>
<pre id="prompt"></pre><div class="label">Reference answer</div><pre id="reference"></pre>
<div class="pair">
<article id="left"><h3>Original model</h3><pre id="old"></pre><p id="oldFlag" class="verdict"></p></article>
<article id="right"><h3 id="setup"></h3><pre id="new"></pre><p id="newFlag" class="verdict"></p></article>
</div></div>
<p id="tip" class="caption"></p>
<span class="sr" role="status" id="announce"></span>
</section>
</div>
<div class="notes">
<div><h3>How to read the changes</h3><p>“Fixed” counts mistakes the selected setup corrected. “Broke” counts answers it got wrong after the original got them right. Each filter shows the first matching case.</p></div>
<div><h3>What counts as correct</h3><p>The checks compare integer answers, Python function behavior, JSON fields and types, or a reference word. A correct format can still contain a wrong answer.</p></div>
<div><h3>What this test covers</h3><p>These short prompts test specific skills. The unrelated questions check for side effects on a small sample. A broader test would need real requests and more kinds of tasks.</p></div>
</div>
</main>
<footer><span>RankSpool · Qwen3 · Recorded generations</span><span>Runs offline. Clicking a button displays saved answers.</span></footer>
<script type="application/json" id="results">__RESULTS__</script>
<script>
'use strict';
const el = id => document.getElementById(id);
const data = JSON.parse(el('results').textContent);
const tasks=['math','python','json','control'], labels=['Math','Python','JSON','Other'];
const names=data.names, plan=names.length-1;
const choices=['First case','Fixed','Broke','Still wrong'];
const reasons={ok:'Correct',wrong_value:'Wrong answer',token_limit:'Hit output limit',
  unsupported_syntax:'Unsupported syntax',invalid_format:'Wrong format',limit_exceeded:'Grading limit'};
const notes={accept:'Validation selected all three adapters at full strength.',
  reweight:'One combined file serves all four tasks.',
  separate:'Validation picked a separate setup for each supplied task tag.',
  base:'Validation kept the original model for every task.'};
let setup=plan, task=2, pick=0;
function route(key) {
  return data.routes[key].map((w,i)=>w ? labels[i]+' × '+w : '').filter(Boolean).join(' + ') || 'Original model';
}
el('decision').textContent=notes[data.decision]+
  (['reweight','accept'].includes(data.decision) ? ' '+route('math')+'.' : '');
el('tags').textContent='We supplied the task tags. '+(data.decision==='separate'
  ? 'They select the adapter and set the answer format.'
  : 'They set the instructions and answer format. The chosen weights stay the same.');
if(data.mathScale!==undefined) el('calibration').textContent=
  'The math package was already scaled to '+(100*data.mathScale)+'% of its trained strength before this comparison.';
function node(parent,tag,label) {
  const child=document.createElement(tag);
  child.textContent=label;
  parent.appendChild(child);
  return child;
}
function button(parent,label,fn) {
  const b=node(parent,'button',label);
  b.addEventListener('click',fn);
  return b;
}
const columns=labels.map(name=>{const th=node(el('columns'),'th',name); th.scope='col'; return th});
const taskButtons=labels.map((name,i)=>button(el('tasks'),name,()=>{task=i; refresh()}));
const filters=choices.map((name,i)=>button(el('filters'),name,()=>{pick=i; refresh(false)}));
const matrix=names.map((name,i)=>{
  const row=node(el('scores'),'tr',''), th=node(row,'th','');
  th.scope='row';
  const b=button(th,name,()=>{setup=i; refresh()});
  const cells=tasks.map(key=>{
    const {size,scores}=data.tasks[key], n=scores[i].right;
    const td=node(row,'td',n+'/'+size);
    td.style.setProperty('--bar',Math.round(90*n/size)+'%');
    return td;
  });
  return {b,row,cells};
});
function answer(id,side,index) {
  const [text,code]=data.outputs[index], good=code==='ok';
  el(id).textContent=text.trim() ? text : '(empty answer)';
  el(id+'Flag').textContent=reasons[code]||'Incorrect';
  el(id+'Flag').className='verdict '+(good?'good':'bad');
  el(side).classList.toggle('missed',!good);
}
function refresh(reset=true) {
  const key=tasks[task], {size,scores}=data.tasks[key], current=scores[setup];
  if(reset) pick=current.counts[0]?1:current.counts[1]?2:0;
  taskButtons.forEach((b,i)=>{
    b.setAttribute('aria-pressed',i===task);
    columns[i].classList.toggle('on',i===task);
  });
  matrix.forEach(({b,row,cells},i)=>{
    b.setAttribute('aria-pressed',i===setup);
    row.classList.toggle('selected',i===setup);
    cells.forEach((cell,k)=>cell.classList.toggle('on',k===task));
  });
  filters.forEach((b,i)=>{
    b.textContent=choices[i]+(i?' '+current.counts[i-1]:'');
    b.disabled=!current.picks[i];
    b.setAttribute('aria-pressed',i===pick);
  });
  const diff=current.right-scores[0].right;
  el('delta').textContent=diff===0?'Same score as original':Math.abs(diff)+(diff>0?' more':' fewer')+' correct than original';
  el('delta').className=diff>0?'good':diff<0?'bad':'';
  el('score').textContent=current.right+' / '+size;
  el('stats').textContent=current.valid+' valid format · '+current.capped+' hit the token limit'+
    (setup===plan ? ' · '+route(key) : '');
  el('chosen').textContent=names[setup];
  el('setup').textContent=names[setup];
  el('right').hidden=setup===0;
  const [example,output]=current.picks[pick];
  const [number,kind,question,target,original]=data.examples[example];
  el('case').textContent=labels[task]+' · '+kind+' · Case '+number;
  el('prompt').textContent=question;
  el('reference').textContent=target;
  answer('old','left',original);
  answer('new','right',output);
  const cue=data.prefill[key];
  el('tip').textContent='Limit of '+data.limits[key]+' generated tokens.'+
    (cue ? ' All setups started with “'+cue.trim()+'”. Only the generated continuation appears here.' : '');
  el('announce').textContent=names[setup]+', '+el('case').textContent+'. '+el('score').textContent+
    ' correct. Original '+el('oldFlag').textContent+'. Selected '+el('newFlag').textContent+'.';
}
refresh();
</script>
</html>"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--eval", type=Path, required=True, dest="directory")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        html = render(args.directory)
        args.output.write_text(html, encoding="utf-8")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        parser.error(str(exc))
    print(f"{args.output} · {len(html.encode('utf-8')):,} bytes")


if __name__ == "__main__":
    main()
