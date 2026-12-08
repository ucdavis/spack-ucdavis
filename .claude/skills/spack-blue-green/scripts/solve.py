"""Read-only single-spec solve. Run as: spack [-c ...] -e env/main python solve.py [--no-prefer] [--all] SPEC [LABEL]

Prints the link/run closure of the concretized spec with compilers and install status. Writes nothing.
--no-prefer  do not add the general group's "prefer: %gcc_default" (use for specs outside that group)
--all        also list externals and runtime nodes
"""
import sys
import time

import spack.cmd
import spack.concretize
import spack.config

args = [a for a in sys.argv[1:] if not a.startswith("--")]
flags = {a for a in sys.argv[1:] if a.startswith("--")}
if not args:
    sys.exit(__doc__)
text = args[0]
label = args[1] if len(args) > 1 else text

if "--no-prefer" not in flags:
    scope = spack.config.InternalConfigScope("probe", {"packages": {"all": {"prefer": ["%gcc_default"]}}})
    spack.config.CONFIG.push_scope(scope)

HIDE = ("gcc-runtime", "glibc", "compiler-wrapper", "intel-oneapi-runtime")
start = time.time()
try:
    (spec,) = spack.cmd.parse_specs(text)
    concrete = spack.concretize.concretize_one(spec)
except Exception as e:  # report the solver's reasons, not a traceback
    print(f"[{label}] FAIL {time.time() - start:.0f}s")
    for line in str(e).splitlines()[:12]:
        print("    " + line)
    sys.exit(1)

rows = []
for d in concrete.traverse(deptype=("link", "run")):
    if "--all" not in flags and (d.external or d.name in HIDE):
        continue
    state = "external " if d.external else ("installed" if d.installed else "to-build ")
    rows.append(state + " " + d.format("{namespace}.{name}@{version}/{hash:7} {compilers}"))
print(f"[{label}] OK {time.time() - start:.0f}s")
print("    " + "\n    ".join(rows))
