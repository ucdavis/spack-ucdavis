# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# UC Davis fork of builtin @ v2026.10.0: adds 1.9.2 (first tagged 1.9 release, release
# tarball, upstream DYNAMIC_ZLIB switch instead of a patch) and declares the C and C++
# compilers for the source builds, without which there are no compiler wrappers and
# cblas.h is not found.

from spack_repo.builtin.build_systems.generic import Package

from spack.package import *


class Plink(Package):
    """PLINK is a free, open-source whole genome association analysis toolset,
    designed to perform a range of basic, large-scale analyses in a
    computationally efficient manner."""

    homepage = "https://www.cog-genomics.org/plink/1.9/"
    git = "https://github.com/chrchang/plink-ng.git"

    version(
        "1.9.2",
        sha256="5db678dc0ccb1f2e23e099a29b8420706a7d39f71cc9a2f9d3609fb6f410a943",
        url="https://github.com/chrchang/plink-ng/archive/refs/tags/v1.9.2.tar.gz",
    )
    version("1.9-beta7.7", commit="8bf44299e6eed58f3ebd27f7e28cead11b814785")
    version("1.9-beta6.27", commit="a2ea957c893fbb0558358edef27f3ecbf3d360f8")
    version(
        "1.07",
        sha256="70c52ee47eed854293832639dbabb41c7c036db3a4881c136e6a71ecff4ac7f4",
        url="https://zzz.bwh.harvard.edu/plink/dist/plink-1.07-x86_64.zip",
        preferred=True,
    )

    with when("@1.9-beta-6.27:"):
        depends_on("zlib-api", when="@1.9-beta6.27:")
        depends_on("blas", when="@1.9-beta6.27:")
        depends_on("lapack", when="@1.9-beta6.27:")
    depends_on("gmake", type="build")
    # The 1.9 sources are C compiled with the C++ compiler; 1.07 is a prebuilt binary.
    depends_on("c", type="build", when="@1.9-beta6.27:")
    depends_on("cxx", type="build", when="@1.9-beta6.27:")

    patch("dynamic_zlib.patch", when="@1.9-beta6.27:1.9-beta6.99")
    patch("dynamic_zlib-1.3.patch", when="@1.9-beta7.7")

    def install(self, spec, prefix):
        mkdirp(prefix.bin)
        if spec.version == Version("1.07"):
            install("plink", prefix.bin)
            install("gPLINK.jar", prefix.bin)
        if spec.version == Version("1.9-beta6.10"):
            install("plink", prefix.bin)

    @when("@1.9-beta6.27:")
    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        env.set("BLASFLAGS", self.spec["blas"].libs.ld_flags)
        env.set("ZLIB", self.spec["zlib-api"].libs.ld_flags)
        if self.spec.satisfies("@1.9.2:"):
            # Releases have no bundled zlib; DYNAMIC_ZLIB makes the sources include the
            # zlib-api provider's <zlib.h>. The Makefile's default CFLAGS point at a
            # ../zlib-<ver> directory that does not exist. Set them in the environment and
            # not on the make command line, so the Makefile can still append -DSTABLE_BUILD.
            flags = "-Wall -O2 -g -I../2.0/simde -DDYNAMIC_ZLIB"
            env.set("CFLAGS", flags)
            env.set("CXXFLAGS", flags)

    @when("@1.9-beta6.27:")
    def install(self, spec, prefix):
        with working_dir("1.9"):
            make()
            mkdir(prefix.bin)
            install("plink", prefix.bin)
