#!/bin/zsh
# Run the native benchmark in an isolated store. All model files stay local.
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1
# Transformers only supplies the tokenizer. No PyTorch backend is needed.
export TRANSFORMERS_VERBOSITY="${TRANSFORMERS_VERBOSITY:-error}"
model="${RANKSPOOL_4B_MODEL:-$HOME/.lmstudio/models/lmstudio-community/Qwen3-4B-MLX-4bit}"
module=examples.native_mlx
if [[ "${1:-}" == "--preview" ]]; then
  module=examples.calendar_preview
  shift
fi
required_modules=(mlx mlx_lm transformers)
if (( ${@[(I)--check-inputs]} )); then
  required_modules=(transformers)
  if (( ${@[(I)--package]} )); then
    required_modules=()
  fi
fi
for runtime in .venv-mlx/bin/python .venv/bin/python python3.12 python3.11 python3; do
  if "$runtime" -c 'import sys, importlib.util as u; sys.exit(sys.version_info < (3,11) or not all(map(u.find_spec, sys.argv[1:])))' "${required_modules[@]}" 2>/dev/null; then
    exec "$runtime" -m "$module" --model "$model" "$@"
  fi
done
print -u2 "Missing Python 3.11+ or required packages (${required_modules[*]}). Follow the native setup in examples/MLX.md."
exit 1
