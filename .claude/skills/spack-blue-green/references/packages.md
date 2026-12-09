# Creating, forking and updating package recipes

All recipe work happens in the `spack-ucdavis` worktree, never in a deployed clone under `repos/` and
never in the builtin tree. Builtin is a pinned upstream checkout: an edit there is lost on the next tag
bump and makes the deployment differ from what the tag says.

Several Spack commands resolve a package through the registered repos, which are the deployed clones.
They would write to the wrong place, so avoid them here:

| Do not use | Because | Instead |
|---|---|---|
| `spack create -N ucdavis.hpccf ...` | writes into `repos/ucdavis-root` | `spack create -r <worktree repo path>` (below) |
| `spack edit <pkg>` | opens the deployed copy (or builtin) | open the worktree file directly |
| `spack checksum --add-to-package` | edits the deployed copy (or builtin) | `spack checksum <pkg> <version>` and paste the line |

## Which case is it?

```bash
spack list <name>            # is there a recipe at all?
spack location -p <name>     # which repo provides it: builtin-root, or ucdavis-root forked/hpccf
```

| Situation | Action |
|---|---|
| In no repo | New package in `hpccf` |
| In `ucdavis.hpccf` or `ucdavis.forked` | Edit it in the worktree |
| In builtin only, needs a version, patch or recipe fix | Fork into `forked`, then edit |
| In builtin only, needs a different default, variant, provider or compiler | Config (`packages.yaml`, the spec list), not a fork |

The site rule is to prefer config over forks. A fork is for what config cannot express: a version the
recipe lacks, a patch, a wrong dependency bound.

## New package (in none of our repos)

Use Spack's own generator, pointed at the worktree repo by path so the file lands in the worktree with
the `ucdavis.hpccf` namespace:

```bash
W=/cvmfs/hpc.ucdavis.edu/sw/spack-prod/spack-ucdavis
spack create --skip-editor -b -r $W/spack_repo/ucdavis/hpccf -n <name> <source-url>
```

- `-r` takes the repo directory (the one holding `repo.yaml`). Checked 2026-12-08: it writes
  `packages/<name_with_underscores>/package.py` there, detects the build system, and fills in the
  checksum.
- `--skip-editor` because there is no interactive editor in an agent session; `-b` checksums without
  asking. Add `-t <template>` to force a build system (`makefile`, `cmake`, `cargo`, `python`, ...).
- Then replace every `FIXME`: description, homepage, real dependencies (including
  `depends_on("c", type="build")` and friends for each language used), build and install steps.
- Look at a similar recipe in `hpccf/packages` for site conventions before writing from scratch.

## Fork a builtin package

```bash
scripts/fork-package.sh <name>
```

It copies the recipe directory from the deployed builtin tree into
`spack_repo/ucdavis/forked/packages/`, and refuses if we already have the package.

A fork goes into git as two commits:

1. **The copy.** Right after the script runs and before any edit, commit the new directory as it is:
   `git add spack_repo/ucdavis/forked/packages/<name>` and a message like
   `forked: copy <name> from builtin v2026.10.0 unchanged`. This commit is a byte-for-byte copy of
   builtin and changes no behaviour.
2. **The change.** Edit the recipe, then commit again. `git show` on this commit is then exactly our
   delta against upstream.

With one commit, the whole recipe shows up as added lines and our few changed lines cannot be told
from upstream's. The two-commit history is what lets us see later what we changed, port it to a newer
builtin, or drop the fork when upstream catches up.

Commits happen only when the user asks, so in practice: if the user has not asked yet, keep working
and commit both at the end. To do that, move the edited files aside, copy the recipe directory from
the builtin tree again so the fork directory is pristine, commit it, move the edited files back and
commit those. Say in the report that the fork is two commits and why.

After forking, the package's namespace changes from `builtin` to `ucdavis.forked`. Existing concrete
specs keep pointing at `builtin` until they are deconcretized (see below).

Check the relative links: some forked directories hold symlinks that resolve only from the deployed
clone (`forked/packages/openmm`). If the worktree repo fails to load in a test, that is why; the
scratch-repo method avoids it.

## Add a version to a package we already have

1. Find the latest release (`git ls-remote --tags --refs <repo-url> | sort -V`, or the release page) and
   read its notes and dependency list. New releases add and drop dependencies.
2. Get the checksum: `spack checksum <pkg> <version>` prints the `version(...)` line. If the URL scheme
   changed, download the file under `/cvmfs/spack-build/stage/software-user/` and run `sha256sum`.
3. Add the `version(...)` line above the older ones. If one `url` no longer fits all versions, add
   `url_for_version`.
4. Re-check every bound in the recipe against the new version: compiler conflicts, dependency ranges,
   patches (`patch -p1 --dry-run` on the unpacked source), and `when=` conditions written as `@:X` that
   silently include or exclude the new release.
5. Remember that the tool's own `--version` can lag the tag (bwa-mem2 2.3 prints 2.2.1).

## Patches

- A patch file goes next to `package.py` and is applied with `patch("name.patch", when="@...")`. Scope
  it with `when=` unless it truly applies to every version.
- For a one-line change, or a file inside a git submodule or a source fetched during the build,
  `filter_file` in a `def patch(self):` method is simpler than a patch file.
- Say in a comment what fails without it (compiler, error text), so it can be removed later.

## Test before handing over

Use the levels in `SKILL.md`: copy the recipe to a scratch repo, solve it, then build by hand with the
recipe's own steps. State which level the change reached.

## What the user must do afterwards

A changed recipe does not reach an environment by itself. Its package hash is part of every concrete
spec that uses it, and the lockfile keeps the old ones. After a package is forked, patched or given a
new version, and once the recipes are deployed (push `v1-migrate`, then `spack repo update ucdavis`),
tell the user to run, for each environment that uses the package:

```bash
spack -e <env> deconcretize <pkg>      # add -a if several concrete specs match
spack -e <env> concretize
```

`deconcretize <pkg>` removes the matching specs from the lockfile so that the next `concretize` solves
them again with the new recipe; a plain `concretize` alone keeps the old concrete specs. Dependents
that should pick up the change need deconcretizing too (name them, or use `--root` to limit the command
to roots). Both commands are live and are the user's to run. Print the complete sequence as a copyable
`bash` block with the environment and every package name filled in, as SKILL.md "Follow-up commands"
describes, and say which roots you expect to change.
