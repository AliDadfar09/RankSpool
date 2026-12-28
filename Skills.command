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
"$runtime" -m examples.try_trio --model "$MODEL" --run "$run"
