#!/bin/zsh
# First launch builds a fresh local benchmark. Later launches reuse the verified plan.
set -eu
cd "${0:A:h}"
source examples/cpu_env.zsh
run="${RANKSPOOL_TRIO:-runs/trio-v2}"
if [[ ! -e "$run" && ! -e "$run-source" ]]; then
  print "First launch. Training three Qwen3 skills, comparing combinations and testing on CPU."
  print "Allow several minutes. Model weights and answers stay local."
  "$runtime" -u -m examples.train_skills --model "$MODEL" --output "$run-source"
  "$runtime" -u -m examples.calibrate --model "$MODEL" --run "$run-source" --output "$run"
  "$runtime" -u -m examples.measure_skills validate --model "$MODEL" --run "$run" --output "$run/eval"
fi
if [[ -f "$run/eval/policy.json" && ! -e "$run/checked" ]]; then
  "$runtime" -u -m examples.measure_skills confirm --model "$MODEL" --run "$run" --output "$run/checked"
  "$runtime" -u -m examples.measure_skills test --model "$MODEL" --run "$run" --output "$run/checked"
fi
if [[ ! -f "$run/checked/test.json" || ! -f "$run/checked/resolved/plan.json" ]]; then
  print -u2 "Incomplete experiment. Choose a fresh directory with RANKSPOOL_TRIO to retry."
  exit 1
fi
if [[ "${1:-}" == "--manual" ]]; then
  exec "$runtime" -m examples.try_trio --model "$MODEL" --run "$run"
fi
if [[ ! -e "$run/auto" ]]; then
  print "Training the new math skill and checking its accuracy against the installed version."
  "$runtime" -u -m examples.upgrade_math --model "$MODEL" --run "$run" --output "$run/auto"
fi
if [[ ! -f "$run/auto/validation.json" ]]; then
  print -u2 "Incomplete math upgrade. Use ./Skills.command --manual for the previous plan."
  exit 1
fi
if [[ "${1:-}" == "--prepare" ]]; then
  print "Automatic skills are ready."
  exit 0
fi
exec "$runtime" -m examples.automatic --model "$MODEL" --run "$run"
