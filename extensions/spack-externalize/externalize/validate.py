# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Check generated externals with Spack's own schema and external parser."""
import copy
from typing import Any, Dict

import spack.config
import spack.error
import spack.schema.packages

from . import compat
from .generate import ExternalizeError


def merge_into_configuration(
    generated: Dict[str, Any], config_packages: Dict[str, Any]
) -> Dict[str, Any]:
    """Return a copy of ``config_packages`` with the generated externals added.

    Entries of the configuration that have the prefix or the id of a generated entry are
    dropped first: they are an older copy of the same output, included by the environment.
    """
    prefixes, ids = set(), set()
    for data in generated.values():
        for entry in data.get("externals", []):
            prefixes.add(entry.get("prefix"))
            ids.add(entry.get("id"))

    merged = copy.deepcopy(config_packages)
    for data in merged.values():
        if isinstance(data, dict) and data.get("externals"):
            data["externals"] = [
                e
                for e in data["externals"]
                if e.get("prefix") not in prefixes and (e.get("id") is None or e.get("id") not in ids)
            ]
    for name, data in generated.items():
        merged.setdefault(name, {}).setdefault("externals", []).extend(
            copy.deepcopy(data.get("externals", []))
        )
    return merged


def validate_packages(generated: Dict[str, Any], config_packages: Dict[str, Any]) -> int:
    """Validate the generated ``packages:`` content against the current configuration.

    The content must satisfy the ``packages.yaml`` schema, and every entry must be parsed by
    ``ExternalSpecsParser`` with all its dependencies attached. Returns the number of entries.

    ``config_packages`` must be the configuration without the implicit libc externals (see
    ``compat.config_packages``). Spack parses that plain configuration when it looks for
    compilers, so it is the strictest of the parses the generated file has to pass.
    """
    try:
        spack.config.validate({"packages": copy.deepcopy(generated)}, spack.schema.packages.schema)
    except spack.error.SpackError as e:
        raise ExternalizeError(f"the generated externals do not satisfy the packages schema: {e}") from e

    merged = merge_into_configuration(generated, config_packages)
    try:
        parser = compat.external_parser(merged)
    except spack.error.SpackError as e:
        raise ExternalizeError(
            f"Spack cannot parse the generated externals together with the current configuration: {e}\n"
            "    If two existing externals of one package have the same version, give each an 'id:'.\n"
            "    If an included file depends on a libc (glibc, musl), regenerate that file: "
            "Spack cannot resolve such a dependency."
        ) from e

    count = 0
    for name, data in generated.items():
        for entry in data.get("externals", []):
            count += 1
            parsed = parser.specs_by_external_id.get(entry["id"])
            if parsed is None:
                raise ExternalizeError(f"Spack ignored the generated external '{entry['spec']}' ({name})")
            expected = len(entry.get("dependencies", []))
            attached = len(parsed.spec.edges_to_dependencies())
            if attached != expected:
                raise ExternalizeError(
                    f"'{entry['id']}' declares {expected} dependencies but Spack attached {attached}"
                )
    return count
