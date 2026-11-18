# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Calls into Spack internals whose signature differs between Spack 1.2 and Spack 1.3.

Spack 1.3 keeps the configuration, repositories, store and caches of a process in a
``SpackContext`` and passes it to the function that parses externals. Spack 1.2 used the
global configuration and passed the completion mode. Spack 1.3 also moved
``spack.llnl.util.tty`` to ``spack.util.tty``. Everything else in this extension goes through
this module for those.
"""
from typing import Any, Dict

import spack.config
import spack.externals_config

try:
    import spack.context as _context
except ImportError:  # Spack 1.2
    _context = None  # type: ignore[assignment]

try:
    from spack.util import tty  # noqa: F401
except ImportError:  # Spack 1.2
    from spack.llnl.util import tty  # noqa: F401


def config_packages() -> Dict[str, Any]:
    """The ``packages`` configuration of this process, as the configuration scopes define it.

    The libc externals that Spack derives from the compilers are deliberately not added. Spack
    adds them only for the solver: when it looks for compilers it parses the externals of this
    plain configuration, where a reference to libc cannot be resolved.
    """
    config = spack.config.CONFIG if _context is None else _context.default().config
    return config.deepcopy_as_builtin("packages")


def external_parser(packages: Dict[str, Any]):
    """Parse the externals of ``packages`` the way the concretizer does."""
    if _context is None:
        completion = spack.config.get("concretizer:externals:completion", "default_variants")
        return spack.externals_config.create_external_parser(packages, completion)
    return spack.externals_config.create_external_parser(packages, context=_context.default())
