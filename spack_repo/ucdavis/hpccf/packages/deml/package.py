# Copyright 2013-2022 Lawrence Livermore National Security, LLC and other
# Spack Project Developers. See the top-level COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

import os
import shutil

from spack_repo.builtin.build_systems.makefile import MakefilePackage

from spack.package import *


class Deml(MakefilePackage):
    """deML: Maximum likelihood demultiplexing for NGS data"""

    homepage = "https://github.com/grenaud/deML"
    url = "https://github.com/grenaud/deML/archive/refs/tags/v1.1.4.tar.gz"

    version("1.1.4", sha256="adbf9f26f622314619d0c1d1514c2d2e079505770fbf1176c7335130bb8ad9fd")

    # deML's Makefile clones these three at build time, two of them unpinned. Fetch them as
    # resources instead, at fixed commits: bamtools at the commit the Makefile resets to,
    # SimpleJSON at its last commit, and libgab at its head when deML 1.1.4 was released
    # (2023-02-09). Newer libgab expects a different bamtools layout and no longer builds
    # the gzstream archive deML links.
    bundled = (
        ("bamtools", "https://github.com/pezmaster31/bamtools.git", "d24d850de17134fe4e7984b26493c5c0a1844b35"),
        ("libgab", "https://github.com/grenaud/libgab.git", "81da9c622242225c76494b7eb2b8c9af03aebc12"),
        ("SimpleJSON", "https://github.com/MJPA/SimpleJSON.git", "611748a1e815e9e9bc9944a8b73f7d6505e77216"),
    )
    for _name, _git, _commit in bundled:
        resource(name=_name, git=_git, commit=_commit, placement="bundled-" + _name)

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("cmake", type="build")  # for the bundled bamtools
    depends_on("zlib-api")

    def edit(self, spec, prefix):
        # Put the resources where the Makefile expects its clones. The release tarball has
        # empty directories in their place.
        for name, _, _ in self.bundled:
            if os.path.isdir(name):
                shutil.rmtree(name)
            os.rename("bundled-" + name, name)

        # No network or git during the build: drop the clone rules' commands and the reset.
        filter_file(r"^\trm -rf .*$", "", "Makefile")
        filter_file(r"^\tgit clone .*$", "", "Makefile")
        filter_file(r"git reset --hard [0-9a-f]+ && ", "", "Makefile")

        # This bamtools (2017) has comparators whose operator() is not const, which
        # libstdc++ rejects from gcc 9.5 on ("comparison object must be invocable as
        # const"). This is https://github.com/grenaud/deML/issues/18.
        filter_file(
            r"(bool operator\(\)\(const MergeItem& lhs, const MergeItem& rhs\))$",
            r"\1 const",
            "bamtools/src/api/internal/bam/BamMultiMerger_p.h",
        )
        filter_file(
            r"(bool operator\(\)\(const BamTools::BamAlignment&( lhs)?, "
            r"const BamTools::BamAlignment&( rhs)?\))$",
            r"\1 const",
            "bamtools/src/api/algorithms/Sort.h",
        )

    def build(self, spec, prefix):
        # The Makefile calls plain "make" for its parts, so there is no jobserver to share.
        make(parallel=False)

    def install(self, spec, prefix):
        mkdirp(prefix.bin)
        install("src/deML", prefix.bin)
