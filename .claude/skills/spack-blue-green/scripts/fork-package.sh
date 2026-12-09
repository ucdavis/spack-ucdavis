#!/usr/bin/env bash
# Fork a builtin recipe into the spack-ucdavis worktree (namespace ucdavis.forked) so it can be changed.
# The builtin tree is never edited. Usage: fork-package.sh <package-name>   (dashes or underscores)
set -euo pipefail
name=${1:?usage: fork-package.sh <package-name>}
dir=${name//-/_}
here=$(dirname "$(realpath "$0")")
worktree=${SPACK_UCDAVIS_WORKTREE:-$(realpath "$here/../../../..")}
deploy=${SPACK_DEPLOYMENT:-/cvmfs/hpc.ucdavis.edu/sw/spack-prod}
builtin=$deploy/repos/builtin-root/repos/spack_repo/builtin/packages/$dir
ours=$worktree/spack_repo/ucdavis
for sub in forked hpccf; do
  if [ -e "$ours/$sub/packages/$dir" ]; then
    echo "already ours: $ours/$sub/packages/$dir (edit it there; no fork needed)" >&2; exit 1
  fi
done
[ -d "$builtin" ] || { echo "no builtin recipe at $builtin (new package? use spack create -r)" >&2; exit 1; }
cp -r "$builtin" "$ours/forked/packages/$dir"
find "$ours/forked/packages/$dir" -name __pycache__ -prune -exec rm -rf {} +
tag=$(git -C "$deploy/repos/builtin-root" describe --tags --always 2>/dev/null || echo unknown)
echo "forked $dir from builtin ($tag) to $ours/forked/packages/$dir"
echo "next: commit this unmodified copy as its own commit (when the user asks for commits), then commit the edits separately; see references/packages.md"
