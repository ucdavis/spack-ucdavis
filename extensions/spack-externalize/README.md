# spack-externalize

A Spack [custom extension](https://spack.readthedocs.io/en/latest/extensions.html) that adds
`spack externalize`: write every root of an environment as an **external package** whose prefix
is the root's projected path in the environment's view.

It exists for chained deployments (`compilers` → `core` → `main`): a later environment consumes
the roots of an earlier one as externals, and this command generates that hand-off instead of
keeping it by hand.

## Usage

```console
$ spack -e env/core externalize -o env/core/externalized.yaml
==> Wrote 43 externals from 13 packages to env/core/externalized.yaml
```

| Option | Effect |
|---|---|
| `-o FILE` | Write to `FILE` (atomically). Without it the YAML goes to standard output. |
| `--view NAME` | View whose projections give the prefixes. Default: `default`. |
| `--prefix-map OLD=NEW` | Replace the leading directory `OLD` of every prefix and compiler path with `NEW`. Repeatable, longest `OLD` first. Use it to publish a stable name, for example `--prefix-map /cvmfs/hpc.ucdavis.edu/sw/spack-blue=/cvmfs/hpc.ucdavis.edu/sw/spack-prod`. |
| `--deps all\|roots\|none` | Which dependencies to record, see below. Default: `all`. |
| `--overlay FILE` | Overlay file to use instead of `externalize.yaml` in the environment directory. |
| `--buildable` | Do not write `buildable: false`. By default every exported package is marked not buildable, so a consumer uses these builds and never rebuilds the package. |
| `--allow-missing` | Skip roots that are not installed or that the view deselects, instead of failing. |
| `--no-validate` | Skip the checks described under [Validation](#validation). |

The consumer includes the file like any other configuration file:

```yaml
spack:
  include:
  - ../core/externalized.yaml
```

## What is generated

One entry per root, unique by hash. Roots that are externals themselves are skipped.

```yaml
packages:
  openmpi:
    externals:
    - spec: openmpi@=5.0.10+atomics+cuda~debug... fabrics:=ucx schedulers:=slurm arch=linux-ubuntu22.04-x86_64_v3
      prefix: /cvmfs/.../env/core/view/linux-x86_64_v3/nvhpc-25.9/openmpi-5.0.10
      id: openmpi-5.0.10-vhze5yu
      dependencies:
      - id: cuda-13.0.2-v335jfs          # another root of the same environment
        deptypes:
        - build
        - link
        - run
      - spec: nvhpc@=25.9                # an external that is already in the configuration
        deptypes:
        - build
        virtuals: c,cxx,fortran
    buildable: false
```

- **`spec`**: name, exact version, every variant, compiler flags and the full architecture.
  `patches` and `dev_path` are left out. The command checks that the root satisfies the string
  it wrote.
- **`prefix`**: the view projection of the root, after `--prefix-map`.
- **`id`**: `<name>-<version>-<compiler>-<compiler version>-<target>`, for example
  `openmpi-5.0.10-gcc-13.5.0-x86_64_v3`. A root with no compiler leaves that part out
  (`cuda-13.0.2-x86_64_v3`). The id has no hash in it, so a root that is rebuilt keeps its id
  and the file does not change. If two roots would share an id (same name, version, compiler
  and target, different variants), those roots get their short hash appended and the command
  prints a warning. Spack does not hash the id.
- **`dependencies`**: the *direct* dependencies of the root that a consumer can resolve, with the
  dependency types and virtuals of the real edge:
  - another exported root is referenced by the `id` of its entry;
  - a dependency that is already an external (a compiler, `openssl`, `munge`, ...) is looked up in
    the packages configuration by name, prefix and version, and referenced by that entry's `id`,
    or by `name@=version` when the entry has none;
  - the libc (`glibc`, `musl`) is never recorded, see [The libc](#the-libc);
  - anything else is private to the installation and is not recorded.

  The compiler edge is what lets a consumer tell `openmpi %gcc` from `openmpi %nvhpc`.
- **`extra_attributes.compilers`**: for compiler packages, the `c`/`cxx`/`fortran` executables
  re-rooted at the view prefix. An executable that is missing from the installation is left out
  and reported, unless an overlay supplies it.

Packages are sorted by name and entries by version, then prefix, so regenerating an unchanged
environment gives an identical file.

### The libc

Every compiled package links to the libc, and in the installation that libc is an external
(`glibc@2.35` at `/usr` on blue). It is not an external of the configuration. Spack derives it
from the configured compilers and adds it in memory, for the solver only.

A generated entry must not depend on it:

- When Spack looks for compilers, it parses every external of the plain configuration. The libc
  is not there, so the reference fails with `depends on 'glibc@=2.35', but there is no such
  external spec in packages.yaml`. This stops every command that needs a compiler. Spack 1.2 did
  not parse dependencies at that point; Spack 1.3 does (spack/spack#52644).
- The libc cannot be declared to repair this. Spack needs the compilers to find the libc, and
  it parses the externals to find the compilers. A libc declared by hand gets Spack's own copy
  next to it, and the reference is then ambiguous.
- The solver does not use the edge. It accepts a concrete external with every libc of the host.

Without the edge, an update of the libc of the operating system does not change the hash of the
exported externals.

## Overlays

Attributes that cannot be derived from the environment go in `externalize.yaml` next to
`spack.yaml` (or in the file given with `--overlay`):

```yaml
externalize:
  overlays:
  - match: gcc
    extra_attributes:
      environment:
        set:
          CUDAFLAGS: --allow-unsupported-compiler
  - match: llvm@16:19
    extra_attributes:
      compilers:
        fortran: bin/flang-new
```

Every overlay whose `match` spec a root satisfies is deep-merged into that root's
`extra_attributes`, in file order. Relative paths under `compilers` are resolved against the
root's prefix in the view. In strings under `environment`, `{prefix}` is replaced by that prefix,
for a variable that must point inside the package (`GOROOT: '{prefix}/go'`). An overlay that matches no root produces a warning.

## Validation

Unless `--no-validate` is given, nothing is written before these checks pass:

1. the output satisfies Spack's `packages.yaml` schema;
2. the output, merged in memory into the current packages configuration, is parsed by Spack's
   own `ExternalSpecsParser`, and every entry comes back with all its dependencies attached.

The check uses the configuration as the scopes define it, without the libc externals that Spack
adds for the solver. This is the configuration Spack parses when it looks for compilers, so it
is the strictest parse the file has to pass.

Entries of the current configuration that have the prefix or id of a generated entry are
ignored during the check: they are an older copy of the same file, included by the environment.

The check runs in the configuration of the *producing* environment. A consumer must include the
same external definitions the producer saw (for `core`, the compilers' externals), otherwise
Spack reports a dependency it cannot resolve. If two existing externals of one package have the
same version, give each of them an `id:` so that they can be referenced without ambiguity.

## How a consumer selects among externals

Checked on Spack 1.2.2 with `core`'s three `openmpi@5.0.10` externals (gcc, oneapi, nvhpc):

| Request in the consumer | Result |
|---|---|
| a dependent built with a toolchain, e.g. `osu-micro-benchmarks %gcc_default ^openmpi@5.0.10` | the `openmpi` external built with the same compiler |
| the same request against externals **without** dependencies (`--deps none`, or hand-written) | an arbitrary one: the oneapi build was returned for a gcc dependent |
| `openmpi@5.0.10 %gcc`, `%gcc@13.5.0`, `%oneapi`, `%nvhpc` | the matching external |
| `openmpi@5.0.10 %c=gcc`, or a toolchain such as `%gcc_default` applied to the external itself | **fails**: "openmpi cannot have a dependency on c" |

The last row is a limit of the solver, not of the generated file: a language-qualified compiler
request (`%c=...`, which is what toolchains expand to) is not matched against the build edge of
an external. An environment that lists an externalized package as its own root must therefore
name the compiler package (`%gcc@13.5.0`) instead of a toolchain. Dependents are not affected.

## Regenerating changes identities

The spec string, the dependencies and the `extra_attributes` of an external are part of its hash.
Regenerating a file whose content changes gives those externals new identities, and every package
already built on top of them is rebuilt. Regenerate a file that an installed environment consumes
only when that rebuild is intended. Installed compilers make this stricter: Spack registers them
and their dependencies in every solve, so an external inside a compiler's closure keeps its old
identity until that compiler is rebuilt.

## Tests

```console
$ spack unit-test --extension=externalize
```

The suite needs `pytest` importable by the Python that runs Spack, for example installed with
`pip install --target DIR pytest` and `PYTHONPATH=DIR`. It uses Spack's mock repository.

`tests/conftest.py` does two things that keep the suite away from the deployment, and both are
required:

- it drops `SPACK_USER_CONFIG_PATH` and `SPACK_SYSTEM_CONFIG_PATH` before Spack's fixtures load.
  Spack's mock configuration takes its user scope from that variable, and its fixtures write to
  it; with the variable set by the `spack/blue` module, a test run leaves a mock `config.yaml` in
  the real user scope, and every later command then looks for the store in a deleted temporary
  directory;
- it gives every test an empty temporary store, because the solver adds the compilers installed
  in the store to each solve.

## Layout

```
spack-externalize/
├── externalize/
│   ├── cmd/externalize.py   # the command: options, orchestration, output
│   ├── compat.py            # Spack internals that differ between Spack 1.2 and 1.3
│   ├── generate.py          # roots -> external entries (specs, prefixes, dependencies, compilers)
│   ├── overlay.py           # overlay file: parsing and merging
│   └── validate.py          # schema and ExternalSpecsParser round trip
├── tests/
├── conftest.py              # registers the pytest plugin Spack 1.3 fixtures need
└── pytest.ini
```

The extension is tested on Spack 1.3.0.dev0 (develop at `d21da622d8`). `compat.py` keeps the
Spack 1.2 code paths, but they are no longer exercised by a test run.
