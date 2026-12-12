# Common part of the RELION job scripts. Sourced by relion.cpu.slurm.sh and
# relion.gpu.slurm.sh; not a job script on its own.
#
# It loads the modules of the RELION build that submitted the job. The relion
# module writes that list to RELION_JOB_MODULES, and sbatch passes it to the job.

if [ -z "${RELION_JOB_MODULES:-}" ]; then
    echo "ERROR: RELION_JOB_MODULES is not set." >&2
    echo "Submit from a shell with a relion module loaded, and do not use --export=NONE." >&2
    exit 1
fi

# word splitting is intended: the value is a list of module names
# shellcheck disable=SC2086
module load ${RELION_JOB_MODULES} || exit 1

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
