#!/bin/zsh
set -eu
cd "${0:A:h}"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
fallback=""
for candidate in .venv-cpu/bin/python .venv/bin/python python3.11 python3.12 python3; do
  if "$candidate" -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    if [[ -z "$fallback" ]]; then fallback="$candidate"; fi
    if "$candidate" -c 'import importlib.util as u, sys; sys.exit(not all(u.find_spec(x) for x in ("torch","safetensors","transformers")))' 2>/dev/null; then
      exec "$candidate" -m rankspool studio "$@"
    fi
  fi
done
if [[ -n "$fallback" ]]; then exec "$fallback" -m rankspool studio "$@"; fi
print -u2 "RankSpool requires Python 3.11 or later."
exit 1
