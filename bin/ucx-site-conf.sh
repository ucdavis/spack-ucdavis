#!/bin/bash
# Put the UC Davis site block into etc/ucx/ucx.conf of installed UCX prefixes.
#
#   ucx-site-conf.sh [--apply] [PREFIX ...]
#
# The block is ucx.conf.ucdavis, next to this script. Run the script after every install
# of ucx and after you change the block. The ucx recipe does not write the block: a
# recipe change gives the ucx and MPI externals of env/main new hashes (2026-12-17), so
# site settings stay out of the recipe.
#
# Without --apply it only prints the change. Without PREFIX it uses every ucx-* prefix
# in the store of the deployment tree that holds this worktree.
#
# The file is written in place, never replaced. The core view hard-links it
# (link_type: hardlink), and a replaced file leaves the view with the old content.
set -euo pipefail

here=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
block=$here/ucx.conf.ucdavis
begin='# >>> ucdavis site settings >>>'
end='# <<< ucdavis site settings <<<'

apply=0
if [[ ${1:-} == --apply ]]; then
    apply=1
    shift
fi
if [[ ${1:-} == -* ]]; then
    sed -n '2,16s/^# \{0,1\}//p' "$0"
    exit 2
fi

if [[ $# -gt 0 ]]; then
    prefixes=("$@")
else
    shopt -s nullglob
    prefixes=("$here"/../../root/*/ucx-*)
fi
if [[ ${#prefixes[@]} -eq 0 ]]; then
    echo "ucx-site-conf: no ucx prefix found" >&2
    exit 1
fi
if [[ $(head -n 1 "$block") != "$begin" || $(tail -n 1 "$block") != "$end" ]]; then
    echo "ucx-site-conf: $block must start and end with the marker lines" >&2
    exit 1
fi

tmp=$(mktemp)
trap 'rm -f "$tmp"' EXIT

for prefix in "${prefixes[@]}"; do
    conf=$(readlink -f "$prefix")/etc/ucx/ucx.conf
    if [[ ! -f $conf ]]; then
        echo "skip    $conf (no such file)"
        continue
    fi
    # The file without an old block and without blank lines at the end, then the block.
    {
        awk -v b="$begin" -v e="$end" '
            $0 == b { skip = 1 }
            !skip   { line[++n] = $0 }
            $0 == e { skip = 0 }
            END     { while (n > 0 && line[n] == "") n--
                      for (i = 1; i <= n; i++) print line[i] }' "$conf"
        echo
        cat "$block"
    } > "$tmp"

    if cmp -s "$tmp" "$conf"; then
        echo "current $conf"
    elif [[ $apply -eq 1 ]]; then
        cat "$tmp" > "$conf"
        echo "updated $conf"
    else
        echo "would change $conf:"
        diff -u "$conf" "$tmp" | sed -e '1,2d' -e 's/^/    /' || true
    fi
done

if [[ $apply -eq 0 ]]; then
    echo "Nothing was written. Run again with --apply to write the change."
fi
