# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Register the pytest plugins that Spack's own test fixtures depend on.

Spack 1.3 moved the ``--spack-concretization-cache`` option into a plugin that Spack's root
``conftest.py`` registers. The fixtures imported in ``tests/conftest.py`` read that option, so
this extension has to register the plugin too. pytest accepts ``pytest_plugins`` only in the
conftest of the root directory, which is why this file exists. Spack 1.2 has no such plugin.
"""
try:
    import spack.test.concretization_cache_plugin  # noqa: F401

    pytest_plugins = ["spack.test.concretization_cache_plugin"]
except ImportError:
    pytest_plugins = []
