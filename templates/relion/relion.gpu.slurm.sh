#!/bin/bash -l
#
# RELION job script for Slurm: GPU builds.
# RELION fills in the fields in capitals from the "Running" tab. The extra fields
# (email, memory, time, account, GPUs) are defined in the relion module.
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
#
# GPUs: a number, or TYPE:NUMBER.
# For classification and refinement the first MPI task does not use a GPU, so use
# (number of GPUs + 1) tasks. 3D auto-refine needs at least 3 tasks.
#SBATCH --gres=gpu:XXXextra5XXX
source /cvmfs/hpc.ucdavis.edu/sw/spack-prod/spack-ucdavis/templates/relion/relion.job.sh

# RELION repeats this line for each MPI command of the job.
srun --mpi=pmix -n "$SLURM_NTASKS" XXXcommandXXX
