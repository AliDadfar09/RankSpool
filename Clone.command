#!/bin/zsh
# Make a clean clone in the usual GitHub folder. Never touch an existing checkout.
set -eu
source_dir="${0:A:h}"
dest="$HOME/Documents/GitHub/RankSpool"
remote="https://github.com/AliDadfar09/RankSpool.git"
if [[ -e "$dest" || -L "$dest" ]]; then
  print -u2 "Already exists. Left unchanged: $dest"
  exit 1
fi
mkdir -p "${dest:h}"
# Work offline if this file is in the synced RankSpool checkout.
if [[ -d "$source_dir/.git" ]] &&
   [[ "$(git -C "$source_dir" remote get-url origin)" == "$remote" ]] &&
   [[ "$(git -C "$source_dir" rev-parse --verify refs/heads/main)" == "$(git -C "$source_dir" rev-parse --verify refs/remotes/origin/main)" ]]; then
  git clone --no-local --branch main "$source_dir" "$dest"
  git -C "$dest" remote set-url origin "$remote"
else
  git clone --branch main "$remote" "$dest"
fi
git -C "$dest" status --short --branch
print "Ready in $dest"
print "Open Compare.html there for the recorded results or Skills.command for live questions."
