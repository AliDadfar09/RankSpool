#!/bin/zsh
# Reproduce one self-contained CPU run. No network or LM Studio server needed.
set -eu
setopt pipefail
cd "${0:A:h}"
source examples/cpu_env.zsh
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
for field in ("cases", "base", "three_shot", "adapter", "rollback", "rollback_logits_identical", "examples"):
    if report[field] != training[field]:
        sys.exit("Reinstalled result differed from the original run")
if not report["rollback_logits_identical"]:
    sys.exit("Rollback mismatch")
print("\nThree-choice intent classification    Correct")
for field, title in [("base","Original model"),("three_shot","Original with three examples"),
                     ("adapter","Installed adapter"),("rollback","After rollback")]:
    print(f"{title:36} {report[field]['correct']:2} / {report['cases']}")
for kind, item in report["examples"].items():
    print(f"\n{kind.upper()}  /  {item['request']}")
    print(f"Expected {item['expected']}   |   Original {item['base']}   |   With skill {item['adapter']}   |   Restored {item['rollback']}")
print("\nRollback verified. The base model is active.")
print("Local results:", folder / "results.json")
PY
