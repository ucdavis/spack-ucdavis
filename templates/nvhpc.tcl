{% extends "default.tcl" %}
{# The nvhpc external is +mpi, so Spack makes it a member of the mpi family as well as the
   compiler family, with the modulepaths of an MPI provider. openmpi and mpich are in the mpi
   family too: loading the openmpi built with nvhpc then unloads nvhpc itself (or fails, with
   require_via on). Present nvhpc as a compiler only. The MPI bundled with nvhpc stays on PATH;
   nothing is built against it. Paths of the MPI role carry the hash (nvhpc/<version>-<hash>). #}
{% block provides %}
{{ pad }}# Services provided by the package
{{ pad }}family compiler

{{ pad }}# Loading this module unlocks the path below unconditionally
{% for path in install.unlocked_paths if ('/' ~ install.name_part ~ '/' ~ install.version_part) not in path %}
{{ pad }}prepend-path MODULEPATH {{ '{' }}{{ path }}{{ '}' }}
{% endfor %}
{% endblock %}
