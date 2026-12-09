# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# UC Davis fork of builtin @ v2026.10.0: adds Gate 8.2 (non-threaded geant4@:10.5) with a
# Slurm cluster-tools patch; the jobsplitter platform patch only applies to 9.0+.
# Gate up to 9.1 is compiled as C++17 when root needs it (see patch()).

from spack_repo.builtin.build_systems.cmake import CMakePackage

from spack.package import *


class Gate(CMakePackage):
    """Simulations of Preclinical and Clinical Scans in Emission Tomography,
    Transmission Tomography and Radiation Therapy

    GATE is an advanced opensource software developed by the international
    OpenGATE collaboration and dedicated to numerical simulations in medical
    imaging and radiotherapy. It currently supports simulations of Emission
    Tomography (Positron Emission Tomography - PET and Single Photon Emission
    Computed Tomography - SPECT), Computed Tomography (CT), Optical Imaging
    (Bioluminescence and Fluorescence) and Radiotherapy experiments. Using an
    easy-to-learn macro mechanism to configurate simple or highly sophisticated
    experimental settings, GATE now plays a key role in the design of new
    medical imaging devices, in the optimization of acquisition protocols and
    in the development and assessment of image reconstruction algorithms and
    correction techniques. It can also be used for dose calculation in
    radiotherapy experiments."""

    homepage = "http://opengatecollaboration.org/"
    url = "https://github.com/OpenGATE/Gate/archive/v9.0.tar.gz"

    license("LGPL-3.0-or-later")

    version("9.4.2", sha256="11dac0770a13b12647c1b8532d8f11bf401e768dec1e2d054ede71544d961b4d")
    version("9.1", sha256="aaab874198500b81d45b27cc6d6a51e72cca9519910b893a5c85c8e6d3ffa4fc")
    version("9.0", sha256="8354f392facc0b7ae2ddf0eed61cc43136195b198ba399df25e874886b8b69cb")
    version("8.2", sha256="edd8b1017310442bb6819a2815d61b63b1da1aef613fea2678aede134cbad741")

    variant("rtk", default=False, description="build support for the Reconstruction Toolkit")
    variant(
        "default_platform",
        default="condor",
        description="select default platform for the cluster tools",
        values=("SGE", "condor", "openPBS", "openmosix", "slurm", "xgrid"),
        multi=False,
    )

    depends_on("c", type="build")  # generated
    depends_on("cxx", type="build")  # generated

    depends_on("geant4@:10.5~threads", when="@8.2")  # Gate needs a non-threaded geant4
    depends_on("geant4@:10.6~threads", when="@9.0")  # Gate needs a non-threaded geant4
    depends_on("geant4@:10.7~threads", when="@9.1")  # Gate needs a non-threaded geant4
    depends_on("geant4@11.4~threads", when="@9.4")
    depends_on("root@6", when="@9.4")
    depends_on("root")
    depends_on("itk@5: +rtk", when="+rtk @9.4")
    depends_on("itk+rtk", when="+rtk")

    patch("cluster_tools_filemerger_Makefile.patch")
    patch("cluster_tools_jobsplitter_Makefile.patch")
    patch("cluster_tools_jobsplitter_platform.patch", when="@9.0:")
    patch("slurm-support-v8.2.patch", when="@8.2")

    def patch(self):
        # Gate up to 9.1 compiles as C++11 or C++14: 8.2 appends -std=c++11 itself, and
        # 9.x takes the flag from the Geant4 use-file. root 6.30 and newer refuses anything
        # below C++17, so compile Gate as C++17 with such a root.
        if self.spec.satisfies("@:9.1 ^root@6.30:"):
            filter_file(
                r"^INCLUDE\(\$\{Geant4_USE_FILE\}\)$",
                'INCLUDE(${Geant4_USE_FILE})\n'
                'SET(CMAKE_CXX_FLAGS "${CMAKE_CXX_FLAGS} -std=c++17")',
                "CMakeLists.txt",
            )
            filter_file(r'-std=c\+\+11"\)', '-std=c++17")', "CMakeLists.txt")

        # The IAEA phase-space code defines min and max as macros, which breaks std::min
        # and std::max in newer root headers (TH1.h). They are used once; rename them.
        if self.spec.satisfies("@:9.1"):
            filter_file(
                r"^#define (min|max)\(a,b\)",
                r"#define iaea_\1(a,b)",
                "source/general/include/GateIAEAUtilities.h",
            )
            filter_file(
                r"\(IAEA_Float\) max\(",
                "(IAEA_Float) iaea_max(",
                "source/general/src/GateIAEAPhsp.cc",
            )

    def cmake_args(self):
        args = []

        if self.spec.satisfies("+rtk"):
            args.extend(["-DGATE_USE_ITK=ON", "-DGATE_USE_RTK=ON"])
        else:
            args.extend(["-DGATE_USE_ITK=OFF", "-DGATE_USE_RTK=OFF"])

        return args

    def setup_build_environment(self, env: EnvironmentModifications) -> None:
        gc_default_platform = self.spec.variants["default_platform"].value
        env.set("GC_DEFAULT_PLATFORM", gc_default_platform)

    def setup_run_environment(self, env: EnvironmentModifications) -> None:
        env.set("GC_GATE_EXE_DIR", self.prefix.bin)
        env.set(
            "GC_CONDOR_SCRIPT", join_path(self.prefix, "share", "jobsplitter", "condor.script")
        )
        env.set("GC_PBS_SCRIPT", join_path(self.prefix, "share", "jobsplitter", "openPBS.script"))
        env.set("GC_SGE_SCRIPT", join_path(self.prefix, "share", "jobsplitter", "SGE.script"))
        env.set("GC_SLURM_SCRIPT", join_path(self.prefix, "share", "jobsplitter", "slurm.script"))

    @run_after("install")
    def cluster_tools(self):
        with working_dir("cluster_tools/filemerger"):
            make()
            make("install", "PREFIX={0}".format(self.prefix))

        with working_dir("cluster_tools/jobsplitter"):
            make()
            make("install", "PREFIX={0}".format(self.prefix))

        script_path = join_path(self.prefix, "share", "jobsplitter")
        mkdirp(script_path)
        install_tree("cluster_tools/jobsplitter/script", script_path)
        install("*.xml", self.prefix.share)
        install("*.db", self.prefix.share)
