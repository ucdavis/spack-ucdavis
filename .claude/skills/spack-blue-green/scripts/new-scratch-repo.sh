#!/usr/bin/env bash
# Create a scratch Spack package repo (namespace "rstest") from recipes in the spack-ucdavis worktree.
# Usage: new-scratch-repo.sh <dest-dir> <package-dir-name>...
# Package directory names use underscores (bwa_mem2). Existing copies in <dest-dir> are replaced.
set -euo pipefail
dest=${1:?usage: new-scratch-repo.sh <dest-dir> <package-dir-name>...}; shift
here=$(dirname "$(realpath "$0")")
src=${SPACK_UCDAVIS_WORKTREE:-$(realpath "$here/../../../..")}/spack_repo/ucdavis
repo=$dest/spack_repo/rstest
mkdir -p "$repo/packages"
printf 'repo:\n  namespace: rstest\n  api: v2.0\n' > "$repo/repo.yaml"
for pkg in "$@"; do
  found=
  for sub in hpccf forked; do
    if [ -d "$src/$sub/packages/$pkg" ]; then
      rm -rf "$repo/packages/$pkg"
      cp -rL "$src/$sub/packages/$pkg" "$repo/packages/$pkg"
      find "$repo/packages/$pkg" -name __pycache__ -prune -exec rm -rf {} +
      echo "copied $sub/$pkg"
      found=1
      break
    fi
  done
  [ -n "$found" ] || { echo "not found in worktree: $pkg (try the underscore form)" >&2; exit 1; }
done
echo "repo: $repo"
echo "use:  spack -c \"repos:rstest:'$repo'\" -e env/main python <skill>/scripts/solve.py \"rstest.<name>...\""
