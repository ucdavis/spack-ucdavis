# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# UC Davis fork of builtin @ v2026.10.0: adds 1.3.9 (wfa2-lib, vcflib and simde deps,
# meson.build fixes, installs the helper scripts) and the deprecated 1.1.0 Makefile build.

from spack_repo.builtin.build_systems.meson import MesonPackage

from spack.package import *


class Freebayes(MesonPackage):
    """Bayesian haplotype-based genetic polymorphism discovery and
    genotyping."""

    homepage = "https://github.com/freebayes/freebayes"
    url = "https://github.com/freebayes/freebayes/archive/refs/tags/v1.3.9.tar.gz"
    git = "https://github.com/freebayes/freebayes.git"

    license("MIT")

    version("1.3.9", sha256="41ed3074c7648375286168a6708e02dac6788eaca4ca6039ff5a7ed91f257b53")
    version("1.3.6", sha256="6016c1e58fdf34a1f6f77b720dd8e12e13a127f7cbac9c747e47954561b437f5")
    version("1.3.5", sha256="7e2635690e916ed85cec36b3263e6e5357413a4f2bf3035362d9749335e8a696")
    version(
        "1.1.0",
        commit="39e5e4bcb801556141f2da36aba1df5c5c60701f",
        submodules=True,
        deprecated=True,
    )

    depends_on("c", type="build")  # generated
    depends_on("cxx", type="build")  # generated

    depends_on("cmake", type="build")
    depends_on("gmake", type="build")
    depends_on("zlib-api")

    # Deps for @1.3.5 and beyond
    depends_on("ninja", type="build", when="@1.3.5:")
    depends_on("pkgconfig", type="build", when="@1.3.5:")
    depends_on("htslib", when="@1.3.5:")
    depends_on("zlib-api", when="@1.3.5:")
    depends_on("xz", when="@1.3.5:")
    depends_on("parallel", when="@1.3.5:")
    depends_on("vcftools", when="@1.3.5:")
    depends_on("bc", when="@1.3.5:")
    depends_on("samtools", when="@1.3.5:")

    depends_on("wfa2-lib", when="@1.3.9:")

    # 1.3.8 unbundled vcflib, and the release tarball's contrib/fastahack, smithwaterman and
    # multichoose are empty. libvcflib.a carries fastahack and smithwaterman.
    depends_on("vcflib", when="@1.3.9:")
    # contrib/SeqLib/src/ssw.c includes simde/x86/sse2.h
    depends_on("simde", when="@1.3.9:")

    parallel = False

    @when("@:1.1.0")
    def edit(self, spec, prefix):
        makefile = FileFilter("Makefile")
        b = prefix.bin
        makefile.filter(
            "cp bin/freebayes bin/bamleftalign /usr/local/bin/",
            "cp bin/freebayes bin/bamleftalign {0}".format(b),
        )

    @when("@:1.1.0")
    @run_before("install")
    def make_prefix_dot_bin(self):
        mkdir(prefix.bin)

    @when("@:1.1.0")
    def meson(self, spec, prefix):
        pass

    @when("@:1.1.0")
    def build(self, spec, prefix):
        make()

    @when("@:1.1.0")
    def install(self, spec, prefix):
        make("install")

    @property
    def vcflib_builddir(self):
        return join_path(self.build_directory, "vcflib")

    @when("@1.3.4:")
    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        if self.run_tests:
            env.prepend_path("PATH", self.vcflib_builddir)
            env.prepend_path("PATH", self.build_directory)

    @when("@1.3.4:")
    def check(self):
        mkdir(self.vcflib_builddir)
        with working_dir(self.vcflib_builddir):
            cmake("../../vcflib")
            make()
        with working_dir(self.build_directory):
            ninja("test")

    @when("@1.3.6:")
    def install(self, spec, prefix):
        with working_dir(self.build_directory):
            ninja("install")

        chmod = which("chmod")
        chmod("+x", "scripts/sam_add_rg.pl")
        chmod("+x", "scripts/split_ref_by_bai_datasize.py")

        install("scripts/*", prefix.bin)

    @when("@1.3.9:")
    def patch(self):
        """With the defaults it looks for liblibwfa2.a and liblibvcflib.a, and for vcflib's
        headers in /usr/include only."""

        # ORIGINAL: wfa2lib_dep = cc.find_library('libwfa2') # need to link for vcflib code
        filter_file(r"^wfa2lib_dep\s+=\s+.*", "wfa2lib_dep = cc.find_library('wfa2')", "meson.build")
        # ORIGINAL: vcflib_dep = cc.find_library('libvcflib', required: false)
        filter_file(r"^vcflib_dep\s+=\s+.*", "vcflib_dep = cc.find_library('vcflib')", "meson.build")
        filter_file(
            "/usr/include/vcflib", self.spec["vcflib"].prefix.include.vcflib, "meson.build", string=True
        )
        # fastahack and smithwaterman are compiled into libvcflib.a; there are no separate
        # libraries to find.
        filter_file(
            "cc.find_library('libfastahack', required: true)",
            "dependency('', required: false)",
            "meson.build",
            string=True,
        )
        filter_file(
            "cc.find_library('libsmithwaterman')",
            "dependency('', required: false)",
            "meson.build",
            string=True,
        )
