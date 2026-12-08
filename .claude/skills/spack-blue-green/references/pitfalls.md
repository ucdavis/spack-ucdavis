# Pitfalls, with the incident behind each

Add new ones here with the date and what happened.

## Scratch copies of an environment

Use a full copy only when a single-spec solve cannot answer the question (rebuild counts, whole-env
concretization). Before running any Spack command on the copy:

- Set `view: false` in every copied `spack.yaml` and grep the copy for `root:`; check `modules:` roots
  too. `concretize`, `install` and `env view regenerate` all rebuild views, and the root is an absolute
  path. (2026-12-04: a scratch `concretize --force` on a copy of `env/core` rebuilt the live core view
  and removed 18 of 43 package directories.)
- Do not copy the site `concretizer.yaml` whole into a `-C` scope: its `unify: when_possible` and
  `reuse: true` override the environment's `unify: false` and the solve does not finish. Pass only the
  key under test.
- Rebuild count: concretize the full copy, then count specs reachable from uninstalled roots that are
  absent from the live DB. Single-spec solves undercount.
- After a scratch run, compare `env/*/view/.spack-view` with the latest hourly snapshot.

## Commands that destroy shared state

- `spack gc -E` (2026-12-04: emptied the store, because `-E` saw no managed environments). Preview with
  `db.unused_specs(...)` in `spack python`, run without `-y`, and read the count. Already-built
  dependencies of roots that are not installed yet are not protected.
- `spack unit-test` with `SPACK_USER_CONFIG_PATH` set writes the real user scope.
- `module ... refresh`, `env view regenerate`, `concretize`, `install`, `uninstall`: all live.

## Disk

- 2026-12-07: a yarn cache in the scratchpad filled `/` (64 MB free). Caches, clones, build trees and
  `TMPDIR` go under `/cvmfs/spack-build/stage/software-user/claude-*`; remove them afterwards and check
  `df -h /`.

## Solves

- Always `timeout`. Some solves with `-e env/core` or with many provider rules have run for an hour.
- A spec that names a package without the scratch namespace uses the deployed recipe.
- Concrete nodes fail `%c=` / toolchain constraints (Spack 1.2.2), and a `buildable: false` external can
  be unselectable as a root because of defaulted variants or run-type edges; test with a single-spec
  solve before blaming the recipe.
- "Only external, or concrete, compilers" and vague errors on a root often come from the provider rules
  or the mixing policy, not from the package named in the error.

## Hand builds

- A build environment borrowed from another spec gives false errors (missing `SPACK_CXX_*`, foreign
  include paths). Use the package's own scratch recipe.
- Many upstream Makefiles pass `-march=native`; note it when the build host differs from the nodes.
- Unlocked language resolves (`cargo install` without `--locked`, yarn without its lockfile) can pick
  versions that do not compile.
- Parallel-make races look like missing files (`mv: cannot stat`); rerun with `-j1` before concluding
  anything about the compiler.
- zsh: `pkill -f` with a pattern that appears in your own command kills your shell.
