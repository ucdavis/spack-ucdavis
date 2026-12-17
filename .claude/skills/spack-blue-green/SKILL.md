---
name: spack-blue-green
description: Work on the UC Davis HPC blue/green Spack deployments (/cvmfs/hpc.ucdavis.edu/sw/spack-prod, which points at spack-blue or spack-green) without touching anything live - test changes, create, fork, patch or update package recipes, and look up how the deployment is laid out. Use this whenever the work involves a new package, a new version of a package, forking a builtin recipe, a patch, a test concretization, a "would this solve" or "what would rebuild" question, a recipe or config change that needs checking before deploy, a failed build to reproduce or continue by hand, a scratch copy of env/main, env/core or env/compilers, a module template render, or any question about where blue's config, environments, package repos, views, modules or store live and which edits take effect immediately. Use it even when the user only pastes a concretizer error or a failed-build log path.
---

# Working on the blue/green Spack deployment

There are two deployment trees, `/cvmfs/hpc.ucdavis.edu/sw/spack-blue` and `spack-green`. The active
one is whichever `/cvmfs/hpc.ucdavis.edu/sw/spack-prod` points at (blue as of 2026-12-08); a proper
blue/green switch-over is planned, so check the link (`readlink /cvmfs/hpc.ucdavis.edu/sw/spack-prod`)
instead of assuming, and say which tree you are working in. Paths below are relative to the tree's top
directory. "Blue" in these files means the active tree at the time of writing.

The active tree is a production software tree. Almost every file an admin edits there is read live, and several
ordinary Spack commands rewrite shared state as a side effect. The methods below exist so a change can be
proven (it solves, it builds, it renders) before anything live changes. Read
`references/architecture.md` first if you do not already know which files are live; read
`references/pitfalls.md` before copying an environment or running any command that is not listed here.
For a new package, a new version, a fork of a builtin recipe or a patch, follow
`references/packages.md`, then come back here to test it.

When you learn something new about the layout or hit a new trap, add it to the matching reference file
(with the date and how you verified it). The references are the team's record of the deployment, so keep
them factual: say what you observed, and mark guesses as guesses.

## Ground rules

- Ask before any live change. Live means: files under `spack-ucdavis/config`, `spack-ucdavis/environments`
  and `spack-ucdavis/templates` (read through symlinks, effective on save), the store, views, module
  trees, the lockfiles, pushing `v1-migrate`, and updating the deployed recipe clone (`spack repo update ucdavis`). Recipe edits in the
  worktree are not live until deployed, so they are fine to make and leave uncommitted.
- Commit or push only when asked.
- Never write a hash in our YAML: no `/abc1234` root, no `^/abc1234` or `^name/abc1234` dependency, in
  any spec list, matrix, `require:`, `prefer:` or externals file. Hashes are ephemeral: they change
  with a recipe edit, a Spack update or a rebuild, and the file then names nothing or the wrong build.
  Say what is wanted with names, versions, variants, compilers and `^[virtuals=...]` providers. If a
  result can only be reached by naming a hash, the cause is somewhere else (for example an external
  whose identity split, see `references/pitfalls.md`); fix that. Hashes are fine on the command line
  (`spack -e env/main deconcretize /abc1234`, `build-env /abc1234`).
- Say exactly how far a check went. "Solves" is not "builds", and a hand build is not a `spack install`.
  Report which of the levels below a change has passed.
- Fix the cause in the recipe or config. Do not make a failure disappear by moving a root to another
  compiler or pinning around it.
- Clean up test directories when done, and say that you did.

## Setup for every command

```bash
cd /cvmfs/hpc.ucdavis.edu/sw/spack-blue    # the tree you are working in
export SPACK_USER_CONFIG_PATH=/home/software-user/.spack-deployments/blue/config
export SPACK_USER_CACHE_PATH=/home/software-user/.spack-deployments/blue/cache
```

`~/.spack` is read-only, so Spack fails without these. Every shell prints
`Error: No environment is currently active.` from the profile; it is harmless. The shell is zsh: write
`${var}` (a bare `$var[...]` is a subscript) or wrap loops in `bash -c`.

Where to put files:

| What | Where | Why |
|---|---|---|
| Scripts, logs, small scratch repos | the session scratchpad | isolated, no prompts |
| Clones, build trees, cargo/yarn/pip caches, `TMPDIR` | `/cvmfs/spack-build/stage/software-user/claude-<name>` | `/` is 49 GB and has filled before |

Wrap every solve in `timeout`; a solve that hangs is a finding, not something to wait out.

## Level 1: does it concretize? (read-only)

Use a scratch package repo with its own namespace, so the deployed repo and the lockfile are untouched.

1. Copy the recipes under test out of the worktree:
   ```bash
   scripts/new-scratch-repo.sh <scratchpad>/rsrepo dashing coverm bwa_mem2
   ```
   It copies from `spack-ucdavis/spack_repo/ucdavis/{hpccf,forked}/packages/` and writes a `repo.yaml`
   with namespace `rstest`. Directory names use underscores (`bwa_mem2`), spec names use dashes.
2. Solve against the live environment's config without writing anything:
   ```bash
   RC="repos:rstest:'<scratchpad>/rsrepo/spack_repo/rstest'"
   timeout 900 spack -c "$RC" -e env/main python scripts/solve.py \
       "rstest.coverm@0.8.0 ^rstest.bwa-mem2 ^rstest.dashing"
   ```
   `solve.py` calls `concretize_one`, then prints each link/run node with its compilers and whether it
   is installed. Name every package under test as `rstest.<name>`, including dependencies
   (`^rstest.dashing`), or the solver uses the deployed recipe.
3. Test a config key by passing only that key: `-c "concretizer:compiler_mixing:[bwa-mem2]"`. A list
   given with `-c` is merged into the site list, which is what you want for an allow-list addition.
4. Run the variants side by side (as-is, with the recipe change, with the config change) in one
   backgrounded batch and compare. A change is only shown necessary if the solve fails without it.

Reading results:

- `to-build` in this output is not a rebuild count. A single-spec probe does not see the environment's
  reuse the way a full concretize does. For rebuild counts use a full scratch copy
  (`references/pitfalls.md`).
- `solve.py` adds the `general` group's `prefer: %gcc_default` by default, because that group override
  is not applied to an ad hoc spec. Pass `--no-prefer` for specs from other groups.
- "Compiler mixing is disabled for the c/cxx language" means a link/run dependency uses a different
  compiler than its parent and is not in `concretizer:compiler_mixing`. The exemption covers only the
  named node, so its own link/run dependencies must be listed too.
- "Cannot select a single version for package gcc" usually means two gcc versions in one link/run
  closure (one `gcc-runtime` per DAG).

## Level 2: does it build? (hand build, nothing installed)

Use this to reproduce a failure, to find the next failure before another deploy round, or to test a
compiler or version the recipe does not allow yet.

Continue a failed build in its leftover stage:

```bash
spack -e env/main build-env /<hash> -- bash -c 'cd <stage>/spack-src && make -j1 <target>'
```

The stage is `/cvmfs/spack-build/stage/software-user/spack-stage-<name>-<version>-<hash>`, its log is the
sibling `.log` file. `-j1` separates a parallel-make race from a real compiler error.

Build a version or compiler that is not concretized yet:

```bash
T=/cvmfs/spack-build/stage/software-user/claude-<name>-test
# fetch the source into $T the same way the recipe does (commit, submodules, extra clones)
spack -c "$RC" -e env/main build-env "rstest.<pkg>@<ver> %gcc@13.5.0" -- \
    bash -c "cd $T/src && g++ --version | head -1 && make -j8 <target> && ./<binary> --version"
```

- Take the build environment from the package under test (scratch recipe with the bound relaxed), not
  from an unrelated installed spec. A borrowed environment has that spec's languages and include paths:
  a C-only spec gives `SPACK_CXX_* variables not set`, and a spec with zlib-ng on its include path breaks
  bundled zlib builds. Both look like source errors and are not.
- `build-env` on an abstract spec needs all its dependencies installed ("Not all dependencies ... are
  installed"). Pick a version of the scratch recipe with fewer build dependencies, or use an installed
  hash.
- Print the compiler version first in the log so the result can be trusted later.
- Repeat the recipe's own steps (patches, pre-builds, `make` arguments) by hand; the point is to test
  what the recipe will do.
- Language toolchains: put the tool first on `PATH` inside the command (for example
  `/cvmfs/hpc.ucdavis.edu/sw/rust/1.91.0/bin`) and point `CARGO_HOME`, `YARN_CACHE_FOLDER`, `TMPDIR` into
  `$T`. Use lockfiles (`cargo install --locked`), as an unlocked resolve can pick versions that do not
  compile.
- Long builds: run in the background writing to a scratchpad log that ends with `exit=$?`, and read
  the log when notified. Never `pkill -f <pattern>` a pattern that also matches your own shell command.

## Level 3: module template render (read-only)

```bash
spack -e env/main python scripts/render-module.py <package-name>
```

Renders the tcl module for each concrete root of that name in memory, prints the template used, the
target path and whether it exists. Nothing is written. Writing the files is
`spack -e env/main module tcl refresh <name>`, a live action.

## Level 4: the real thing

Only the user's deploy proves a change: push `v1-migrate`, run `spack repo update ucdavis`,
deconcretize the changed packages, concretize, install (`spack -e <env> deconcretize <pkg>` then
`spack -e <env> concretize`; see `references/packages.md`). Order matters: a spec in `general.yaml` naming a version that exists only in the
worktree recipe fails to concretize until the repo is deployed. Say so when handing over.

## Reporting

Lead with what was found, then give for each change: what it is, which level it passed, and what is
still untested. List live changes separately from worktree-only changes, with the files. End with the
approval question for any live action, naming the action and the file.

### Follow-up commands: always print them

Whenever the user has something to run afterwards (deploy, deconcretize, concretize, install, module
refresh, uninstall), give the actual command lines in one fenced `bash` block that can be copied and
run as it stands. Never describe them in prose ("deconcretize bismark, hisat2 and velvet, then
concretize") and never leave placeholders such as `<env>` or `<pkg>` in them.

- Fill in every name: the environment path, each package or `/hash`, the branch.
- Write commands relative to `/cvmfs/hpc.ucdavis.edu/sw/spack-blue` and start the block with that `cd`.
- Put the steps in the order they must run, one command per line, the whole sequence every time (do
  not say "the usual deploy").
- Several packages go on one `deconcretize` line. Add `-a` when a name matches more than one concrete
  spec in the lockfile (check the lockfile; `plink`, `amber`, `gdl`, `gate` and `velvet` do today).
- Never add a flag that answers a confirmation prompt for the user: no `-y`, `--yes`,
  `--yes-to-all` or `--force`, and no piping `yes` into a command. Junior admins run these
  blocks, and the prompt (which lists the specs about to be deconcretized, uninstalled or
  removed) is their chance to check the command does what they expect. If a command will stop
  to ask, say so after the block and say what the list it shows should contain.
- Name the specs on the `install` line whenever the work is about particular packages:
  `spack -e env/main install gate plink@1.9.2`, not a bare `spack -e env/main install`. A bare install
  walks every uninstalled root, so the user waits for all the unrelated failing specs to fail again
  before seeing the result they care about. With names, Spack installs every concrete spec in the
  environment that matches any of them (all matches, not just one), plus dependencies. List the roots
  you expect to build, including roots that were only blocked by the changed package (for a diamond
  fix, name braker and orthofinder), and add a version when a name also matches a spec that is not
  part of the work. Use the bare form only when the aim is the whole environment.
- To bring the deployed recipe clone (`repos/ucdavis-root`) up to the pushed branch, the command is
  `spack repo update ucdavis`. Do not give a manual `git pull` or `git -C repos/ucdavis-root ...` for
  this.
- Put anything the user must know about a line in a `#` comment on it or in a sentence after the
  block, not in place of the command.

For example, after recipe changes to gate and plink:

```bash
cd /cvmfs/hpc.ucdavis.edu/sw/spack-blue
git -C spack-ucdavis push origin v1-migrate
spack repo update ucdavis
spack -e env/main deconcretize -a gate plink@1.9-beta7.7
spack -e env/main concretize
spack -e env/main install gate plink@1.9.2
```
