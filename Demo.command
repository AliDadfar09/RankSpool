#!/bin/zsh
# Reproduce one self-contained CPU run. No network or LM Studio server needed.
set -eu
setopt pipefail
cd "${0:A:h}"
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
mkdir -p .local-demo
run_dir=$(mktemp -d "$PWD/.local-demo/run.XXXXXXXX")
export RANKSPOOL_HOME="$run_dir/store"
spool() { "$runtime" -m rankspool "$@"; }

print "RankSpool  /  Qwen3 0.6B  /  Offline CPU demo"
print "1. Train a rank-4 adapter on 144 fictional requests."
"$runtime" examples/cpu_demo.py --data "$run_dir/calendar" --model "$MODEL" --train "$run_dir/adapter" > "$run_dir/training.json"
print "2. Verify the adapter and pin it to the exact local model."
spool pack "$run_dir/adapter" --model "$MODEL" --output "$run_dir/skill" --name calendar-intent --version 0.1.0
spool install "$run_dir/skill" --model "$MODEL"
spool activate calendar-intent@0.1.0 --model "$MODEL"
installed=$(spool current --model "$MODEL")
print "3. Score the installed package on 48 new requests."
"$runtime" examples/cpu_demo.py --data "$run_dir/calendar" --model "$MODEL" --adapter "$installed" > "$run_dir/results.json"
spool rollback --model "$MODEL"
[[ $(spool current --model "$MODEL") == base ]]
"$runtime" - "$run_dir" <<'PY'
import json, sys
from pathlib import Path
folder = Path(sys.argv[1])
report, training = [json.loads((folder / name).read_text()) for name in ("results.json", "training.json")]
for field in ("cases", "base", "three_shot", "adapter", "rollback", "rollback_logits_identical"):
    if report[field] != training[field]:
        sys.exit("Reinstalled result differed from the original run")
if not report["rollback_logits_identical"]:
    sys.exit("Rollback mismatch")
print("\nThree-choice intent classification    Correct")
for field, title in [("base","Original model"),("three_shot","Original with three examples"),
                     ("adapter","Installed adapter"),("rollback","After rollback")]:
    print(f"{title:36} {report[field]['correct']:2} / {report['cases']}")
print("\nRollback verified. The base model is active.")
print("Local results:", folder / "results.json")
PY
