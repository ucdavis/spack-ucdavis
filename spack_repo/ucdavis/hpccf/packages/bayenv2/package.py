# Copyright 2013-2022 Lawrence Livermore National Security, LLC and other
# Spack Project Developers. See the top-level COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

from spack_repo.builtin.build_systems.generic import Package
from spack.package import *


class Bayenv2(Package):
    """Loci involved in local adaptation can potentially be identified by an unusual correlation between allele frequencies and important ecological variables, or by extreme allele frequency differences between geographic regions. However, such comparisons are complicated by differences in sample sizes and the neutral correlation of allele frequencies across populations due to shared history and gene flow. To overcome these difficulties, we have developed a Bayesian method that estimates the empirical pattern of covariance in allele frequencies between populations from a set of markers, and then uses this as a null model for a test at individual SNPs. Graham developed this method in collaboration with David Witonsky, Anna Di Rienzo and Jonathan Pritchard."""

    homepage = "https://bitbucket.org/tguenther/bayenv2_public/src/master/"
    

    # Bitbucket regenerates this archive, so its checksum changes while the contents do not
    # (bayenv2 and calc_bf.sh were compared with the previous install on 2026-12-08). The
    # upstream workspace is marked deactivated; keep a copy in the mirror.
    version("2.0", sha256="d1b70f5acb9ead25b373860af134117645ce3d861bf24ba3f6ef80bbd87e2635",
            url = "https://bitbucket.org/tguenther/bayenv2_public/get/edcea648df0f.zip")

    def install(self, spec, prefix):
        mkdir(prefix.bin)
        install('bayenv2', prefix.bin)
        install('calc_bf.sh', prefix.bin)
