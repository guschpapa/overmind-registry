"""Registry YAML loader and indexer driven by registry/manifest.yaml."""

from __future__ import annotations

import copy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml


def find_repo_root(start: Path | None = None) -> Path:
    """Locate the repository root containing registry/manifest.yaml."""
    origin = (start or Path(__file__).resolve()).resolve()
    for candidate in (origin, *origin.parents):
        if (candidate / "registry" / "manifest.yaml").is_file():
            return candidate
    raise FileNotFoundError("Could not locate registry/manifest.yaml in parent directories")


def _load_yaml(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


@dataclass
class RegistryBundle:
    """In-memory indexed view of the Overmind Registry v2 YAML artifacts."""

    root: Path
    manifest: dict[str, Any]
    gems: dict[str, dict[str, Any]] = field(default_factory=dict)
    processors: dict[str, dict[str, Any]] = field(default_factory=dict)
    modifiers: dict[str, dict[str, Any]] = field(default_factory=dict)
    environments: dict[str, dict[str, Any]] = field(default_factory=dict)
    formatters: dict[str, dict[str, Any]] = field(default_factory=dict)
    profiles_v1: dict[str, dict[str, Any]] = field(default_factory=dict)
    profiles: dict[str, dict[str, Any]] = field(default_factory=dict)
    legacy_map: dict[str, str] = field(default_factory=dict)
    compatibility: dict[str, Any] = field(default_factory=dict)
    schema: dict[str, Any] = field(default_factory=dict)
    taxonomy: dict[str, Any] = field(default_factory=dict)
    resolver_spec: dict[str, Any] = field(default_factory=dict)
    integration_tests: list[dict[str, Any]] = field(default_factory=list)
    roadmap: dict[str, Any] = field(default_factory=dict)
    release_report: dict[str, Any] = field(default_factory=dict)
    test_matrices: dict[str, list[dict[str, Any]]] = field(default_factory=dict)

    def with_overlay(self, overlay: dict[str, Any] | None) -> RegistryBundle:
        """Return an isolated copy with synthetic requires overlays applied for testing."""
        if not overlay:
            return self
        clone = copy.copy(self)
        clone.modifiers = copy.deepcopy(self.modifiers)
        clone.gems = copy.deepcopy(self.gems)
        for mid, reqs in overlay.get("modifier_requires", {}).items():
            if mid in clone.modifiers:
                existing = list(clone.modifiers[mid].get("requires", []))
                clone.modifiers[mid]["requires"] = existing + list(reqs)
        for gid, reqs in overlay.get("gem_requires", {}).items():
            if gid in clone.gems:
                existing = list(clone.gems[gid].get("requires", []))
                clone.gems[gid]["requires"] = existing + list(reqs)
        return clone


def load_registry(root: Path | None = None) -> RegistryBundle:
    """Load and index all registry artifacts referenced by registry/manifest.yaml."""
    repo_root = find_repo_root(root)
    manifest = _load_yaml(repo_root / "registry" / "manifest.yaml")
    files = manifest["files"]

    gems: dict[str, dict[str, Any]] = {}
    for entry in files["gem_catalogs"]:
        data = _load_yaml(repo_root / entry["path"])
        for gem in data.get("gems", []):
            gems[gem["id"]] = gem

    processors: dict[str, dict[str, Any]] = {}
    for entry in files["processor_catalogs"]:
        data = _load_yaml(repo_root / entry["path"])
        for proc in data.get("processors", []):
            processors[proc["id"]] = proc

    mod_data = _load_yaml(repo_root / files["modifier_catalog"]["path"])
    modifiers = {mod["id"]: mod for mod in mod_data.get("modifiers", [])}

    env_data = _load_yaml(repo_root / files["environment_catalog"]["path"])
    environments = {env["id"]: env for env in env_data.get("environments", [])}

    fmt_data = _load_yaml(repo_root / files["formatter_catalog"]["path"])
    formatters = {fmt["id"]: fmt for fmt in fmt_data.get("formatters", [])}

    prof_v1_data = _load_yaml(repo_root / files["modifier_profiles"]["v1"]["path"])
    profiles_v1 = {p["id"].upper(): p for p in prof_v1_data.get("profiles", [])}

    prof_v2_data = _load_yaml(repo_root / files["modifier_profiles"]["v2"]["path"])
    profiles: dict[str, dict[str, Any]] = {}
    for prof in prof_v2_data.get("profiles", []):
        profiles[prof["id"].upper()] = prof
        if prof.get("name"):
            profiles[prof["name"].upper()] = prof

    mig_data = _load_yaml(repo_root / files["legacy_migration_map"]["path"])
    legacy_map: dict[str, str] = {}
    for section in ("gems", "processors"):
        for item in mig_data.get(section, []):
            legacy_map[item["legacy_id"].upper()] = item["target_id"]
    for ent in (*gems.values(), *processors.values(), *environments.values(), *formatters.values()):
        if ent.get("legacy_id"):
            legacy_map.setdefault(str(ent["legacy_id"]).upper(), ent["id"])
        for alias in ent.get("aliases", []):
            legacy_map.setdefault(str(alias).upper(), ent["id"])

    compatibility = _load_yaml(repo_root / files["compatibility_rules"]["path"])
    schema = _load_yaml(repo_root / files["metadata"]["schema"])
    taxonomy = _load_yaml(repo_root / files["metadata"]["taxonomy"])
    resolver_spec = _load_yaml(repo_root / files["resolver_spec"]["path"])
    it_data = _load_yaml(repo_root / files["integration_tests"]["path"])
    roadmap = _load_yaml(repo_root / files["metadata"]["roadmap"])
    release_report = _load_yaml(repo_root / files["metadata"]["release_report"])

    test_matrices: dict[str, list[dict[str, Any]]] = {}
    for kind, paths in files.get("test_matrices", {}).items():
        items: list[dict[str, Any]] = []
        for rel in paths:
            items.extend(_load_yaml(repo_root / rel).get("tests", []))
        test_matrices[kind] = items

    return RegistryBundle(
        root=repo_root,
        manifest=manifest,
        gems=gems,
        processors=processors,
        modifiers=modifiers,
        environments=environments,
        formatters=formatters,
        profiles_v1=profiles_v1,
        profiles=profiles,
        legacy_map=legacy_map,
        compatibility=compatibility,
        schema=schema,
        taxonomy=taxonomy,
        resolver_spec=resolver_spec,
        integration_tests=it_data.get("tests", []),
        roadmap=roadmap,
        release_report=release_report,
        test_matrices=test_matrices,
    )
