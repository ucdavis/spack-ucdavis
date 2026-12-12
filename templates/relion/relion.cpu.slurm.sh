#!/bin/bash -l
#
# RELION job script for Slurm: CPU builds.
# RELION fills in the fields in capitals from the "Running" tab. The extra fields
# (email, memory, time, account) are defined in the relion module.
#
#SBATCH --job-name=XXXnameXXX
#SBATCH --output=XXXoutfileXXX
#SBATCH --error=XXXerrfileXXX
#SBATCH --partition=XXXqueueXXX
#SBATCH --account=XXXextra4XXX
#SBATCH --time=XXXextra3XXX
#SBATCH --mail-user=XXXextra1XXX
#SBATCH --mail-type=ALL
#SBATCH --no-requeue
#
# MPI tasks, and threads for each task. Total CPUs = tasks x threads.
#SBATCH --ntasks=XXXmpinodesXXX
#SBATCH --cpus-per-task=XXXthreadsXXX
#
# Memory for each CPU, in MB. Total memory = tasks x threads x this value.
#SBATCH --mem-per-cpu=XXXextra2XXX

source /cvmfs/hpc.ucdavis.edu/sw/spack-prod/spack-ucdavis/templates/relion/relion.job.sh

# RELION repeats this line for each MPI command of the job.
srun --mpi=pmix -n "$SLURM_NTASKS" XXXcommandXXX
