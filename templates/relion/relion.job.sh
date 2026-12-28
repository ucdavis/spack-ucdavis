# Common part of the RELION job scripts. Sourced by relion.cpu.slurm.sh and
# relion.gpu.slurm.sh; not a job script on its own.
#
# It loads the modules of the RELION build that submitted the job. The relion
# module writes that list to RELION_JOB_MODULES, and sbatch passes the environment
# of the program that submits the job (usually the RELION GUI) to the job.
#
# The job scripts must not be login shells (no "-l" on the "#!" line). A login
# shell runs "module purge" from /etc/profile.d before the script starts. That
# unloads the relion module the job inherited, and so unsets RELION_JOB_MODULES.

if [ -z "${RELION_JOB_MODULES:-}" ]; then
    echo "ERROR: RELION_JOB_MODULES is not set." >&2
    echo "Submit from a shell with a relion module loaded, and do not use --export=NONE." >&2
    exit 1
fi

# Keep a copy: the purge below unsets RELION_JOB_MODULES.
relion_job_modules=${RELION_JOB_MODULES}

# Set up the module command as a login shell does, then unload everything. The
# login default has the gcc openmpi loaded, and with it in place the list of
# another compiler's build loads the gcc build of relion instead.
source /etc/profile
module purge
module is-avail slurm && module load slurm

# word splitting is intended: the value is a list of module names
# shellcheck disable=SC2086
module load ${relion_job_modules} || exit 1

# The relion module that is now loaded sets RELION_JOB_MODULES again. If the
# value differs, a different build was loaded than the one that submitted the job.
if [ "${RELION_JOB_MODULES:-}" != "${relion_job_modules}" ]; then
    echo "ERROR: asked for the modules '${relion_job_modules}'," >&2
    echo "but the loaded relion module is from '${RELION_JOB_MODULES:-nothing}'." >&2
    exit 1
fi

export OMP_NUM_THREADS=${SLURM_CPUS_PER_TASK:-1}

echo "RELION job ${SLURM_JOB_ID:-?} started: $(date)"
echo "Nodes:   ${SLURM_JOB_NODELIST:-$(hostname)}"
echo "CPU:     $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2-)"
echo "Tasks:   ${SLURM_NTASKS:-1} x ${OMP_NUM_THREADS} threads"
echo "Modules: ${RELION_JOB_MODULES}"
echo "Binary:  $(command -v relion_refine_mpi)"
if [ -n "${SLURM_JOB_GPUS:-}${SLURM_GPUS_ON_NODE:-}" ] && command -v nvidia-smi >/dev/null; then
    nvidia-smi
fi

trap 'echo "RELION job ${SLURM_JOB_ID:-?} ended: $(date)"' EXIT
