# Calendar transfer with soft labels

**The hybrid student classified 51 of 72 new requests correctly (70.8%).** The earlier hard-label method scored 35/72. Training on the same expanded examples with only the known labels reached 49/72. The two-answer margin gives little evidence that teacher probabilities alone explain the improvement. The hybrid also lost one support answer against the unchanged model. It remains an experiment.

[Results and predictions](../results/transfer_v2.json) · [Runner and prompts](../examples/transfer_v2.py) · [Regrading tests](../tests/test_transfer_v2.py) · [Earlier transfer study](transfer.md)

## Results on 29 December 2026

| Test | Original | Direct | Hard labels | Expanded direct | Hybrid | Restored |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| New calendar requests | 28/72 | 42/72 | 35/72 | 49/72 | **51/72** | 28/72 |
| Previous calendar test | 24/48 | 26/48 | 20/48 | 39/48 | 39/48 | 24/48 |
| New support tickets | 14/24 | 13/24 | 15/24 | 15/24 | 13/24 | 14/24 |
| New arithmetic questions | 12/36 | 12/36 | 12/36 | 12/36 | 12/36 | 12/36 |

On the new calendar set the hybrid fixed 29 original mistakes and broke six correct answers. Compared with expanded direct training it fixed four and broke two. The hybrid identified 22/24 cancellations, 18/24 additions and only 11/24 moves. The two expanded students both scored 39/48 on the earlier test. That row is a replay of previously measured examples.

The fresh set pairs 24 new event names with all three actions. It uses 12 phrasings per action, each twice. New controls cover eight support tickets per class and 12 arithmetic questions per answer position. These are small synthetic English tests with correlated phrasings. They measure three-way classification on the Granite Docling 258M text decoder. The experiment does not evaluate JSON generation or the model's image encoder.

## Method and validation

The Qwen3 0.6B teacher used the existing calendar intent package and agreed with 106 of 144 known labels on rewritten training prompts. Only those 144 rewrites were sent to the teacher. No Qwen weights moved to Granite.

- **Direct** trained on the known labels of the 144 rewrites. **Hard labels** trained on the teacher's top choices for the same prompts. Both kept the original full adapter strength and reproduced the earlier 48-case scores.
- **Expanded direct** used the same rewrites plus their 144 original training requests, all with known labels.
- **Hybrid** used the same 288 requests. Originals kept the known label. Each rewritten target combined 75% known label with 25% teacher probabilities computed from the three action scores at temperature two.

All students used rank four on the final down projection, seed 2026 and 100 Adam steps. The mixture and temperature were fixed before testing. The expanded students each tested strengths 0.5, 0.75 and 1.0 on the same 18 validation requests. Minimum cross-entropy chose 0.5 for expanded direct and 0.75 for hybrid. Their independent strength choices also affect any difference between them. The runner saved the settings, validation scores and adapter digests before encoding test requests.

## Verification

Every adapter ran in an isolated store. After rollback all 540 original candidate scores across the 180 questions matched exactly. On the M2 Max CPU with three threads, the first run took 37.43 seconds with 3.79 GiB peak resident memory. A second run took 38.80 seconds and reproduced every adapter digest, validation score, prediction and rollback check. Repeating the same seed checks reproducibility and supplies no additional test examples.

Transformers logged a padding warning about a default configuration during tokenizer loading. The actual Granite tokenizer uses ID 100257 with 100352 text embeddings. The runner checks the ID against the loaded embedding count.

## Reproduce locally

Use the [CPU environment](studio.md#run-the-cpu-demo) and the source package prepared by the [first experiment](transfer.md#reproduce-locally). Choose a new output directory.

```sh
python -m examples.transfer_v2 \
  --source "$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16" \
  --package runs/transfer/source-package \
  --target "$HOME/.lmstudio/models/ibm-granite/granite-docling-258M-mlx" \
  --output runs/transfer-v2-new
python -m unittest discover -s tests -p 'test_transfer_v2.py' -v
```

The output directory contains `frozen.json`, `cases.json`, `results.json`, the four target packages and their isolated store. The checked-in report also records the date and the repeat run. The regrading test reads the saved predictions and regenerates all labels offline.
