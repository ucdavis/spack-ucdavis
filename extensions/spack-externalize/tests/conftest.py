# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Reuse the fixtures of Spack's own test suite (mock repository, store, configuration)."""
import os

# Spack's mock configuration takes its "user" and "system" scopes from these variables when
# they are set, and its fixtures write to the user scope (install tree, environments root).
# The spack/blue module sets SPACK_USER_CONFIG_PATH, so without this the test suite writes a
# mock config.yaml into the real user scope of the deployment and breaks every later command.
# Dropping them makes the mock scopes fall back to their temporary directories. This must run
# before Spack's fixtures are imported and built.
for _variable in ("SPACK_USER_CONFIG_PATH", "SPACK_SYSTEM_CONFIG_PATH"):
    os.environ.pop(_variable, None)

from spack.test.conftest import *  # noqa: E402,F401,F403

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def isolated_store(temporary_store):
    """Run every test against an empty temporary store.

    Spack adds the compilers installed in the store to each solve. Without this, a test that
    only concretizes would read the real store of the deployment and fail on its packages,
    which do not exist in the mock repository.
    """
    yield temporary_store
