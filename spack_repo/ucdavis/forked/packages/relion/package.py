# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)

# UC Davis fork of builtin @ v2026.10.0: keeps 5.0.0 (removed upstream, still deployed); adds
# conda_python/torch_home (point RELION 5's Python tools at an external conda env instead of
# py-relion), gpu_delay (stagger GPU start-up to limit power spikes), gctf, system TBB for
# +altcpu, amdfftw as the FFTW provider, and THRUST_IGNORE_CUB_VERSION_CHECK for CUDA 11+
# with FFTW.
#
# 2026-12-10, for 5.1.1 (a tag without a GitHub release) and after an audit against the
# 4.0.1, 5.0.x and 5.1.1 CMake files:
# - 5.1 uses FindCUDAToolkit and CMAKE_CUDA_ARCHITECTURES: every cuda_arch value is passed,
#   CUDARCH and cudarch-override.patch are 5.0.1 only, and it needs cmake 3.21 and C++17.
# - torch_home= is kept even when the directory is not visible on the build host, and CMake
#   never asks torch for its default. Upstream drops a missing path, falls back to
#   ~/.cache/torch of the building user and writes that into the wrappers.
# - Every relion_python_* wrapper reads RELION_TORCH_HOME at run time, so a site sets the
#   weights directory in the module (modules.yaml) without a rebuild; torch_home= is only
#   the default when that variable is not set.
# - DoublePrec_GPU was never a RELION option (it is DoublePrec_ACC), so +double-gpu did
#   nothing; CudaTexture is DeviceTexture from 5.0.
# - AMDFFTW=ON makes RELION download and build its own amd-fftw; the Spack amdfftw is found
#   without it. THRUST_IGNORE_CUB_VERSION_CHECK is not read by any RELION CMake file.
# - build_type defaults to Release as upstream does; RelWithDebInfo adds -DDEBUG and
#   -DDEBUG_CUDA.
# - +python exists only for 5.0.1, the one version py-relion matches.

import glob
import os

from spack_repo.builtin.build_systems.cmake import CMakePackage
from spack_repo.builtin.build_systems.cuda import CudaPackage

from spack.package import *


class Relion(CMakePackage, CudaPackage):
    """RELION (for REgularised LIkelihood OptimisatioN, pronounce rely-on) is a
    stand-alone computer program that employs an empirical Bayesian approach to
    refinement of (multiple) 3D reconstructions or 2D class averages in
    electron cryo-microscopy (cryo-EM)."""

    homepage = "https://www2.mrc-lmb.cam.ac.uk/relion"
    git = "https://github.com/3dem/relion.git"
    url = "https://github.com/3dem/relion/archive/4.0.0.zip"
    maintainers("dacolombo", "Markus92")

    license("GPL-2.0-only")

    # The source still reports RELION_SHORT_VERSION 5.1.0.
    version("5.1.1", sha256="1bf75dcf287fb6d591cd4194c0d0cddf98590ae36c54fafbbcb7aa4daef85ec6")
    version("5.0.1", sha256="3253230cd4b3d9633a5cac906937039b9971eb9430c3e2d838473777fb811f4c")
    version("5.0.0", sha256="800ad0c0aa778cbf584fcf8986976645f2b25d677a80f168e5397975b9db6e47")
    version("4.0.1", sha256="7e0d56fd4068c99f943dc309ae533131d33870392b53a7c7aae7f65774f667be")
    version("4.0.0", sha256="0987e684e9d2dfd630f1ad26a6847493fe9fcd829ec251d8bc471d11701d51dd")

    # 3.1.4 latest release in 3.1 branch
    version("3.1.4", sha256="3bf3449bd2d71dc85d2cdbd342e772f5faf793d8fb3cda6414547cf34c98f34c")
    version("3.1.3", sha256="e67277200b54d1814045cfe02c678a58d88eb8f988091573453c8568bfde90fc")
    version("3.1.2", sha256="dcdf6f214f79a03d29f0fed2de58054efa35a9d8401543bdc52bfb177987931f")
    version("3.1.1", sha256="63e9b77e1ba9ec239375020ad6ff631424d1a5803cba5c608c09fd44d20b1618")
    version("3.1.0", sha256="8a7e751fa6ebcdf9f36046499b3d88e170c4da86d5ff9ad1914b5f3d178867a8")

    # 3.0.8 latest release in 3.0 branch
    version("3.0.8", sha256="18cdd58e3a612d32413eb37e473fe8fbf06262d2ed72e42da20356f459260973")
    version("3.0.7", sha256="a6d37248fc4d0bfc18f4badb7986dc1b6d6849baa2128b0b4dade13cb6991a99")

    # relion master contains development code
    # contains 3.0 branch code
    version("master")

    variant("gui", default=True, description="build the gui")
    variant("cuda", default=True, description="enable compute on gpu")
    variant("double", default=True, description="double precision (cpu) code")
    variant("double-gpu", default=False, description="double precision gpu")
    variant(
        "python",
        default=True,
        description="Include py-relion Python tools (torch, napari, etc.)",
        when="@5.0.1",
    )

    # if built with purpose=cluster then relion will link to gpfs libraries
    # if that's not desirable then use purpose=desktop
    variant(
        "purpose",
        default="cluster",
        values=("cluster", "desktop"),
        description="build relion for use in cluster or desktop",
    )

    variant(
        "build_type",
        default="Release",
        description="The build type to build",
        values=("Debug", "Release", "RelWithDebInfo", "Profiling", "Benchmarking"),
    )

    # these new values were added in relion 3
    # do not seem to cause problems with < 3
    variant("mklfft", default=False, description="Use MKL rather than FFTW for FFT")
    variant(
        "allow_ctf_in_sagd",
        default=True,
        description=(
            "Allow CTF-modulation in SAGD, as specified in Claim 1 of patent US10,282,513B2"
        ),
        when="@3",
    )
    variant("altcpu", default=False, description="Use CPU acceleration", when="~cuda")

    variant(
        "external_motioncor2",
        default=False,
        description="Have external motioncor2 available in addition to Relion builtin",
    )
    variant(
        "ghostscript",
        default=True,
        description="Use ghostscript for merging EPS diagnostic plots into PDF logfiles",
        when="@4:",
    )
    variant("gctf", default=False, description="Install gctf dependency (requires manual download)")
    variant("gpu_delay", default=False, description="Delay GPU start to alleviate power spikes")
    variant(
        "conda_python",
        default="none",
        values=any,
        description="Python interpreter for the relion_python_* tools (e.g. a conda env)",
        when="@5:",
    )
    variant(
        "torch_home",
        default="none",
        values=any,
        description="Default TORCH_HOME for the model weights (RELION_TORCH_HOME overrides it)",
        when="@5:",
    )

    depends_on("c", type="build")
    depends_on("cxx", type="build")
    depends_on("mpi")
    depends_on("cmake@3:", type="build")
    depends_on("cmake@3.21:", type="build", when="@5.1:")
    depends_on("binutils@2.32:", type="build")
    depends_on("fftw-api", when="~mklfft")
    depends_on("fftw precision=float,double", when="~mklfft ^[virtuals=fftw-api] fftw")
    depends_on("amdfftw precision=float,double", when="~mklfft ^[virtuals=fftw-api] amdfftw")

    # use the +xft variant so the interface is not so horrible looking
    depends_on("fltk+xft", when="+gui")

    depends_on("libtiff")
    depends_on("libpng", when="@4:")

    depends_on("cuda@9:", when="@3: +cuda")
    conflicts("cuda@13:", when="@:5.0.0 +cuda")
    # 5.1 compiles the CUDA sources as C++17 through FindCUDAToolkit
    depends_on("cuda@11:", when="@5.1: +cuda")
    depends_on("tbb", when="+altcpu")
    depends_on("mkl", when="+mklfft")
    depends_on("ctffind@4.1:4", type="run")
    depends_on("motioncor2", type="run", when="+external_motioncor2")
    depends_on("gctf", type="run", when="+gctf")

    # ghostscript is only needed at runtime for merging EPS diagnostic plots
    # into PDF logfiles. Relion gracefully degrades when gs is missing
    # (creates empty placeholder PDFs, individual EPS files are still produced).
    depends_on("ghostscript", type="run", when="+ghostscript")
    depends_on("pbzip2", type="run", when="@5:")
    depends_on("xz", type="run", when="@5:")
    depends_on("zstd", type="run", when="@5:")

    # py-relion is now gated behind +python variant
    for arch in CudaPackage.cuda_arch_values:
        depends_on(
            f"py-relion@5.0.1 +cuda cuda_arch={arch}",
            type=("build", "run"),
            when=f"@5.0.1 +python +cuda cuda_arch={arch}",
        )
    depends_on("py-relion@5.0.1 ~cuda", type=("build", "run"), when="@5.0.1 +python ~cuda")

    patch("0002-Simple-patch-to-fix-intel-mkl-linking.patch", when="@:3.1.1 os=ubuntu18.04")
    patch(
        "https://github.com/3dem/relion/commit/2daa7447c1c871be062cce99109b6041955ec5e9.patch?full_index=1",
        sha256="4995b0d4bc24a1ec99042a4b73e9db84918eb6f622dacb308b718146bfb6a5ea",
        when="@4.0.0",
    )
    # Tensor2x2::dyadicProduct names members that do not exist. gcc accepts the unused template;
    # icpx stops with "no member named 'xz'". Fixed upstream after 5.0.0.
    patch(
        "https://github.com/3dem/relion/commit/9f37cffbe6915cb184bd49fdc0dd69f3ee0e4c4d.patch?full_index=1",
        sha256="a351fa482e15eea3028390e47d5a5f03011883a1d228991c2636232b03f504bb",
        when="@4.0.0:4.0.1 %oneapi",
    )
    patch("cudarch-override.patch", when="@5.0.1 +cuda")
    patch("delay_gpu_start.patch", when="@4.0.0:5.0 +gpu_delay")
    patch("delay_gpu_start-5.1.patch", when="@5.1: +gpu_delay")
    # icpx 2023.2.4, 2024.0.2 and 2025.2.1 crash (frontend, exit 139) on class members named in
    # an OpenMP shared() clause in BackProjector::applyHelicalSymmetry. The members are shared
    # through 'this' anyway, so the patch only removes them from the clause.
    patch("icx-omp-shared-members.patch", when="@5.1: %oneapi")

    def cmake_args(self):
        args = [
            "-DGUI=%s" % ("+gui" in self.spec),
            "-DDoublePrec_CPU=%s" % ("+double" in self.spec),
            "-DDoublePrec_ACC=%s" % ("+double-gpu" in self.spec),
            "-DMKLFFT=%s" % ("+mklfft" in self.spec),
            "-DALTCPU=%s" % ("+altcpu" in self.spec),
        ]
        if self.spec.satisfies("@3"):
            # not an option of RELION 4 or 5
            args.append("-DALLOW_CTF_IN_SAGD=%s" % ("+allow_ctf_in_sagd" in self.spec))
        if self.spec.satisfies("+gui"):
            incs = [f"-I{self.spec[lib].prefix.include}" for lib in ["libx11", "xproto"]]
            args += ["-DCMAKE_CXX_FLAGS=" + " ".join(incs)]

        if "+cuda" in self.spec:
            carch = self.spec.variants["cuda_arch"].value[0]

            # relion+cuda requires selecting cuda_arch
            if carch == "none":
                raise ValueError("Must select a value for cuda_arch")
            texture = "DeviceTexture" if self.spec.satisfies("@5:") else "CudaTexture"
            args += ["-DCUDA=ON", f"-D{texture}=ON"]
            if self.spec.satisfies("@5.1:"):
                # becomes CMAKE_CUDA_ARCHITECTURES, which takes a list
                args.append(self.define("CUDA_ARCH", list(self.spec.variants["cuda_arch"].value)))
                if self.spec.satisfies("%oneapi"):
                    # Without this nvcc takes g++ from PATH as its host compiler, and RELION
                    # hands it icpx's OpenMP flag (-fiopenmp), which g++ rejects. nvcc does not
                    # list icpx as supported, so the version check has to be overridden.
                    args.append(self.define("CMAKE_CUDA_HOST_COMPILER", os.environ["CXX"]))
                    args.append(self.define("CMAKE_CUDA_FLAGS", "-allow-unsupported-compiler"))
            else:
                args.append("-DCUDA_ARCH=%s" % (carch))

            if self.spec.satisfies("@5.0.1"):
                cuda_flags = " ".join(
                    CudaPackage.cuda_flags(self.spec.variants["cuda_arch"].value)
                )
                args += [f"-DCUDARCH={cuda_flags}"]

        if self.spec.satisfies("+altcpu"):
            args += [
                "-DFORCE_OWN_TBB=OFF",
                self.define("TBB_INCLUDE_DIR", self.spec["tbb"].headers.directories[0]),
                self.define("TBB_LIBRARY", self.spec["tbb"].libs.directories[0]),
            ]

        if self.spec.satisfies("@5: ~cuda"):
            # Relion 5 defaults to CUDA=ON so it has to be explicitly disabled.
            args.append("-DCUDA=OFF")

        if self.spec.satisfies("@5:"):
            if self.spec.satisfies("+python"):
                args.append(f"-DPYTHON_EXE_PATH={self.spec['python'].command.path}")
            elif self._conda_python:
                args.append(self.define("PYTHON_EXE_PATH", self._conda_python))
            else:
                # With the existence check removed in patch(), this stops CMake from
                # looking for a conda environment named relion-5.x on the build host.
                args.append("-DPYTHON_EXE_PATH=/does-not-exist")
            args.append("-DFETCH_WEIGHTS=OFF")
            torch_home = self.spec.variants["torch_home"].value
            if torch_home != "none":
                args.append(self.define("TORCH_HOME_PATH", torch_home))

        return args

    @property
    def _conda_python(self):
        """The external interpreter from conda_python=, or None."""
        if self.spec.satisfies("@5:") and self.spec.variants["conda_python"].value != "none":
            return self.spec.variants["conda_python"].value
        return None

    def patch(self):
        if self.spec.satisfies("@5:"):
            # Keep PYTHON_EXE_PATH and TORCH_HOME_PATH as given, and do not ask torch for
            # its default home (~/.cache/torch of the building user). See the header.
            find_conda = join_path("cmake", "FindCondaPython.cmake")
            filter_file(
                r'if\(NOT (PYTHON_EXE|TORCH_HOME)_PATH STREQUAL "" AND NOT EXISTS .*',
                "if(FALSE)",
                find_conda,
            )
            filter_file(r'if \(TORCH_HOME_PATH STREQUAL ""\)', "if (FALSE)", find_conda)

            # Let each site choose the weights directory at run time: RELION_TORCH_HOME (set
            # in the module, see modules.yaml) wins over the build-time torch_home=. Upstream
            # sets TORCH_HOME in only some of the wrappers, and only from the build-time path.
            for wrapper in glob.glob(join_path("scripts", "python_*.in")):
                filter_file(
                    r'^python_executable="@PYTHON_EXE_PATH@"$',
                    'python_executable="@PYTHON_EXE_PATH@"\n'
                    'relion_torch_home="${RELION_TORCH_HOME:-@TORCH_HOME_PATH@}"\n'
                    'if [ -n "$relion_torch_home" ]; then\n'
                    '    export TORCH_HOME="$relion_torch_home"\n'
                    "fi",
                    wrapper,
                )
                filter_file(
                    r'^torch_home="@TORCH_HOME_PATH@"$',
                    'torch_home="$relion_torch_home"',
                    wrapper,
                )

        # Remove flags not recognized by the NVIDIA compilers
        if self.spec.satisfies("%nvhpc"):
            filter_file("-std=c99", "-c99", "src/apps/CMakeLists.txt")

        # set up some defaults
        filter_file(
            r"(#define DEFAULTQSUBLOCATION).*",
            r'\1 "{0}"'.format(join_path(self.spec.prefix.bin, "relion_qsub.csh")),
            join_path("src", "pipeline_jobs.h"),
        )
        filter_file(
            r"(#define DEFAULTCTFFINDLOCATION).*",
            r'\1 "{0}"'.format(join_path(self.spec["ctffind"].prefix.bin, "ctffind")),
            join_path("src", "pipeline_jobs.h"),
        )

        if "+external_motioncor2" in self.spec:
            filter_file(
                r"(#define DEFAULTMOTIONCOR2LOCATION).*",
                r'\1 "{0}"'.format(join_path(self.spec["motioncor2"].prefix.bin, "MotionCor2")),
                join_path("src", "pipeline_jobs.h"),
            )

    @run_after("install")
    def stub_python_scripts(self):
        """When ~python (and no conda_python), replace relion_python_* scripts with a clear
        error stub."""
        no_python = self.spec.satisfies("@5:") and not self.spec.satisfies("+python")
        if no_python and not self._conda_python:
            stub = (
                "#!/usr/bin/env bash\n\n"
                'echo "This build of RELION does not support Python commands."\n'
                "exit 1\n"
            )
            for path in glob.glob(join_path(self.prefix.bin, "relion_python_*")):
                with open(path, "w") as f:
                    f.write(stub)

    def setup_run_environment(self, env):
        env.set("RELION_CTFFIND_EXECUTABLE", self.spec["ctffind"].prefix.bin.ctffind)

    def setup_build_environment(self, env):
        # Nothing in the build may write model weights to the home directory.
        env.set("TORCH_HOME", join_path(self.stage.path, "torch-home"))
