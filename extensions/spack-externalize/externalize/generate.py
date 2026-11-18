# Copyright Spack Project Developers. See COPYRIGHT file for details.
#
# SPDX-License-Identifier: (Apache-2.0 OR MIT)
"""Turn the roots of an environment into ``packages.yaml`` external entries.

Every function here works on concrete specs and plain dictionaries. Nothing is written to
disk and no configuration is modified, so the module can be tested without a deployment.
"""
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

import spack.deptypes as dt
import spack.error
import spack.spec

from .compat import tty

#: Variants that only make sense for a spec Spack builds itself. ``patches`` is printed as
#: abbreviated hashes and ``dev_path`` points at a source tree, neither describes an external.
DROPPED_VARIANTS = ("patches", "dev_path")

#: Language virtual -> attribute of a compiler package holding the executable path
LANGUAGE_ATTRIBUTES = {"c": "cc", "cxx": "cxx", "fortran": "fortran"}

#: Virtual of the C library. Its provider is an implicit external, see ``dependency_items``
LIBC_VIRTUAL = "libc"

#: Accepted values for the dependency mode
DEPS_ALL, DEPS_ROOTS, DEPS_NONE = "all", "roots", "none"


class ExternalizeError(spack.error.SpackError):
    """Raised when an environment cannot be exported as externals."""


def external_id(spec: spack.spec.Spec) -> str:
    """Identifier of the external entry generated for ``spec``.

    The form is ``<name>-<version>-<compiler>-<compiler version>-<target>``; a root that has no
    compiler leaves the compiler part out. The id carries no hash, so a root that is rebuilt
    with the same version, compiler and target keeps its id. Use ``external_ids`` for a set of
    roots: it keeps the ids unique.
    """
    parts = [spec.format("{name}-{version}")]
    if spec.format("{compiler.name}") != "none":
        parts.append(spec.format("{compiler.name}-{compiler.version}"))
    parts.append(spec.format("{architecture.target}"))
    return "-".join(parts)


def external_ids(roots: Iterable[spack.spec.Spec]) -> Dict[str, str]:
    """Map the hash of each root to the id of its external entry.

    Roots that differ only in variants or dependencies would share an id. Those roots, and only
    those, get their short hash appended, with a warning.
    """
    roots = list(roots)
    ids = {root.dag_hash(): external_id(root) for root in roots}
    owners: Dict[str, List[spack.spec.Spec]] = {}
    for root in roots:
        owners.setdefault(ids[root.dag_hash()], []).append(root)

    for shared_id, sharing in sorted(owners.items()):
        if len(sharing) == 1:
            continue
        for root in sharing:
            ids[root.dag_hash()] = f"{shared_id}-{root.dag_hash(7)}"
        tty.warn(
            f"externalize: {len(sharing)} roots share the id {shared_id}; "
            "their ids carry the short hash to stay unique"
        )
    return ids


def spec_string(spec: spack.spec.Spec) -> str:
    """Spec string for the ``spec:`` field of an external entry.

    The string names the package, the exact version, every variant except the ones in
    ``DROPPED_VARIANTS``, the compiler flags and the full architecture. Dependencies are not
    part of it: they go in the ``dependencies:`` field. The namespace is left out because the
    external parser derives it from the repositories of the consumer.
    """
    # Booleans first: an unquoted value would swallow a sigil that follows it
    booleans, key_values = [], []
    for name in sorted(spec.variants):
        if name in DROPPED_VARIANTS:
            continue
        text = str(spec.variants[name])
        (booleans if text[:1] in ("+", "~") else key_values).append(text)
    parts = [spec.format("{name}{@versions}"), "".join(booleans)]
    parts.extend(" " + text for text in key_values)
    flags = spec.format("{compiler_flags}").strip()
    if flags:
        parts.append(" " + flags)
    parts.append(f" arch={spec.architecture}")
    result = "".join(parts)

    # The string is hand-assembled, so check that Spack reads it back as a description of
    # this very spec: a missing separator would otherwise be absorbed into a variant value.
    try:
        parsed = spack.spec.Spec(result)
    except spack.error.SpackError as e:
        raise ExternalizeError(f"cannot parse the generated spec '{result}': {e}") from e
    if parsed.architecture is None or not spec.satisfies(parsed):
        raise ExternalizeError(
            f"the generated spec '{result}' does not describe "
            f"{spec.format('{name}{@version}{/hash:7}')}"
        )
    return result


def parse_prefix_maps(values: Optional[Iterable[str]]) -> List[Tuple[str, str]]:
    """Parse ``OLD=NEW`` strings into (old, new) pairs, longest ``OLD`` first."""
    result = []
    for value in values or []:
        old, sep, new = value.partition("=")
        if not sep or not old or not new:
            raise ExternalizeError(f"invalid prefix map '{value}': expected OLD=NEW")
        result.append((os.path.normpath(old), os.path.normpath(new)))
    return sorted(result, key=lambda pair: len(pair[0]), reverse=True)


def map_prefix(path: str, prefix_maps: Sequence[Tuple[str, str]]) -> str:
    """Rewrite the leading directories of ``path`` with the first matching map."""
    for old, new in prefix_maps:
        if path == old:
            return new
        if path.startswith(old + os.sep):
            return new + path[len(old) :]
    return path


def select_roots(env, view, *, allow_missing: bool = False) -> List[spack.spec.Spec]:
    """Return the roots of ``env`` that can be exported from ``view``, without duplicates.

    Roots that are externals themselves are skipped, since the consumer already knows them.
    Roots that are not installed, or that the view deselects, raise unless ``allow_missing``.
    """
    selected, seen, missing = [], set(), []
    for root in env.concrete_roots():
        if root.dag_hash() in seen:
            continue
        seen.add(root.dag_hash())
        if root.external:
            tty.debug(f"externalize: skipping {root.cformat('{name}{@version}')}, it is an external")
            continue
        if not root.installed:
            missing.append((root, "not installed"))
        elif root not in view:
            missing.append((root, "not selected by the view"))
        else:
            selected.append(root)

    if missing:
        lines = [f"    {s.format('{name}{@version}{/hash:7}')}: {why}" for s, why in missing]
        if not allow_missing:
            raise ExternalizeError(
                "some roots cannot be exported (use --allow-missing to skip them):\n"
                + "\n".join(lines)
            )
        tty.warn("externalize: skipping roots that cannot be exported:\n" + "\n".join(lines))
    return selected


def projected_prefixes(
    roots: Sequence[spack.spec.Spec], view, prefix_maps: Sequence[Tuple[str, str]] = ()
) -> Dict[str, str]:
    """Map the hash of each root to its path in the view, after applying the prefix maps."""
    result: Dict[str, str] = {}
    owners: Dict[str, spack.spec.Spec] = {}
    for root in roots:
        prefix = map_prefix(os.path.normpath(view.get_projection_for_spec(root)), prefix_maps)
        if prefix in owners:
            raise ExternalizeError(
                f"{root.format('{name}{@version}{/hash:7}')} and "
                f"{owners[prefix].format('{name}{@version}{/hash:7}')} are projected to the "
                f"same view path {prefix}: make the projection distinguish them"
            )
        owners[prefix] = root
        result[root.dag_hash()] = prefix
    return result


def compiler_paths(
    spec: spack.spec.Spec, projected_prefix: str, missing: Optional[Dict[str, str]] = None
) -> Dict[str, str]:
    """Paths of the compiler executables of ``spec`` inside ``projected_prefix``.

    Returns an empty dictionary for packages that are not compilers. A language whose
    executable is missing from the installation is left out, so that a site overlay can
    supply it; its expected relative path is recorded in ``missing``, if given.
    """
    pkg = spec.package
    languages = getattr(pkg, "supported_languages", None)
    if not languages or not all(hasattr(pkg, a) for a in LANGUAGE_ATTRIBUTES.values()):
        return {}

    result = {}
    install_prefix = os.path.normpath(str(spec.prefix))
    for language in languages:
        attribute = LANGUAGE_ATTRIBUTES.get(language)
        path = getattr(pkg, attribute, None) if attribute else None
        if not path:
            continue
        path = os.path.normpath(str(path))
        if not path.startswith(install_prefix + os.sep):
            tty.warn(f"externalize: {language} compiler of {spec.name}@{spec.version} is outside its prefix: {path}")
            continue
        if not os.path.exists(path):
            if missing is not None:
                missing[language] = os.path.relpath(path, install_prefix)
            continue
        result[language] = os.path.join(projected_prefix, os.path.relpath(path, install_prefix))
    return result


def _external_entries(name: str, config_packages: Dict[str, Any]) -> Iterable[Dict[str, Any]]:
    """Yield the external entries of ``config_packages``, those under the key ``name`` first."""
    for key in [name] + sorted(k for k in config_packages if k != name):
        data = config_packages.get(key)
        if isinstance(data, dict):
            yield from data.get("externals") or []


def find_external_entry(
    dep: spack.spec.Spec, config_packages: Dict[str, Any]
) -> Optional[Dict[str, Any]]:
    """Find the configuration entry an external dependency was created from.

    Entries are matched by package name, location (prefix or modules) and version, because
    several externals of one package can share a prefix such as ``/usr``. The entries of every
    key are searched: an external can be declared under the name of a virtual it provides.
    """
    for entry in _external_entries(dep.name, config_packages):
        if dep.external_path:
            prefix = entry.get("prefix")
            if not prefix or os.path.normpath(prefix) != os.path.normpath(dep.external_path):
                continue
        elif list(entry.get("modules") or []) != list(dep.external_modules or []):
            continue
        try:
            declared = spack.spec.parse_with_version_concrete(entry["spec"])
        except spack.error.SpackError:
            continue
        if declared.name == dep.name and dep.version.satisfies(declared.versions):
            return entry
    return None


def dependency_items(
    root: spack.spec.Spec,
    exported_ids: Dict[str, str],
    config_packages: Dict[str, Any],
    mode: str = DEPS_ALL,
) -> List[Dict[str, Any]]:
    """Describe the direct dependencies of ``root`` that a consumer can resolve.

    A dependency on another exported root is referenced by the ``id`` of its generated entry.
    A dependency that is already an external is referenced by the ``id`` of its configuration
    entry, or by ``name@=version`` when that entry has no id. Other dependencies are private
    to the installation and are not described.

    The libc is never described. It is not in the packages configuration: Spack derives it
    from the compilers, after it has parsed the externals, so a reference to it cannot be
    resolved. The solver does not need the edge either, it accepts a concrete external with
    every libc of the host.
    """
    if mode == DEPS_NONE:
        return []

    edges = root.edges_to_dependencies()
    libc_hashes = {edge.spec.dag_hash() for edge in edges if LIBC_VIRTUAL in edge.virtuals}

    merged: Dict[str, Dict[str, Any]] = {}
    for edge in edges:
        dep = edge.spec
        dep_hash = dep.dag_hash()
        if dep_hash in libc_hashes:
            tty.debug(f"externalize: {root.name}: the libc {dep.name}@{dep.version} is not recorded")
            continue
        if dep_hash in exported_ids:
            reference = {"id": exported_ids[dep_hash]}
        elif dep.external and mode == DEPS_ALL:
            entry = find_external_entry(dep, config_packages)
            if entry is None:
                tty.warn(
                    f"externalize: {root.name}@{root.version} depends on the external "
                    f"{dep.name}@{dep.version}, which is not in the packages configuration; "
                    f"the dependency is not recorded"
                )
                continue
            reference = {"id": entry["id"]} if entry.get("id") else {"spec": f"{dep.name}@={dep.version}"}
        else:
            continue

        item = merged.setdefault(dep_hash, {"name": dep.name, "ref": reference, "flag": 0, "virtuals": set()})
        item["flag"] |= edge.depflag
        item["virtuals"].update(edge.virtuals)

    result = []
    for item in sorted(merged.values(), key=lambda x: (x["name"], sorted(x["ref"].items()))):
        described = dict(item["ref"])
        described["deptypes"] = list(dt.flag_to_tuple(item["flag"]))
        if item["virtuals"]:
            described["virtuals"] = ",".join(sorted(item["virtuals"]))
        result.append(described)
    return result


def external_entry(
    root: spack.spec.Spec,
    prefix: str,
    *,
    exported_ids: Dict[str, str],
    config_packages: Dict[str, Any],
    deps_mode: str = DEPS_ALL,
    missing_compilers: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Build the external entry of one root.

    ``missing_compilers`` collects the languages whose executable was not found, see
    ``compiler_paths``.
    """
    entry: Dict[str, Any] = {
        "spec": spec_string(root),
        "prefix": prefix,
        "id": exported_ids.get(root.dag_hash()) or external_id(root),
    }
    compilers = compiler_paths(root, prefix, missing_compilers)
    if compilers:
        entry["extra_attributes"] = {"compilers": compilers}
    dependencies = dependency_items(root, exported_ids, config_packages, deps_mode)
    if dependencies:
        entry["dependencies"] = dependencies
    return entry


def generate_packages(
    roots: Sequence[spack.spec.Spec],
    view,
    *,
    config_packages: Dict[str, Any],
    prefix_maps: Sequence[Tuple[str, str]] = (),
    deps_mode: str = DEPS_ALL,
    buildable: bool = False,
    overlays: Sequence[Any] = (),
) -> Dict[str, Any]:
    """Build the content of the ``packages:`` section for ``roots``.

    Packages are sorted by name and their entries by version, then prefix, so that the output
    is stable from one run to the next.
    """
    if deps_mode not in (DEPS_ALL, DEPS_ROOTS, DEPS_NONE):
        raise ExternalizeError(f"unknown dependency mode '{deps_mode}'")

    prefixes = projected_prefixes(roots, view, prefix_maps)
    exported_ids = external_ids(roots)

    by_name: Dict[str, List[Tuple[spack.spec.Spec, Dict[str, Any]]]] = {}
    for root in roots:
        prefix = prefixes[root.dag_hash()]
        missing_compilers: Dict[str, str] = {}
        entry = external_entry(
            root,
            prefix,
            exported_ids=exported_ids,
            config_packages=config_packages,
            deps_mode=deps_mode,
            missing_compilers=missing_compilers,
        )
        for overlay in overlays:
            overlay.apply(entry, root, prefix)

        # Warn about a compiler language only if no overlay supplied it either
        final_compilers = entry.get("extra_attributes", {}).get("compilers", {})
        for language, relative_path in sorted(missing_compilers.items()):
            if language not in final_compilers:
                tty.warn(
                    f"externalize: {root.name}@{root.version} has no {language} compiler at "
                    f"{relative_path}; add it with an overlay if it has another name"
                )
        by_name.setdefault(root.name, []).append((root, entry))

    packages: Dict[str, Any] = {}
    for name in sorted(by_name):
        ordered = sorted(by_name[name], key=lambda pair: (pair[0].version, pair[1]["prefix"]))
        packages[name] = {"externals": [entry for _, entry in ordered]}
        if not buildable:
            packages[name]["buildable"] = False
    return packages
