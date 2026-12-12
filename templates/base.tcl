{% extends "modules/modulefile.tcl" %}

{% block environment %}
{{ super() }}
if { [module-info mode load] && [info exists env(deprecate_on)] } {

   set deprecate_on "$env(deprecate_on)"
   unsetenv deprecate_on
   set deprecate_on_s [clock scan "$deprecate_on" -format "%Y-%m-%d"]
   set now_s [clock seconds]

   if { $now_s > $deprecate_on_s } {
      puts stderr "\n******************************************************************"
      puts stderr "ERROR: this module is deprecated and was disabled on $deprecate_on.\n"
      puts stderr "Use a newer version if available. To request software, please see:"
      puts stderr "https://hpc.ucdavis.edu/software-installation-policy"
      puts stderr "******************************************************************"

      exit
   } else {

      puts stderr "\n**********************************************************************"
      puts stderr "WARNING: this module is deprecated; it will be removed on $deprecate_on.\n"
      puts stderr "Use a newer version if available. To request software, please see:"
      puts stderr "https://hpc.ucdavis.edu/software-installation-policy"
      puts stderr "**********************************************************************"
   }
}
{% endblock %}

{% block footer %}

# Look the address up on a real load only: every other evaluation (spider and
# other scans, whatis, display, unload) would launch grep once per modulefile.
set user_email ""
if [module-info mode load] {
    try {
        set user_email [exec -ignorestderr /usr/bin/grep --color=never -Po "^$env(USER):.*\<\\K.*?(?=\>)" /etc/passwd]
    } on error {e} {
        set user_email ""
    }
}
setenv USER_EMAIL $user_email

if [module-info mode load] {
   {% block postload %}
   {% endblock postload %}
}
{% if spec.satisfies("target=x86_64_v4") %}

# AVX-512 build. Here, not in the postload block, so a template that replaces that block
# still gets the warning.
if [module-info mode load] {
   puts stderr "WARNING: {{ spec.name }}/{{ spec.version }} is built with AVX-512 instructions (x86_64_v4)."
   puts stderr "         Run it only on nodes with zen4, zen5, icelake or skylake CPUs."
   puts stderr "         On other nodes it stops with 'Illegal instruction'."
}
{% endif %}

if [module-info mode unload] {
   {% block postunload %}
   {% endblock postunload %}
}

{% endblock footer %}
