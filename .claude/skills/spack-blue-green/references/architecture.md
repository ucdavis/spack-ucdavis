# Architecture of the blue Spack deployment

Last checked 2026-12-08. Verify a path or setting before relying on it, and update this file when it
has changed. Add the date and how you checked.

## Contents
1. Top-level layout
2. What is live on save, and what lags
3. Spack itself
4. Package repositories
5. Environments
6. Compilers and externals
7. Concretizer policy
8. Views and modules
9. Build stages, logs, snapshots
10. Production tree for comparison

## 1. Top-level layout

`/cvmfs/hpc.ucdavis.edu/sw/` holds `spack-blue`, `spack-green`, and `spack-prod`, a symlink to the
active one (blue as of 2026-12-08). This is groundwork for a blue/green deployment: build and verify in
the inactive tree, then repoint `spack-prod`. `spack-prod` paths in config are intended; paths under
the old `sw/spack` are the stale ones. `spack-green` was not inspected when this was written. A tree's
top directory is not a git repository; `spack/` and `spack-ucdavis/` inside it are.

Layout of a tree (checked on blue):

| Path | What it is |
|---|---|
| `spack/` | Spack checkout, branch `ucdavis-hpccf-v1.2-dev` |
| `spack-ucdavis/` | git worktree of `ucdavis/spack-ucdavis`, branch `v1-migrate`: config, environments, recipes, templates |
| `config` | symlink to `spack-ucdavis/config/software.hpc` |
| `env` | symlink to `spack-ucdavis/environments/software.hpc` |
| `spack/etc/spack/site` | symlink to `spack-ucdavis/config/software.hpc` (the site config scope) |
| `repos/` | deployed package repo clones (`ucdavis-root`, `builtin-root`, older ones) |
| `root/linux-x86_64_v3/` | the install store |
| `modulefiles/` | generated module trees (`main`, `default`, `system`) |
| `views/`, `env/*/view` | environment views |
| `staging` | symlink to `/dev/shm/spack-tmp/software-user/spack-stage/` |
| `logs/`, `patches/`, `manual-mirror/` | install logs, saved patches, manually fetched sources |
| `.claude/skills/spack-blue-green` | symlink to this skill in `spack-ucdavis/.claude/skills/` |

## 2. What is live on save, and what lags

Live the moment the file is saved (read through the symlinks above):
- `spack-ucdavis/config/software.hpc/*.yaml` (`concretizer.yaml`, `packages.yaml`,
  `packages.external.yaml`, `modules.yaml`, `toolchains.yaml`, `repos.yaml`, `mirrors.yaml`, ...)
- `spack-ucdavis/environments/software.hpc/**` (`env/main/general.yaml` and the other spec lists)
- `spack-ucdavis/templates/**` (`config:template_dirs: $spack/../spack-ucdavis/templates`)

Lags until deployed:
- Package recipes. `repos.yaml` maps `ucdavis` to the clone `repos/ucdavis-root` (GitHub, branch
  `v1-migrate`). A recipe edit in the worktree is invisible to Spack until the branch is pushed and that
  clone is updated with `spack repo update ucdavis`. Both steps are the user's.

Consequence: a spec list can name a version that the deployed recipe does not have yet. Deploy the
recipes before reconcretizing.

`git status` in `spack-ucdavis` therefore shows config and environment edits as modified worktree files
(for example `config/software.hpc/concretizer.yaml`, `environments/software.hpc/main/general.yaml`).

## 3. Spack itself

- Spack develop (`d21da622d8` plus site commits) since 2026-11-17: `provided_virtuals` is hashed, DB v9,
  lockfile v8. Internal APIs moved: `spack.active_environment.active_environment()`,
  `spack.config.CONFIG.get(...)`, `spack.concretize.concretize_one(spec)`.
- Site commits include the view-conflict message (hash, compilers, projection) and an include-path fix
  for tracked environments.
- `spack style` cannot bootstrap here (`python-venv` is `buildable: false`); run ruff directly.
- `spack unit-test` writes the real user scope unless `SPACK_USER_CONFIG_PATH` is dropped.

## 4. Package repositories

- `builtin`: `spack/spack-packages` at tag `v2026.10.0`, clone `repos/builtin-root`.
- `ucdavis`: two namespaces in `spack_repo/ucdavis/`:
  - `ucdavis.hpccf`: site-written recipes (coverm, dashing, bwa-mem2 as `bwa_mem2`, ...)
  - `ucdavis.forked`: forks of builtin recipes (rstudio, rust, slurm, ...). Site rule: prefer config
    over forks, even at rebuild cost.
- Recipe directories use underscores; spec names use dashes.

## 5. Environments

Directory environments under `env/` (tracked with `spack env track` since 2026-12-04):

| Environment | Role |
|---|---|
| `env/compilers` | builds the compilers; its view feeds the compiler externals |
| `env/core` | MPI stacks and other foundations, externalized for main (`externalized.yaml`) |
| `env/main` | user-facing software |
| `env/test` | scratch |
| `env/common` | shared include files (`packages.gcc-libs.yaml`), not an environment |

main uses core, and core uses compilers, through externals (view prefixes), not through hashes.

`env/main/spack.yaml` includes the compilers and core `definitions.yaml` and `externalized.yaml`, then
`libs.yaml`, `general.yaml`, `perl.yaml`, `cryoem.yaml`, `special.yaml` (as of 2026-12-17; `utils.yaml`
is gone). Specs are in groups:

| Group | Contents | Notes |
|---|---|---|
| `compilers` | `$compiler-pkgs` | |
| `core` | `$core-specs` | |
| `libs` | matrix of `$libs-specs` x `$compilers`, plus `$libs-gcc-specs` with `%gcc_default` | needs compilers, core |
| `general` | `$general-specs` | needs libs; override `packages:all:prefer: ['%gcc_default']` |
| `cryoem` | `$cryoem-specs` (relion, ctffind, gctf, motioncor2, ghostscript, unblur) | needs libs; override replaces the provider rules (`require::`, gcc takes FFTW from amdfftw) and prefers `target=x86_64_v3` so only roots that name `target=x86_64_v4` are v4 (added 2026-12-11) |
| `perl` | `$perl-specs` (perl and the `perl-*` roots) | needs libs; override `unify: true` (one perl, one version of each perl package) and `prefer: ['%gcc_default']` |
| `special` | `$special-specs` (vasp) | needs libs; no provider rules (`require:: []`); each row names its providers; see below (added 2026-12-17) |

### The `special` group: rows that name their own providers

Put a spec in `special` when its providers are fully or mostly fixed by the row itself and differ from
the site rules: a licensed or vendor-tuned build that must match a tested toolchain or an earlier
deployment. VASP with nvhpc is the first one (BLAS and LAPACK from nvhpc, FFTW from fftw, ScaLAPACK
from MKL, where the site rules give nvhpc openblas and netlib-scalapack).

- The group override holds `packages: all: require:: []`. The empty list switches the site provider
  rules off for the group. It has to be there: with the rules on, a row that names another provider
  fails with "Multiple providers are required for the same '<virtual>' virtual". Do not add rules to
  this override; a group that wants rules of its own is a different group (`cryoem`).
- Name the provider of every virtual the root uses, on the row:
  `^[virtuals=mpi] openmpi@4.1.8 %nvhpc ^[virtuals=blas,lapack] nvhpc ^[virtuals=fftw-api] fftw@3.3.10
  ^[virtuals=scalapack] intel-oneapi-mkl@2024.2.2`. A virtual left off the row is the solver's choice,
  for the root and for its dependencies, because nothing else steers it here. Read the concretize
  output for each provider before installing.
- A dependency that needs another compiler than the root is also named on the row (`^nccl
  %gcc_default`). The mixing exemption for it goes in the group's `concretizer: compiler_mixing`,
  since that cannot be written on a spec.
- Versions and variants of dependencies that matter go on the row too. No hashes (see the ground
  rules in `SKILL.md`).
- Do not use the group to get around a site rule for an ordinary package: if several roots need the
  same different provider, that is a rule change or a group with its own `require::` list.
- A single-spec test of a `special` row needs the same settings by hand: a `-C` scope whose
  `packages.yaml` has `all: require:: []`, plus `-c "concretizer:compiler_mixing:[<name>]"`. In an ad
  hoc spec write `%gcc@13` for `%gcc_default` (`Spec()` in `spack python` rejected the toolchain name:
  "cannot depend on gcc_default"; in the environment file it works).

Concretizer settings in main: `unify: false`, `reuse: roots: true, from: [external, environment,
buildcache]`. There is deliberately no `type: local` source; do not propose adding it.

## 6. Compilers and externals

- Compilers (all externals from the compilers view): gcc 7.5.0, 9.5.0, 11.4.0 (system), 13.5.0
  (`gcc_default`), 15.3.0; intel-oneapi-compilers 2023.2.4, 2024.0.2, 2025.2.1;
  intel-oneapi-compilers-classic 2021.10.0 (`%intel`); llvm 14, 16, 19, 23; nvhpc 23.11, 25.9; aocc.
- Target is `x86_64_v3` (`granularity: microarchitectures`, `host_compatible: false`).
- Core externals are `buildable: false`: openmpi, mpich, ucx, hwloc and friends, tied to
  `cuda-13.0.2`; openjdk 11.0.17_8, 16.0.2, 17.0.11_9, 25.0.2_10.
- System externals built with gcc 11.4.0 (`packages.external.yaml`): apptainer, julia, mariadb, mesa,
  munge, openssl, rust (`/cvmfs/hpc.ucdavis.edu/sw/rust/<version>`).
- Editing an external's `extra_attributes` changes its hash and splits identities.

## 7. Concretizer policy

- Compiler mixing is off except for an allow-list, `concretizer:compiler_mixing` in
  `config/concretizer.yaml`. The comment above the list explains the groups; keep it current. An entry
  exempts only that node, so a library's whole link/run closure has to be listed.
- Per-compiler virtual providers (blas, lapack, mpi ...) are set by `all: require` rules in
  `config/packages.yaml` with `%[when=%blas] blas=X` and `when: '%gcc'`; see `config/provider-rules.md`.
  An explicit `^other-provider` on a spec is unsatisfiable under these rules and needs a spec group with
  `require::`: `cryoem` restates the list with one provider changed, `special` empties it and names
  the providers on each row (section 5).
- One `gcc-runtime` per link/run closure: a node built with gcc 7.5 cannot sit next to nodes built with
  another gcc.

## 8. Views and modules

- View roots are absolute after `$spack` expansion (`$spack/../env/main/view`), so a copied environment
  still writes the live view.
- Extensions project by their extendee (a `+python` package lands under the python prefix), so
  per-compiler builds of one extension collide; main's view excludes some (`nlopt %oneapi` ...).
- Modules: tcl, module set `default`, written to `modulefiles/main`. Templates come from
  `spack-ucdavis/templates`; `default.tcl` is a symlink to `base.tcl` and `default.lua` to
  `print-module-loaded.lua` (edit with care: `sed -i` replaces a symlink with a file unless
  `--follow-symlinks` is given). Per-package templates are set in `env/main/spack.yaml`
  (`rstudio: template: rstudio.tcl`). Templates under `templates/farm` and `templates/franklin` still
  use the stale `hpccf/` prefix.

## 9. Build stages, logs, snapshots

- Build stages and their logs: `/cvmfs/spack-build/stage/software-user/spack-stage-<name>-<ver>-<hash>`
  and the sibling `...-<random>.log`. An installed prefix keeps its log in
  `<prefix>/.spack/spack-build-out.txt.gz`, useful for comparing a working build with a failed one.
- Failure lists are written at the top level as `failures-<timestamp>.txt` (`spec/hash: log path`).
- ZFS snapshots: `/cvmfs/.zfs/snapshot/autosnap_*_hourly/hpc.ucdavis.edu/sw/spack-blue/` (UTC names,
  24 hourly, 14 daily).
- `/` is a 49 GB filesystem shared with `/tmp`; large files go on `/cvmfs/spack-build`.

## 10. Production tree for comparison

The active production modules are at `/cvmfs/hpc.ucdavis.edu/sw/spack/modulefiles`. Compare a blue
failure against it to judge urgency (same version visible in production, different version, dependency
of a production root, or no counterpart).
