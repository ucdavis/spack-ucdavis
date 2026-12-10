# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.cmake import CMakePackage

from spack.package import *


class Vcflib(CMakePackage):
    """A C++ library for parsing and manipulating VCF files, with a set of
    command line tools built on it."""

    homepage = "https://github.com/vcflib/vcflib"
    git = "https://github.com/vcflib/vcflib.git"

    license("MIT")

    # The release tarballs have empty contrib/ directories; the build needs the submodules
    # (tabixpp, fastahack, smithwaterman, intervaltree, multichoose, filevercmp, fsom, simde).
    version(
        "1.0.12",
        tag="v1.0.12",
        commit="f8425d239e1bc406cdfe46a2e37f47ac3476dd8a",
        submodules=True,
    )

    depends_on("c", type="build")
    depends_on("cxx", type="build")

    depends_on("cmake@3.16:", type="build")
    depends_on("pkgconfig", type="build")
    # pybind11_add_module(pyvcflib ...) is unconditional in CMakeLists.txt
    depends_on("py-pybind11", type="build")
    depends_on("python", type=("build", "link"))

    depends_on("htslib")
    depends_on("wfa2-lib")
    depends_on("zlib-api")
    depends_on("xz")
    depends_on("bzip2")
    depends_on("curl")

    def patch(self):
        # libvcflib.a was installed into bin/.
        filter_file(
            "install(TARGETS vcflib ARCHIVE DESTINATION ${CMAKE_INSTALL_BINDIR})",
            "install(TARGETS vcflib ARCHIVE DESTINATION ${CMAKE_INSTALL_LIBDIR})",
            "CMakeLists.txt",
            string=True,
        )
        # With an external WFA2-lib, ${WFALIB} is a library path and not a target, and
        # install(TARGETS ...) on it is a configure error.
        filter_file(
            "install(TARGETS ${WFALIB} ARCHIVE DESTINATION ${CMAKE_INSTALL_BINDIR})",
            "",
            "CMakeLists.txt",
            string=True,
        )

    def cmake_args(self):
        # Without the submodule, CMakeLists.txt looks for the WFA2-lib headers under
        # this package's own install prefix.
        wfa_inc = "-I" + self.spec["wfa2-lib"].prefix.include.wfa2lib
        return [
            self.define("ZIG", False),
            self.define("BUILD_DOC", False),
            self.define("WFA_GITMODULE", False),
            self.define("CMAKE_INSTALL_LIBDIR", "lib"),
            self.define("CMAKE_C_FLAGS", wfa_inc),
            self.define("CMAKE_CXX_FLAGS", wfa_inc),
            self.define("Python_EXECUTABLE", self.spec["python"].command.path),
        ]

    @run_after("install")
    def install_extra_headers(self):
        # Headers that users of the library (freebayes) include but vcflib does not install.
        install("contrib/tabixpp/tabix.hpp", self.prefix.include.vcflib)
        install("contrib/multichoose/multipermute.h", self.prefix.include.vcflib)
        mkdirp(self.prefix.include.intervaltree)
        install("contrib/intervaltree/IntervalTree.h", self.prefix.include.intervaltree)
