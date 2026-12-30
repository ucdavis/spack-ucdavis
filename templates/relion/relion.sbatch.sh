#!/bin/bash
#
# Submit a RELION job script with sbatch. The relion module sets this script as
# RELION_QSUB_COMMAND, so the RELION GUI runs it as: relion.sbatch.sh [options] script
#
# The GUI often runs inside a Slurm job (an interactive srun or salloc session, or
# an Open OnDemand desktop). sbatch passes the environment of the caller to the new
# job, with the SLURM_* variables of that session in it. Slurm sets the variables
# for the options of the new job, but it does not remove the others. srun in the
# new job reads them as options: SLURM_MEM_PER_NODE from a session started with
# --mem conflicts with the --mem-per-cpu of the job script, and srun stops with
# "SLURM_MEM_PER_CPU, SLURM_MEM_PER_GPU, and SLURM_MEM_PER_NODE are mutually
# exclusive".
#
# So remove the Slurm variables of the surrounding job before the call to sbatch.
# Variables that are not about a job stay. Outside a job nothing is removed.

if [ -n "${SLURM_JOB_ID:-}" ]; then
    for var in $(compgen -v SLURM_) SLURMD_NODENAME; do
        case "${var}" in
            SLURM_CONF|SLURM_ROOT|SLURM_JWT|SLURM_TIME_FORMAT) ;;
            *) unset "${var}" ;;
        esac
    done
fi

exec sbatch "$@"
