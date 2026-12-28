#!/bin/zsh
# Use the saved lab run, or create one from scratch on first launch.
set -eu
cd "${0:A:h}"
source examples/cpu_env.zsh
run_dir="${RANKSPOOL_RUN:-runs/lab-1}"
if [[ ! -e "$run_dir" ]]; then
  print "First launch. Training two small add-ons from fictional requests on this Mac."
  "$runtime" -m examples.lab --output "$run_dir" --model "$MODEL"
elif [[ ! -f "$run_dir/report.json" ]]; then
  print -u2 "Incomplete run. Set RANKSPOOL_RUN to a fresh directory to retry."
  exit 1
fi
"$runtime" -m examples.try_skills --model "$MODEL" --run "$run_dir"
