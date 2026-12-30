{% extends "default.tcl" %}
{#
  RELION queue settings for the GUI ("Running" tab), for every cluster on the central stack.
  One template for all builds; it reads the spec:
    +cuda              adds the "GPU resources" field and selects the GPU job script
    target=x86_64_v4   adds a Slurm node constraint to the submit command
  The job scripts are in templates/relion/. Site paths that are not part of the spec
  (MotionCor2, Gctf, the torch weights) are set in env/main/spack.yaml under modules: relion.
#}
{% set job_dir = "/cvmfs/hpc.ucdavis.edu/sw/spack-prod/spack-ucdavis/templates/relion" %}
{% set gpu = spec.satisfies("+cuda") %}
{% set core_compiler = spec.satisfies("%gcc") %}
{% block footer %}
{{ super() }}

# The modules a job needs to get this build again, in load order. The job script loads them.
setenv RELION_JOB_MODULES "{% if not core_compiler %}{{ spec["c"].name }}/{{ spec["c"].version }} {% endif %}{{ spec["mpi"].name }}/{{ spec["mpi"].version }} [module-info name]"

# Store path, not the view path the recipe's value is rewritten to: the view links
# environment roots only, and the ctffind this build depends on is not always a root.
setenv RELION_CTFFIND_EXECUTABLE "{{ spec["ctffind"].prefix }}/bin/ctffind"

setenv RELION_QUEUE_USE "yes"
setenv RELION_QUEUE_NAME "low"
setenv RELION_SHELL "bash"
setenv RELION_SCRATCH_DIR "/tmp/"
setenv RELION_QSUB_TEMPLATE "{{ job_dir }}/relion.{{ "gpu" if gpu else "cpu" }}.slurm.sh"
{% if spec.satisfies("target=x86_64_v4") %}
# AVX-512 build: keep its jobs off nodes that cannot run it.
setenv RELION_QSUB_COMMAND "{{ job_dir }}/relion.sbatch.sh --constraint='zen4|zen5|icelake|skylake'"
{% else %}
setenv RELION_QSUB_COMMAND "{{ job_dir }}/relion.sbatch.sh"
{% endif %}

setenv RELION_QSUB_EXTRA_COUNT "{{ 5 if gpu else 4 }}"

setenv RELION_QSUB_EXTRA1 "Email:"
setenv RELION_QSUB_EXTRA1_DEFAULT $user_email
setenv RELION_QSUB_EXTRA1_HELP "The email address for Slurm notifications."

setenv RELION_QSUB_EXTRA2 "Memory per CPU (MB):"
setenv RELION_QSUB_EXTRA2_DEFAULT "10000"
setenv RELION_QSUB_EXTRA2_HELP "Memory for each CPU, in MB. Total memory is (MPI tasks) x (threads) x (memory per CPU)."

setenv RELION_QSUB_EXTRA3 "Job time:"
setenv RELION_QSUB_EXTRA3_DEFAULT "12:00:00"
setenv RELION_QSUB_EXTRA3_HELP "Slurm time limit, as HH:MM:SS or DAYS-HH:MM:SS."

setenv RELION_QSUB_EXTRA4 "Account:"
setenv RELION_QSUB_EXTRA4_HELP "Slurm account (--account)."
{% if gpu %}

setenv RELION_QSUB_EXTRA5 "GPU resources:"
setenv RELION_QSUB_EXTRA5_DEFAULT "2"
setenv RELION_QSUB_EXTRA5_HELP "GPUs to request. A number alone requests any GPU type; TYPE:NUMBER (example: a4000:4) requests one model. Your account must have access to that GPU type in the chosen queue, or the job is rejected. To list GPU types: sinfo -o \"%20N %10c %10m %30G\""
{% endif %}
{% endblock %}
