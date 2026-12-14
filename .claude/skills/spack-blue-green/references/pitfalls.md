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

## Builds that write to the home directory

- 2026-12-10, relion 5: RELION's `cmake/FindCondaPython.cmake` drops a `TORCH_HOME_PATH` that does
  not exist on the build host, asks torch for its default (`~/.cache/torch`), writes that path into
  the `relion_python_*` wrappers, and with `FETCH_WEIGHTS=ON` downloads 11 GB of model weights there.
  Seen in the production 5.0.0 build log and in `/home/software-user/.cache/torch` (dated
  2025-12-20). `/share/databases/...` is not mounted on the build host. The forked recipe now removes
  the existence checks and sets `TORCH_HOME` to the stage during the build. For any package with
  a Python or model-download step, check the build log for `~/.cache` paths and run hand builds with
  `HOME` pointed into the test directory.
- A `-D<name>` passed to CMake is not proof that the project reads it. Compare against the
  `option(...)` lines of the version being built (relion: `DoublePrec_GPU` and
  `THRUST_IGNORE_CUB_VERSION_CHECK` were never read; CMake prints "Manually-specified variables
  were not used").

## Targets (x86_64_v4 builds)

Checked 2026-12-11 with test solves and `concretize.lp` ("Cannot find compatible targets").

- On a link/run edge the dependency's target must be the parent's target or an ancestor of it. A v3
  root with a v4 link/run dependency does not solve. Build-only edges are exempt.
- v3 is only a preference (`packages: all: target`). A root with no explicit target and a v4
  dependency silently becomes v4 itself (`ctffind %oneapi_default ^libtiff target=x86_64_v4`).
- `target=x86_64_v4` on a root moves its whole dependency closure to v4 (about 90 builds for relion).
  The build host is zen2 and cannot run v4 programs. Keep v4 on named roots only: put
  `prefer: [target=x86_64_v3]` in the group override (see the `cryoem` group) and check the lockfile
  for nodes whose target is not the one intended.
- The site MPI externals (openmpi, mpich, ucx, hwloc) are linked to cuda 13.0.2, so a spec with
  `^cuda@<other>` and MPI does not solve ("Cannot select a single version for package cuda").
- A variant that exists only for some versions pulls the version: `relion@5.1.1 ~python` is
  reported as "version 5.0.1 does not match", because `python` exists only for 5.0.1.
- Roots of one group are solved separately (`unify: false`), so equal-cost choices differ between
  roots (2026-12-11: five ctffind and three ghostscript hashes for the cryoem group).

## oneapi (icx/icpx) build failures

- 2026-12-11, relion 5.1.1: icpx 2023.2.4, 2024.0.2 and 2025.2.1 crash in the frontend (exit 139)
  on class members named in an OpenMP `shared()` clause. Fix: remove the members from the clause.
- nvcc 13 refuses icpx as host compiler without `-allow-unsupported-compiler`; with the default
  host compiler (g++ from PATH) a CMake project may pass icpx-only flags (`-fiopenmp`) to g++.


## Module paths of non-root dependencies do not exist (2026-12-11)

`env/main` has `view: link: roots` and `modules: view_relative_modules: use_view: true`. Module
files rewrite every store prefix to its view path, but the view holds roots only. So a path that
points into a dependency which is not itself a root does not exist. Seen on the gcc relion
modules: `RELION_CTFFIND_EXECUTABLE` and the hidden `ctffind/4.1.14-nni3h3j` module pointed at
`.../gcc-13.5.0/ctffind-4.1.14_openmpi-5.0.10`, which is not in the view (verified with `ls`).
Mostly harmless because binaries use rpaths; it matters when a module exports a path to a
dependency's program. `templates/relion.tcl` uses the store prefix (`spec["ctffind"].prefix`)
for that reason. The general mismatch is not fixed.

## Module names with `+` need advanced_version_spec off (2026-12-11)

`relion/5.1.1+cuda` and `amber/...+cuda` load only because the site sets
`MODULES_ADVANCED_VERSION_SPEC=0`. In a shell without it, Modules reads `+cuda` as a variant
and stops with "Unknown variant 'cuda' specified".

## The tcl hierarchy does not swap modules like Lmod (2026-12-14)

Environment Modules 5.7.0 with `conflict_unload` on (the fork always builds with it) and
`require_via` off (hive today). All of this was reproduced on the build host with the live
`modulefiles/main` tree; the method is below.

- A loaded module is known by name. `module load openmpi` does nothing when `openmpi/5.0.10` from
  Core is loaded, even after a compiler module put its own `openmpi/5.0.10` first in `MODULEPATH`.
  `module show` resolves the name afresh, so it shows the file a new load would pick, not the
  loaded one. `module switch openmpi openmpi` picks up the compiler's build.
- With `require_via` off, unloading or replacing a compiler leaves the modules loaded from its tree
  in place (an nvhpc openmpi under oneapi).
- With `require_via 1`, those modules are unloaded with the compiler. One is reloaded from the new
  compiler's tree only if the same name exists there and its requirements are still loaded: an
  openmpi whose cuda was autoloaded is dropped (cuda goes first as a useless requirement), and a
  hash-suffixed name (`gsl/2.8-ciiqeoz`) has no counterpart.
- Core modules are never tied to a compiler, with either setting, because Core is in the initial
  `MODULEPATH` (a module that enables an already enabled path is not a "via"). So a Core openmpi
  stays loaded when oneapi or nvhpc is loaded after it.
- The nvhpc external is `+mpi`, so Spack writes `family mpi` into its module beside
  `family compiler`. Loading the openmpi built with nvhpc then unloads nvhpc (with `require_via 1`
  the load fails instead). No spec in main or core takes mpi from nvhpc. Making the external `~mpi`
  changes its hash (273 installed direct dependents on 2026-12-14); a per-package template that
  overrides the `provides` block removes the family without a rebuild.
- `--enable-new-features` (the recipe's `new-features` variant, off) sets three defaults:
  `abort_on_error=load:ml:reload:switch`, `conflict_unload=1`, `require_via=1`. Only the first is
  the reason the variant is off; `require_via` can be set alone with `module config require_via 1`.

To run the real module command off-node, in a clean shell:

```bash
env -i HOME=$HOME USER=$USER LOGNAME=$USER PATH=/usr/bin:/bin bash -c '
  export MODULES_CONFLICT_UNLOAD=1 MODULES_REQUIRE_VIA=0 MODULES_PAGER=
  source /cvmfs/hpc.ucdavis.edu/sw/spack-prod/env/core/view/linux-x86_64_v3/gcc-13.5.0/environment-modules-5.7.0/init/bash
  export MODULEPATH=/cvmfs/hpc.ucdavis.edu/sw/spack-prod/modulefiles/main/Core
  module load nvhpc openmpi; module list'
```

Put a scratch directory first in `MODULEPATH` to test a changed module file (render it with
`scripts/render-module.py <name> --text` and a scratch `config:template_dirs`). Do not pipe
`module` into another command in a test script: the pipe runs it in a subshell and the loads are lost.

## UCX site settings live in the prefix `ucx.conf` (2026-12-14)

UCX 1.22 reads `<prefix>/etc/ucx/ucx.conf` in every process (then `$HOME/ucx.conf`,
`$UCX_CONFIG_DIR/ucx.conf`, `./ucx.conf`; checked with strace). Site-wide UCX settings go there, not in
the module, so that MPI programs that never load the ucx module get them too.

- The source is `spack_repo/ucdavis/forked/packages/ucx/ucx.conf.ucdavis`. The forked recipe appends it
  at install (`append_site_ucx_conf`); `bin/ucx-site-conf.sh` (dry run without `--apply`) puts a changed
  block into the installed prefixes. Both give the same bytes.
- A setting appended after the stock file without a section header does nothing: it joins the last
  stock section (`[AMD Turin]`), which has a CPU filter. The block has its own `[UC Davis HPCCF]`
  section. Verified with `ucx_info -c` on the build host (EPYC 7302P).
- Write the file in place. The core view hard-links it, so `sed -i` or a rename leaves the view on the
  old content.
- First setting: `UCX_MODULES=^gda`. `libuct_ib_mlx5_gda` logged `cuda_ctx.c:52 ... cuDeviceGetCount
  ... initialization error` on every node without a GPU. `^cuda` does not stop it (gda links
  `libuct_cuda`), and only one leading `^` negates the list (`^cuda,gda`, not `^cuda,^gda`). Not
  checked on a GPU node.
