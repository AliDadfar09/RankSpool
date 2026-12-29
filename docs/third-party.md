# Model, data and dependency inventory

Reviewed 29 December 2026. The [source archive](bundle.md) includes RankSpool code, documentation, tests, synthetic examples, selected generated responses and public GitHub metadata. Users supply model snapshots and optional runtime packages separately. The archive excludes weights, trained adapters, virtual environments, signing keys and the generated Mac application.

The [RankSpool license](../LICENSE) identifies the project's own license. The labels below record what the linked model cards and installed package metadata say. They do not establish a redistribution decision for any additional assets.

## Models used in the recorded tests

| Local snapshot and publisher | Upstream model | Model card label | Use |
| --- | --- | --- | --- |
| [LM Studio Community · Qwen3-0.6B-MLX-bf16](https://huggingface.co/lmstudio-community/Qwen3-0.6B-MLX-bf16) | [Qwen3 0.6B](https://huggingface.co/Qwen/Qwen3-0.6B) | Apache-2.0 | CPU classification, skill training, routing, teacher predictions and MLX attachment check |
| [LM Studio Community · Qwen3-4B-MLX-4bit](https://huggingface.co/lmstudio-community/Qwen3-4B-MLX-4bit) | [Qwen3 4B](https://huggingface.co/Qwen/Qwen3-4B) | Apache-2.0 | CPU classification, adapter composition and [calendar generation on CPU](calendar_json_cpu.md) and [Metal](../examples/MLX.md) |
| [IBM Granite · granite-docling-258M-mlx](https://huggingface.co/ibm-granite/granite-docling-258M-mlx) | [Granite Docling 258M](https://huggingface.co/ibm-granite/granite-docling-258M) | Apache-2.0 | [Cross-model experiments](transfer_v2.md) use the text decoder and output head only |

Each local `model.safetensors` file matched the SHA-256 digest on the linked Hugging Face file page during review.

| File metadata | SHA-256 of the weights |
| --- | --- |
| [Qwen3 0.6B](https://huggingface.co/lmstudio-community/Qwen3-0.6B-MLX-bf16/blob/main/model.safetensors) | `1439e81443fd06b318279fa9bebd7e003c9bd77f1119e7a53aa064ee2d49f55f` |
| [Qwen3 4B](https://huggingface.co/lmstudio-community/Qwen3-4B-MLX-4bit/blob/main/model.safetensors) | `365a6fff57490ca4e89e354c3295b7f2f60ac3fcb0a8a3fa06e21b80bb4d19ca` |
| [Granite Docling](https://huggingface.co/ibm-granite/granite-docling-258M-mlx/blob/main/model.safetensors) | `b0891fbbf7a634d3e778e2dadb9c972fa1a516eff88cb1b09452ed7f32c962ae` |

The file pages follow `main` and may change. The three local folders contained no repository revision, model card or license text. A matching weight file alone cannot establish the upstream revision of every tokenizer or configuration file. RankSpool separately [fingerprints model files](../rankspool/package.py), including selected configuration and tokenizer files. The full identifiers used by the experiments are in [native attachments](../results/native_attachments.json) and [transfer results](../results/transfer_v2.json).

## Python and system tools

The [package manifest](../pyproject.toml) declares Python 3.11 or newer and no third-party runtime dependency for the core. This table describes the build tool, direct extras and selected runtime packages observed on the benchmark Mac. Versions describe the tested environments. They are not a dependency lock or full transitive inventory.

| Component | Observed version | Role | Installed distribution metadata |
| --- | --- | --- | --- |
| [Setuptools](https://github.com/pypa/setuptools) | 84.0.0 | Build backend | MIT |
| [PyTorch](https://pytorch.org/) | 2.14.0 | Optional CPU training and inference | See compound expression below |
| [Transformers](https://github.com/huggingface/transformers) | 5.17.0 | Model loading and tokenization | Apache-2.0 |
| [Safetensors](https://github.com/huggingface/safetensors) | 0.8.0 | Tensor serialization | Apache-2.0 |
| [MLX-LM](https://github.com/ml-explore/mlx-lm) | 0.31.3 | Optional native training and inference | MIT |
| [MLX and MLX Metal](https://github.com/ml-explore/mlx) | 0.32.2 | Apple silicon runtime | MIT |
| [Hugging Face Hub](https://github.com/huggingface/huggingface_hub) | 1.33.0 | Library dependency | Apache-2.0 |

PyTorch 2.14.0's installed distribution lists `Apache-2.0 AND Apache-2.0 WITH LLVM-exception AND BSD-2-Clause AND BSD-3-Clause AND BSL-1.0 AND MIT`. Component-specific notices accompany that distribution.

Studio uses the system Swift toolchain, AppKit, WebKit and `codesign`. The signed registry uses OpenSSH's `ssh-keygen`. Node runs the JavaScript tests. These tools are separate installations. The HTML preview uses local scripts and styles. Live GitHub queries need network access.

## Included examples and external metadata

- The [calendar](../examples/calendar_demo.py), [help desk](../examples/desk_task.py), [three-skill](../examples/skills_data.py), [language](../examples/language_cases.jsonl) and [transfer](../examples/transfer_v2.py) tasks use fictional examples. These benchmarks do not require a personal calendar, customer data or private repository contents.
- [Playground recordings](../rankspool/ui/recordings.js), standalone HTML replays and files in [results](../results) contain selected prompts, labels, model outputs, measurements or digests. Generated examples include mistakes. Later user sessions and local run folders are outside the archive allowlist.
- The [offline project list](../rankspool/ui/snapshot.js) records public repository identifiers, descriptions, topics, license labels and rounded counts. The [inspection examples](../results/github-inspections.json) and [batch report](../results/github-batch.json) include commit IDs and file metadata. Sources include [GitHub repository search](https://github.com/search?q=topic%3Alora+language%3APython&type=repositories), [Hugging Face PEFT](https://github.com/huggingface/peft/tree/ffbece50fa9bb146853a28e92e5cc4cb9f4a31af) and [mamounyosef/commit-message-llm](https://github.com/mamounyosef/commit-message-llm/tree/3aaa58d3c4fe2544212ad8a7fd53e875ff34ad5c). A filename match identifies a candidate for review. The sample contains no repository code or adapter weights.

## Distribution boundary

The [archive builder](../examples/bundle.py) lists the files shipped in the source ZIP. The Python wheel has a smaller scope, including the core and Studio assets. Review both outputs before release. If the scope expands to package third-party runtimes, model snapshots or adapters, record the exact versions, source revisions, license files, notices and intended contents alongside the [release review](release.md).
