# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# Forked from builtin (v2026.10.0). Changes: version 1.5.0 (the archive in the site mirror),
# CUDA ranges per version (so a spec needs no ^cuda), and an install step that finds the binary
# below the top directory (the 1.5.0 zip unpacks to MotionCor2_1.5.0/ next to __MACOSX).

import glob
import os

from spack_repo.builtin.build_systems.generic import Package

from spack.package import *


class Motioncor2(Package):
    """MotionCor2 is a multi-GPU program that corrects beam-induced sample
    motion recorded on dose fractionated movie stacks. It implements a robust
    iterative alignment algorithm that delivers precise measurement and
    correction of both global and non-uniform local motions at
    single pixel level, suitable for both single-particle and
    tomographic images. MotionCor2 is sufficiently fast
    to keep up with automated data collection."""

    homepage = "http://msg.ucsf.edu/em/software"
    manual_download = True

    version("1.6.4", sha256="28bb3e6477abf34fe41a78bcb9da9d77d08e2e89ecd41240fab085a308e6c498")
    version("1.5.0", sha256="cdb7b9aceb42d52e2a4c7a5e80270371376aea412d21fa1f1f28d4cc71c81834")
    version("1.4.7", sha256="8c33969b10916835b55f14f3c370f67ebe5c4b2a9df9ec487c5251710f038e6b")

    depends_on("patchelf", type="build")

    # One prebuilt binary per CUDA minor version, so the allowed range is the list of binaries
    # in each zip. Read from the 1.6.4 and 1.5.0 zips on 2026-12-11; the 1.4.7 zip was not
    # available, so its range is the builtin one.
    depends_on("cuda@9.2,10.1:10.2,11.1:11.8,12.1", type="run", when="@1.6.4")
    depends_on("cuda@10.1:10.2,11.1:11.6", type="run", when="@1.5.0")
    depends_on("cuda@10.2,11.1:11.8,12.1", type="run", when="@:1.4")
    depends_on("libtiff", type="run")

    def url_for_version(self, version):
        return "file://{0}/MotionCor2_{1}.zip".format(os.getcwd(), version)

    def install(self, spec, prefix):
        cuda_version = spec["cuda"].version.up_to(2).joined

        name = "MotionCor2_{0}_Cuda{1}_*".format(spec.version, cuda_version)
        found = glob.glob(join_path("**", name), recursive=True)
        found = [f for f in found if "__MACOSX" not in f]
        if len(found) != 1:
            raise InstallError("expected one file matching {0}, found {1}".format(name, found))

        mkdirp(prefix.bin)
        install(found[0], join_path(prefix.bin, "MotionCor2"))
        set_executable(join_path(prefix.bin, "MotionCor2"))

    @run_after("install")
    def ensure_rpaths(self):
        patchelf = which("patchelf", required=True)
        patchelf(
            "--set-rpath", self.spec["cuda"].prefix.lib64, join_path(self.prefix.bin, "MotionCor2")
        )
