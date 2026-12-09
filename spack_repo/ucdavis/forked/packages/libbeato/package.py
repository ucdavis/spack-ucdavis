# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.autotools import AutotoolsPackage

from spack.package import *


class Libbeato(AutotoolsPackage):
    """libbeato is a C library containing routines for various uses in Genomics,
    and includes a copy of the freeware portion of the C library
    from UCSC's Genome Browser Group."""

    homepage = "https://github.com/CRG-Barcelona/libbeato"
    git = "https://github.com/CRG-Barcelona/libbeato.git"

    license("GPL-3.0-or-later")

    # Upstream master is broken since 5be49be (2019): a clang-format pass sorted the
    # includes, so beato/*.c include their headers before jkweb/common.h. 0c30432 is the
    # last commit before it, and the one production pinned.
    version("master", commit="0c30432af9c7e1e09ba065ad3b2bc042baa54dc2")

    depends_on("c", type="build")  # generated

    depends_on("htslib", type=("build", "run"))
