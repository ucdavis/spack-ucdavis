# Provider rules for compilers that are not in `packages.yaml`

`packages.yaml` (`packages: all: require:`) picks the BLAS, LAPACK, ScaLAPACK and FFTW providers for
gcc, nvhpc and oneapi only. Those are the compilers that every library is built with. Rules for
compilers used by a few specs are kept here, because each rule in `all: require` is a cost in every
solve: with the three blocks below also in the site list (24 rules), `imagemagick %oneapi_default`
in `env/main` did not finish in over an hour (2026-12-03).

## How to use a block

Put it in the `override:` of the spec group that uses the compiler. Use a plain `require:`. It is
added to the site list, and the conditions do not overlap, so nothing has to be restated.

```yaml
  - group: amd
    specs:
    - quantum-espresso +scalapack %aocc_default
    override:
      packages:
        all:
          require:
          - spec: '%[when=%blas] blas=amdblis'
            when: '%aocc'
          # ... the rest of the block
```

Use `require::` (replace the site list) only when the group needs a provider that a site rule
forbids, for example ctffind and relion with gcc and amdfftw. The `cryoem` group in
`env/main/spack.yaml` is the worked example (2026-12-11). The group must then restate each site rule
that it keeps.

The `special` group in `env/main/spack.yaml` (2026-12-17) is the other form: `require:: []`, no rules
at all. It is for roots whose providers are fully or mostly fixed by the spec row, such as VASP with
nvhpc, which follows the toolchain of an earlier deployment. Each row there names the provider of
every virtual it uses (`^[virtuals=blas,lapack] nvhpc ^[virtuals=scalapack] intel-oneapi-mkl ...`);
a virtual that the row leaves out is the solver's choice.

Without a block, a dependent built with one of these compilers gets whatever the solver picks
(`packages: all: providers` names no BLAS or LAPACK provider). On 2026-12-03 that was openblas for
`plumed %intel_default` and for `py-numpy %c,cxx=llvm@19.1.7`.

## aocc

Not tested with aocc itself: blue has no aocc compiler or toolchain yet. The same form was tested
with classic Intel (below).

```yaml
- spec: '%[when=%blas] blas=amdblis'
  when: '%aocc'
- spec: '%[when=%lapack] lapack=amdlibflame'
  when: '%aocc'
- spec: '%[when=%scalapack] scalapack=amdscalapack'
  when: '%aocc'
- spec: '%[when=%fftw-api] fftw-api=amdfftw'
  when: '%aocc'
```

## Classic Intel

Tested in a group override on 2026-12-03: `plumed %intel_default` took BLAS and LAPACK from
intel-oneapi-mkl, and a gcc group in the same environment kept openblas.

```yaml
- spec: '%[when=%blas] blas=intel-oneapi-mkl'
  when: '%intel-oneapi-compilers-classic'
- spec: '%[when=%lapack] lapack=intel-oneapi-mkl'
  when: '%intel-oneapi-compilers-classic'
- spec: '%[when=%scalapack] scalapack=intel-oneapi-mkl'
  when: '%intel-oneapi-compilers-classic'
- spec: '%[when=%fftw-api] fftw-api=intel-oneapi-mkl'
  when: '%intel-oneapi-compilers-classic'
```

## llvm (clang/flang): same as gcc

`%llvm` also matches a package that links llvm as a library. That is harmless in a gcc or nvhpc
build (same providers) and a conflict only in an oneapi or aocc build that needs both.

```yaml
- spec: '%[when=%blas] blas=openblas'
  when: '%llvm'
- spec: '%[when=%lapack] lapack=openblas'
  when: '%llvm'
- spec: '%[when=%scalapack] scalapack=netlib-scalapack'
  when: '%llvm'
- spec: '%[when=%fftw-api] fftw-api=fftw'
  when: '%llvm'
```

## Spelling

- The virtual must be a conditional dependency inside the spec (`%[when=%blas] blas=...`). Naming
  it in `when:` is unsatisfiable.
- The compiler in `when:` must be in package form (`%aocc`, not `%c=aocc`), or an installed spec
  with another provider can be reused.
- After a change to the site list, concretize a scratch copy of the whole environment. Single-spec
  solves did not show the 24-rule problem.
