# Copyright 2013-2022 Lawrence Livermore National Security, LLC and other
# Spack Project Developers. See the top-level COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.makefile import MakefilePackage
from spack.package import *


class BwaMem2(MakefilePackage):
    """The tool bwa-mem2 is the next version of the bwa-mem algorithm in bwa. 
    It produces alignment identical to bwa and is ~1.3-3.1x faster depending on 
    the use-case, dataset and the running machine."""

    homepage = "https://github.com/bwa-mem2/bwa-mem2"
    url = "https://github.com/bwa-mem2/bwa-mem2/releases/download/v2.2.1/Source_code_including_submodules.tar.gz"

    version("2.3", sha256="0c48a1ea800af499ae7264b4c8908c4ca35fbe5a7df2ad6106c79aa94bb49cbb")
    version("2.2.1", sha256="9b001bdc7666ee3f14f3698b21673714d429af50438b894313b05bc4688b1f6d")

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("zlib-api")

    patch("stdcheaders.patch")

    conflicts("%gcc@8:")
    # Upstream builds its releases with the Intel compiler and reports them faster than gcc
    # builds. bwa-mem2 is in concretizer:compiler_mixing so that roots built with another
    # compiler can depend on it.
    requires("%intel", msg="bwa-mem2 is built with the classic Intel compiler")

    def url_for_version(self, version):
        return (
            "https://github.com/bwa-mem2/bwa-mem2/releases/download/"
            f"v{version}/Source_code_including_submodules.tar.gz"
        )

    @property
    def build_targets(self):
        return ["CXX={0}".format(spack_cxx), "CC={0}".format(spack_cc), "multi"]

    def install(self, spec, prefix):
        mkdirp(prefix.bin)
        install("bwa-mem2*", prefix.bin)
