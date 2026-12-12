# UC Davis fork of builtin unblur (2026-12-11). The builtin recipe cannot build on current Spack:
# - it declares no language dependencies, so no compiler is selected and its conflicts never apply;
# - its download URL is dead (the lab moved to umassmed.edu; same file, same checksum);
# - it hard-codes FC=ifort, and configure keys its flags on that literal name;
# - the Intel flags -openmp and -openmp-report no longer exist (now -qopenmp);
# - editing 'missing' makes make re-run autoconf, and the regenerated configure deletes the
#   source directory src/core.
# Built by hand with ifx 2025.2.1; gfortran is not tested, so the conflicts stay.
#
# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.autotools import AutotoolsPackage

from spack.package import *


class Unblur(AutotoolsPackage):
    """Unblur is used to align the frames of movies recorded on an electron
    microscope to reduce image blurring due to beam-induced motion."""

    homepage = "https://grigoriefflab.umassmed.edu/unblur_summovie"
    url = "https://grigoriefflab.umassmed.edu/system/tdf/unblur_1.0.2.tar.gz?file=1&type=page&id=4902"

    # extension: the URL ends in a query string
    version(
        "1.0.2",
        sha256="1aa72b1f944114987ede644e1866eaebc08e191ecc566b3461409449360931e2",
        extension="tar.gz",
    )

    variant("openmp", default=True, description="Enable OpenMP support")
    variant("shared", default=True, description="Dynamic linking")

    depends_on("c", type="build")
    depends_on("fortran", type="build")

    depends_on("zlib-api")
    depends_on("jpeg")
    depends_on("libtiff")
    depends_on("gsl")
    depends_on("jbigkit")
    depends_on("fftw@3:")
    # Requires Intel Fortran compiler
    conflicts("%gcc")
    conflicts("%apple-clang")
    conflicts("%clang")
    conflicts("%cce")
    conflicts("%xl")
    conflicts("%xl_r")
    conflicts("%nag")

    configure_directory = "src"

    # The shipped build system must not be regenerated (see the header).
    no_regen = ["AUTOCONF=:", "AUTOMAKE=:", "ACLOCAL=:", "AUTOHEADER=:"]

    def patch(self):
        # configure tests the literal name "ifort"; Spack passes the wrapper's full path, and
        # the compiler may be ifx.
        configure = join_path("src", "configure")
        filter_file(
            r'test "x\$FC" = "xifort"',
            'case "$FC" in *ifort|*ifx) true ;; *) false ;; esac',
            configure,
        )
        filter_file(
            r"test \$FC = ifort",
            'case "$FC" in *ifort|*ifx) true ;; *) false ;; esac',
            configure,
        )
        makefile_in = join_path("src", "Makefile.in")
        filter_file(r" -openmp-report", "", makefile_in)
        filter_file(
            r"(FC_IS_INTEL_TRUE@.*am__append_\d+ =) -openmp", r"\1 -qopenmp", makefile_in
        )

    def configure_args(self):
        spec = self.spec
        return [
            "--enable-static={0}".format("yes" if "~shared" in spec else "no"),
            "--enable-openmp={0}".format("yes" if "+openmp" in spec else "no"),
            "--enable-optimisations=yes",
        ]

    def build(self, spec, prefix):
        with working_dir("src"):
            make(*self.no_regen, parallel=False)

    def install(self, spec, prefix):
        with working_dir("src"):
            make("install", *self.no_regen)
