# Shared offline runtime detection for both launchers. Run from the checkout root.
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
export HF_HUB_OFFLINE=1 PYTHONDONTWRITEBYTECODE=1

MODEL="${RANKSPOOL_MODEL:-$HOME/.lmstudio/models/lmstudio-community/Qwen3-0.6B-MLX-bf16}"
if [[ ! -f "$MODEL/model.safetensors" ]]; then
  print -u2 "Set RANKSPOOL_MODEL to the unquantized Qwen3 0.6B folder. See README.md."
  exit 1
fi
runtime=""
for candidate in .venv-cpu/bin/python .venv/bin/python python3.11 python3; do
  if "$candidate" -c 'import importlib.util as u, sys; sys.exit(0 if sys.version_info >= (3,11) and all(u.find_spec(x) for x in ("torch","safetensors","transformers")) else 1)' 2>/dev/null; then
    runtime="$candidate"
    break
  fi
done
if [[ -z "$runtime" ]]; then
  print -u2 "Missing CPU dependencies. See the CPU demo in README.md."
  exit 1
fi
