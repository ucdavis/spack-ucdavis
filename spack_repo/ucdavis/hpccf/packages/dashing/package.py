# Copyright 2013-2023 Lawrence Livermore National Security, LLC and other
# Spack Project Developers. See the top-level COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import shutil

from spack_repo.builtin.build_systems.makefile import MakefilePackage

from spack.package import *


class Dashing(MakefilePackage):
    """dashing sketches and computes distances between fasta and fastq data."""

    homepage = "https://github.com/dnbaker/dashing"
    git = "https://github.com/dnbaker/dashing"

    maintainers("camillescott")

    version("1.0.3",
            submodules=True,
            commit="04edb794b85944e9f4a9abeaca19be2baa745d79")

    version("0.5.7b",
            submodules=True,
            commit="9de3dda38f2c212d7ce155c5596d737d78b54eaa")

    version("0.4.0",
            submodules=True,
            get_full_repo=True,
            commit="c4f9c1353892161ce83f373ca6dd02febe353bb8")

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("git", type="build", when="@0.4.0")

    # Neither Intel compiler builds dashing: icc stops in src/dashing.cpp of 0.4.0 (target
    # attributes in libpopcnt.h, internal error in vec.h) and icx on the AVX-512 code of 1.0.3.
    # Without this the solver falls back to them when the gcc bound below excludes the default.
    requires("%gcc", msg="dashing builds only with gcc")
    # 0.4.0 builds with gcc 7.5 and, with the include added in patch(), gcc 13.5.
    # 1.0.3 builds with gcc 13.5 but not gcc 7 (no _mm256_setr_m128i). 0.5.7b is untested with
    # newer gcc, so it keeps the old bound.
    conflicts("%gcc@8:", when="@0.5.7b")
    conflicts("%gcc@:7", when="@1:")

    build_targets = ["dashing"]
    no_cache = True

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        env.set("PREFIX", self.prefix)

    @when("@0.4.0")
    def patch(self):
        # gcc 8 and later no longer pull <ostream> in through <iterator>. The header lives in
        # submodules, so edit it in place.
        for header in find(".", "compact_iterator.hpp"):
            filter_file("#include <iterator>", "#include <iterator>\n#include <ostream>", header)

    def build(self, spec, prefix):
        if spec.satisfies("@0.4.0"):
            zstd_path = join_path("bonsai", "zstd")
            shutil.rmtree(zstd_path, ignore_errors=True)
            git = which("git", required=True)
            git("clone", "--recursive", "--single-branch", "--branch", "dev",
                "https://github.com/facebook/zstd", zstd_path)
            with working_dir(zstd_path):
                make("lib")
            shutil.move(join_path(zstd_path, "lib", "libzstd.a"), "bonsai")
            # Several rules rebuild and move libzstd.a; in parallel they race
            # ("mv: cannot stat 'lib/libzstd.a'").
            make(parallel=False)
        else:
            make()

    def install(self, spec, prefix):
        make("PREFIX={0}".format(prefix), "install")
