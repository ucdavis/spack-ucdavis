# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Site overlays: extra attributes that cannot be derived from an environment.

An overlay file looks like this::

    externalize:
      overlays:
      - match: gcc
        extra_attributes:
          environment:
            set:
              CUDAFLAGS: --allow-unsupported-compiler
      - match: llvm@16:19
        extra_attributes:
          compilers:
            fortran: bin/flang-new

Each overlay whose ``match`` spec is satisfied by a root is merged into the generated entry
of that root, in file order. Relative paths under ``compilers`` are resolved against the
projected prefix of the root, and ``{prefix}`` in a string under ``environment`` is replaced
by that prefix (for example ``GOROOT: '{prefix}/go'``).
"""
import copy
import os
from typing import Any, Dict, List

import spack.error
import spack.spec
import spack.util.spack_yaml as syaml

from .generate import ExternalizeError

#: Name of the overlay file looked up next to ``spack.yaml``
DEFAULT_FILENAME = "externalize.yaml"

TOP_LEVEL_KEY = "externalize"


#: Placeholder for the projected prefix of the root, in strings under ``environment``
PREFIX_PLACEHOLDER = "{prefix}"


def _substitute_prefix(data: Any, prefix: str) -> Any:
    """Return ``data`` with the prefix placeholder replaced in every string value."""
    if isinstance(data, dict):
        return {key: _substitute_prefix(value, prefix) for key, value in data.items()}
    if isinstance(data, list):
        return [_substitute_prefix(value, prefix) for value in data]
    if isinstance(data, str):
        return data.replace(PREFIX_PLACEHOLDER, prefix)
    return data


def _deep_merge(destination: Dict[str, Any], source: Dict[str, Any]) -> None:
    """Merge ``source`` into ``destination``; dictionaries merge, anything else is replaced."""
    for key, value in source.items():
        if isinstance(value, dict) and isinstance(destination.get(key), dict):
            _deep_merge(destination[key], value)
        else:
            destination[key] = copy.deepcopy(value)


class Overlay:
    """Extra attributes to add to the entries of the roots matching a spec."""

    def __init__(self, match: str, extra_attributes: Dict[str, Any]):
        self.match = match
        self.match_spec = spack.spec.Spec(match)
        self.extra_attributes = extra_attributes
        self.times_applied = 0

    def apply(self, entry: Dict[str, Any], root: spack.spec.Spec, prefix: str) -> bool:
        """Merge the attributes into ``entry`` if ``root`` matches. Returns whether it did."""
        if not root.satisfies(self.match_spec):
            return False

        attributes = entry.setdefault("extra_attributes", {})
        _deep_merge(attributes, self.extra_attributes)
        compilers = attributes.get("compilers")
        if isinstance(compilers, dict):
            for language, path in compilers.items():
                if isinstance(path, str) and not os.path.isabs(path):
                    compilers[language] = os.path.join(prefix, path)
        if "environment" in self.extra_attributes:
            attributes["environment"] = _substitute_prefix(attributes["environment"], prefix)
        self.times_applied += 1
        return True


def _plain(data: Any) -> Any:
    """Convert Spack YAML containers to builtin ones, so that they dump without tags."""
    if isinstance(data, dict):
        return {str(k): _plain(v) for k, v in data.items()}
    if isinstance(data, (list, tuple)):
        return [_plain(v) for v in data]
    return data


def parse_overlays(data: Any, source: str = "<overlay>") -> List[Overlay]:
    """Validate the content of an overlay file and return its overlays."""
    if not isinstance(data, dict) or set(data) != {TOP_LEVEL_KEY}:
        raise ExternalizeError(f"{source}: expected a single top-level '{TOP_LEVEL_KEY}:' key")
    section = data[TOP_LEVEL_KEY]
    if not isinstance(section, dict) or set(section) - {"overlays"}:
        raise ExternalizeError(f"{source}: '{TOP_LEVEL_KEY}:' accepts only an 'overlays:' list")
    items = section.get("overlays")
    if items is None:
        items = []
    if not isinstance(items, list):
        raise ExternalizeError(f"{source}: 'overlays:' must be a list")

    overlays = []
    for index, item in enumerate(items):
        where = f"{source}: overlay #{index + 1}"
        if not isinstance(item, dict) or set(item) != {"match", "extra_attributes"}:
            raise ExternalizeError(f"{where} must have exactly the keys 'match' and 'extra_attributes'")
        if not isinstance(item["match"], str) or not item["match"].strip():
            raise ExternalizeError(f"{where}: 'match' must be a spec string")
        if not isinstance(item["extra_attributes"], dict) or not item["extra_attributes"]:
            raise ExternalizeError(f"{where}: 'extra_attributes' must be a non-empty mapping")
        try:
            overlays.append(Overlay(item["match"], _plain(item["extra_attributes"])))
        except Exception as e:  # spec syntax errors are not all SpackError subclasses
            raise ExternalizeError(f"{where}: cannot parse 'match: {item['match']}': {e}") from e
    return overlays


def load_overlays(path: str) -> List[Overlay]:
    """Read the overlays from a file."""
    try:
        with open(path, encoding="utf-8") as f:
            data = syaml.load(f)
    except OSError as e:
        raise ExternalizeError(f"cannot read the overlay file {path}: {e}") from e
    except syaml.SpackYAMLError as e:
        raise ExternalizeError(f"cannot parse the overlay file {path}: {e}") from e
    return parse_overlays(data, source=path)
