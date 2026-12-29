# Can a skill transfer to a second model?

On the first calendar classification test, **direct supervision scored 26/48 and transfer scored 20/48**. The unchanged target model scored 24/48. The experiment gives no reason to enable the transferred adapter.

[Aggregate results](../results/transfer.json) · [Experiment](../examples/transfer.py) · [Accounting and split tests](../tests/test_transfer.py)

## What moved between models

A locally trained Qwen3 0.6B calendar adapter classified 144 rewritten training messages. The original question templates were changed before generating labels. The new messages share event/day pairs with training and stay separate from validation and testing. The teacher agreed with 106 of the 144 known labels. Two student adapters saw the same 144 messages. One learned from the correct labels and the other learned from Qwen's predictions. This is hard-label distillation. The target never loaded Qwen's weights.

The student uses the Llama text decoder and language head from an unquantized Granite Docling 258M snapshot. It does not exercise the image encoder or measure document processing. All tasks compare three candidate tokens. Each adapter targets the last down projection with rank four, seed 2026 and 100 Adam steps. A separate support adapter was trained on 144 labelled tickets. The joint candidate adds the distilled calendar and support updates at equal strength.

## Results on 29 December 2026

| Test | Original | Direct calendar | Distilled calendar | Support | Joint | Restored |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Calendar | 24/48 | 26/48 | 20/48 | 24/48 | 18/48 | 24/48 |
| Everyday calendar | 4/12 | 4/12 | 4/12 | 4/12 | 5/12 | 4/12 |
| Support | 22/48 | 20/48 | 21/48 | 39/48 | 38/48 | 22/48 |
| Arithmetic | 12/36 | 12/36 | 12/36 | 12/36 | 12/36 | 12/36 |

Distillation fixed 11 original calendar errors and introduced 15. Direct supervision fixed 20 and introduced 18. The joint adapter improved support but lost six net calendar answers against the original model. Rollback restored every candidate score across all 144 requests. Each test configuration used an isolated store.

On an M2 Max CPU with three threads, teacher loading and labelling took 31.0 seconds. Student training took 9.6 seconds for direct supervision and 10.4 seconds for distillation. These student times include encoding and optimization and exclude model loading, packaging and testing. The teacher already had a trained source adapter. This is one seed on small synthetic tasks, using a specialized document model. Other transfer techniques and model families remain untested.

## Reproduce locally

Use the [CPU environment](studio.md#run-the-cpu-demo) from the checkout. These paths assume locally available snapshots. Pick an unused directory for each new run.

```sh
export SOURCE="$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16"
export TARGET="$HOME/.lmstudio/models/ibm-granite/granite-docling-258M-mlx"
export RUN="runs/transfer-repeat"
python -m examples.cpu_demo --model "$SOURCE" --data "$RUN/data" --train "$RUN/adapter"
python -m rankspool pack "$RUN/adapter" --model "$SOURCE" --name calendar-intent \
  --version 0.1.0 --output "$RUN/source-package"
python -m examples.transfer --source "$SOURCE" --package "$RUN/source-package" \
  --target "$TARGET" --output "$RUN/student"
```

The report is written to `$RUN/student/results.json`. The target adapter directories are specific to the extracted text decoder. Native loading into the full multimodal model is unverified.
