# Evaluate routing on your Mac

Open [Studio.command](../Studio.command) and choose **Routing evaluation**. This checks how RankSpool selects a skill without loading model weights or generating answers. The browser preview replays six recorded decisions.

1. Choose **Load sample** and **Run evaluation** to see a known mistake. Line 5 asks whether JSON is useful for tables. The router selects the JSON skill even though the user wants an explanation.
2. Choose **Misses only** to isolate line 5. Select it again to restore all six decisions. This filters the existing results, so the score stays at 5/6, line numbers and math totals stay intact, and the router runs only once per prompt.
3. Choose **Clear**. Enter your own prompt, choose the expected route and select **Add prompt**. Repeat, or paste labelled requests into the text area.
4. Choose **Run evaluation**. RankSpool checks the whole batch before passing prompts one at a time to the local router. Review the missed line numbers and reasons.

Drafts and results remain in memory while you switch tabs. **Clear** removes both and stops the remaining requests. Closing the window also discards them. RankSpool sends only the prompt to its local Python worker. It leaves labels and targets in the interface and never executes reference code.

## Paste JSON Lines

Use one object per line. Blank lines are skipped but still count toward the displayed line numbers.

```jsonl
{"task":"math","prompt":"كم يساوي ٨ + ١٠؟","language":"ar","target":"18"}
{"task":"python","prompt":"Escribe en Python solve(x) que devuelva 8*x + 5.","language":"es"}
{"task":"json","prompt":"Mets en JSON: 9 chaises","language":"fr"}
{"task":"unknown","prompt":"Explain how Python works."}
```

| Field | Format |
| --- | --- |
| `prompt` | Required unique text, 1–400 characters. The duplicate check normalizes Unicode, whitespace and case. |
| `task` | Required. Use `math`, `python`, `json` or `unknown`. The last choice keeps the base model. |
| `language` | Optional lowercase code of two or three letters. Labelled rows contribute to language totals. |
| `target` | Optional signed integer string for math. For `unknown`, omit it or use `null`. Python and JSON references may be included as strings, which the router ignores. |

Use up to 100 requests, at most 4,096 characters on each line. For the existing 96-case challenge, paste [language_cases.jsonl](../examples/language_cases.jsonl). It covers four languages and includes 40 prompts that should use the base model.

## Read the results

- **Route accuracy** counts expected routes selected correctly out of all requests. A route can be correct even if the eventual model answer is wrong.
- **False activations** count unexpected skill selections among requests labelled `unknown`. Add unrelated questions alongside skill requests to measure this.
- **Exact math** compares optional integer targets with a separate calculator. An unchecked target means the router selected another task or the calculator could not determine an exact result.

For an independent evaluation, label new requests before running the router, remove identifying details, and use only examples you have permission to test. Keep these separate from training and development cases. The bundled sample illustrates behavior and should stay outside independent scores.

To save aggregate reports or compare generated answers, use the [command-line evaluator](routing.md#evaluate-private-prompts-locally). It requires both language labels and reference targets for the full dataset.
