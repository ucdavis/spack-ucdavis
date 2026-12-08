"""Render tcl module files in memory. Run as: spack -e env/main python render-module.py NAME [--text]

For each concrete root called NAME: template used, line count, target path and whether it exists.
--text also prints the rendered text of the last one. Writes nothing.
"""
import os
import sys

import spack.active_environment
import spack.modules.tcl as tcl
import spack.tengine as tengine

names = [a for a in sys.argv[1:] if not a.startswith("--")]
if not names:
    sys.exit(__doc__)
env = spack.active_environment.active_environment()
jinja = tengine.make_environment()
text = None
for s in sorted(env.concrete_roots(), key=lambda x: (x.name, x.version)):
    if s.name not in names:
        continue
    tag = s.format("{name}@{version}/{hash:7}")
    try:
        w = tcl.TclModulefileWriter.from_spec(s, "default")
        template = w._get_template()
        ctx = w.context.to_dict()
        ctx.update(getattr(s.package, "tcl_context", {}))
        ctx.update(w.conf.context)
        text = jinja.get_template(template).render(ctx)
    except Exception as e:
        print(f"== {tag} FAILED [{type(e).__name__}: {e}]")
        continue
    print(f"== {tag} installed={s.installed} template={template} rendered {len(text.splitlines())} lines")
    print(f"   target: {w.layout.filename}  exists={os.path.exists(w.layout.filename)}")
if text is None:
    print("no concrete root rendered for: " + ", ".join(names))
elif "--text" in sys.argv[1:]:
    print("---- rendered text of the last one ----")
    print(text)
