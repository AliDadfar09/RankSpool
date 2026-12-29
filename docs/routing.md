# Routing short requests in four languages

The local router picks a math, Python or JSON adapter before generation. The `unknown` route leaves the base model active. To try it without model weights, run these commands from the checkout.

```sh
python3 -m rankspool route 'كم يساوي ٨ + ١٠؟'
python3 -m rankspool route 'Escribe en Python solve(x) que devuelva 8*x + 5.'
python3 -m rankspool route 'Mets en JSON: 9 chaises'
python3 -m rankspool route 'Explain how Python works.'
```

In order, these select math, Python, JSON and the base model. Use [Skills.command](../Skills.command) to generate actual answers. It displays any independent calculation alongside the raw response. Use `/base` to bypass an unwanted selection.

| Skill | Scope |
| --- | --- |
| Math | Arithmetic expressions, selected word operators, percentages and linear equations in English, Arabic, Spanish and French. The checker accepts Arabic and Persian digits, Arabic decimal points and the variable س in equations. A check requires an exact integer. English also supports some two-quantity stories. |
| Python | Short integer functions of one variable. For the new language patterns, request `solve(x)` explicitly and provide a formula using addition, subtraction or multiplication. |
| JSON | One item and a positive count. The new patterns recognize explicit instructions such as `استخرج بصيغة JSON` or `Convierte a JSON` followed by a quantity and a one-word product. The output schema uses `item` and `qty`. |

The extra rules do not translate prompts or train a multilingual model. They recognize a small vocabulary. A correct route can still produce a wrong answer. Generated code is graded with a restricted syntax tree, and no orders are sent.

## Evaluation on 29 December 2026

The [fixed challenge](../examples/language_cases.jsonl) contains 24 separately written synthetic prompts per language. Each group covers eight calculations, three functions, three item extractions and ten requests that should stay on the base model. The latter include dates, requests for explanations, ambiguous prompts and unsupported output formats.

The rules were frozen before these prompts were scored. This is an in-house challenge set covering the intended grammar. It cannot estimate performance on general chat traffic. The [benchmark tests](../tests/test_language_benchmark.py) independently check references and exclude exact normalized prompt matches against earlier training and evaluation sets. The [previous 128-question replay](../Routing.html) still reproduces its original decisions and exact checks.

| Correct routes | Earlier rules at `ee639ba` | Extended rules |
| --- | ---: | ---: |
| Arabic | 10/24 | 20/24 |
| English | 18/24 | 21/24 |
| French | 11/24 | 20/24 |
| Spanish | 12/24 | 20/24 |
| **All four** | **51/96** | **81/96** |
| Math | 9/32 | 25/32 |
| Python | 1/12 | 8/12 |
| JSON | 8/12 | 10/12 |
| Unrelated or unsupported | 33/40 | 38/40 |

The extended rules missed 13 skill requests, including word problems and implicit function descriptions. Two unrelated requests activated JSON by mistake. Row 19 asks whether JSON is useful for tables. Row 93 asks for two products in French. The exact checker independently solved 23 of 32 calculations, up from three. All 23 checked results matched their references. Only the 56 skill prompts have reference answers. The other 40 test abstention alone.

### Generated answers

[Recorded model, package versions, source fingerprints and aggregate scores](../results/languages.json)

On the same prompts, the local Qwen3 0.6B BF16 snapshot on an Apple M2 Max took 64.98 seconds on CPU after setup. The checked local plan used math-core 0.3.0, python-core 0.1.0 and json-core 0.1.0. The previous plan used math-core 0.2.0. Both automatic conditions used the extended routing rules. The labelled conditions supply the correct task for comparison.

| Correct answers | Math | Python | JSON | Total |
| --- | ---: | ---: | ---: | ---: |
| Base model with label | 9/32 | 10/12 | 0/12 | 19/56 |
| Previous packages with label | 12/32 | 10/12 | 6/12 | 28/56 |
| Upgraded packages with label | 18/32 | 10/12 | 6/12 | 34/56 |
| Previous packages, automatic | 8/32 | 8/12 | 5/12 | 21/56 |
| Upgraded packages, automatic | 13/32 | 8/12 | 5/12 | 26/56 |
| **Upgraded automatic with exact checks** | **24/32** | **8/12** | **5/12** | **37/56** |

Automatic selection cost eight correct answers compared with the upgraded labelled run. Independent calculation then fixed 11 wrong model outputs and broke none. Final scores were 9/14 in each of Arabic, English and Spanish, and 10/14 in French. JSON extraction remains the weakest skill on this small sample. Each output must parse directly with the expected item and integer quantity. No formatting cleanup is applied.

## Reproduce the measurements

The offline command prints the route confusion matrix, one-based numbers for missed prompts and incorrect checks, and counts by language. To include generated answers, prepare a complete local [three-skill run](studio.md#try-three-skills), then supply the model and run directories together. Choose a fresh output filename each time.

```sh
python3 -m examples.measure_languages
python3 -m unittest discover -s tests -p 'test_language*.py'
export MODEL="$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
python3.11 -m examples.measure_languages --model "$MODEL" --run runs/trio-v2 \
  --output runs/language-scores.json
```

For a comparison against the earlier implementation, export its sources to a temporary directory and run the same evaluator on the same inputs.

```sh
prior=$(mktemp -d)
git archive ee639ba rankspool examples | tar -xf - -C "$prior"
cp examples/measure_languages.py examples/language_cases.jsonl "$prior/examples/"
(cd "$prior" && python3 -m examples.measure_languages)
```

## Evaluate private prompts locally

Use requests you have permission to evaluate. Remove identifying details first. Save one JSON object per line under the ignored `runs/` directory, for example `runs/my-requests.jsonl`. Each prompt must be unique and no longer than 400 characters. Use a two- or three-letter lowercase language code. Expected answers are strings, with JSON serialized as a string. Use a null target for `unknown`.

```jsonl
{"language":"ar","task":"math","prompt":"كم يساوي ٨ + ١٠؟","target":"18"}
{"language":"en","task":"python","prompt":"solve(x) -> 6*x + 3","target":"def solve(x): return 6*x+3"}
{"language":"fr","task":"json","prompt":"Mets en JSON: 9 chaises","target":"{\"item\":\"chaises\",\"qty\":9}"}
{"language":"es","task":"unknown","prompt":"¿Cómo funciona Python?","target":null}
```

```sh
python3 -m examples.measure_languages --cases runs/my-requests.jsonl \
  --output runs/my-route-scores.json
```

The report stores aggregate results, input and source fingerprints, and missed line numbers. It does not copy prompts, reference text or model responses. Keep both input and output private when testing sensitive material. An evaluation that detects an input change aborts before writing the report.
