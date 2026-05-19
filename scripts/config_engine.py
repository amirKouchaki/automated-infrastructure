#!/usr/bin/env python3
"""Shared config loading, validation, and normalization for homelab automation."""

from __future__ import annotations

import ipaddress
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from config_transforms import transform_config
from env_loader import load_env_file, merged_env, render_env_templates
from simple_yaml import YamlParseError, safe_load

REQUIRED_VLANS = [
    "k8s",
    "dmz",
    "infra",
    "media",
    "storage",
    "internal-ingress",
]

REQUIRED_CONFIG_FILES = [
    "app.yaml",
    "kubespray-config.yml",
    "proxy-access.yml",
    "defaults.yaml",
    "proxmox.yaml",
    "networking.yaml",
    "routeros.yaml",
    "vmid.yaml",
    "vms.yaml",
]

GITLAB_VISIBILITY_LEVELS = {"private", "internal", "public"}


@dataclass
class ValidationIssues:
    missing_fields: List[str] = field(default_factory=list)
    duplicate_vmids: List[int] = field(default_factory=list)
    duplicate_ips: List[str] = field(default_factory=list)
    missing_env_vars: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)

    def has_issues(self) -> bool:
        return any(
            [
                self.missing_fields,
                self.duplicate_vmids,
                self.duplicate_ips,
                self.missing_env_vars,
                self.errors,
            ]
        )


class ConfigValidationError(Exception):
    def __init__(self, issues: ValidationIssues):
        self.issues = issues
        super().__init__(self.format_message())

    def format_message(self) -> str:
        lines: List[str] = ["Configuration validation failed."]

        if self.issues.missing_fields:
            lines.append("Missing fields:")
            for field_name in sorted(set(self.issues.missing_fields)):
                lines.append(f"  - {field_name}")

        if self.issues.duplicate_vmids:
            lines.append("Duplicate VMIDs:")
            for vmid in sorted(set(self.issues.duplicate_vmids)):
                lines.append(f"  - {vmid}")

        if self.issues.duplicate_ips:
            lines.append("Duplicate IPs:")
            for ip in sorted(set(self.issues.duplicate_ips)):
                lines.append(f"  - {ip}")

        if self.issues.missing_env_vars:
            lines.append("Missing environment variables:")
            for name in sorted(set(self.issues.missing_env_vars)):
                lines.append(f"  - {name}")

        if self.issues.errors:
            lines.append("Validation errors:")
            for err in self.issues.errors:
                lines.append(f"  - {err}")

        return "\n".join(lines)


def _deep_merge(base: Dict[str, Any], extra: Dict[str, Any]) -> Dict[str, Any]:
    out = dict(base)
    for key, value in extra.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _load_yaml_text(path: Path, env_values: Dict[str, str]) -> Dict[str, Any]:
    try:
        rendered = render_env_templates(path.read_text(), env_values)
        content = safe_load(rendered)
    except YamlParseError as err:
        raise ValueError(f"YAML parse error in {path}: {err}") from err

    if content is None:
        return {}
    if not isinstance(content, dict):
        raise ValueError(f"Top-level YAML content must be mapping/object in {path}")
    return content


def load_config_bundle(
    repo_root: Path,
    config_dir: str = "config",
    env_file: str = ".env",
) -> Tuple[Dict[str, Any], Dict[str, str]]:
    config_root = repo_root / config_dir
    if not config_root.exists():
        raise FileNotFoundError(f"Configuration directory not found: {config_root}")

    dotenv_path = repo_root / env_file
    file_env_values = load_env_file(dotenv_path)
    env_values = merged_env(file_env_values)

    merged: Dict[str, Any] = {}
    missing_files: List[str] = []
    for filename in REQUIRED_CONFIG_FILES:
        path = config_root / filename
        if not path.exists():
            missing_files.append(f"{config_dir}/{filename}")
            continue
        merged = _deep_merge(merged, _load_yaml_text(path, env_values))

    if missing_files:
        raise FileNotFoundError(
            "Required config files are missing:\n" + "\n".join([f"  - {p}" for p in missing_files])
        )

    return transform_config(merged), env_values


def _get(dct: Dict[str, Any], path: List[str], issues: ValidationIssues) -> Any:
    current: Any = dct
    for key in path:
        if not isinstance(current, dict) or key not in current:
            issues.missing_fields.append(".".join(path))
            return None
        current = current[key]
    return current


def _ensure_int(value: Any, field_name: str, issues: ValidationIssues) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int):
        issues.errors.append(f"{field_name} must be integer")
        return None
    return value


def _ensure_non_empty_string(value: Any, field_name: str, issues: ValidationIssues) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str) or not value.strip():
        issues.errors.append(f"{field_name} must be a non-empty string")
        return None
    return value


def _ensure_optional_non_empty_string(
    value: Any, field_name: str, issues: ValidationIssues
) -> str | None:
    if value is None:
        return None
    if not isinstance(value, str):
        issues.errors.append(f"{field_name} must be a string when provided")
        return None
    value = value.strip()
    if value == "":
        return None
    return value


def _ensure_bool(value: Any, field_name: str, issues: ValidationIssues) -> bool | None:
    if value is None:
        return None
    if not isinstance(value, bool):
        issues.errors.append(f"{field_name} must be boolean")
        return None
    return value


def _ensure_string_list(value: Any, field_name: str, issues: ValidationIssues) -> List[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        issues.errors.append(f"{field_name} must be a list")
        return []

    out: List[str] = []
    for idx, item in enumerate(value):
        if not isinstance(item, str) or not item.strip():
            issues.errors.append(f"{field_name}[{idx}] must be a non-empty string")
            continue
        out.append(item)
    return out


def _ensure_string_list_or_csv(value: Any, field_name: str, issues: ValidationIssues) -> List[str]:
    if isinstance(value, str):
        parts = [item.strip() for item in value.split(",") if item.strip()]
        if not parts:
            issues.errors.append(f"{field_name} must be a non-empty comma-separated string or list")
            return []
        return parts
    return _ensure_string_list(value, field_name, issues)


def _ensure_int_list(value: Any, field_name: str, issues: ValidationIssues) -> List[int]:
    if value is None:
        return []
    if not isinstance(value, list):
        issues.errors.append(f"{field_name} must be a list")
        return []

    out: List[int] = []
    for idx, item in enumerate(value):
        if isinstance(item, bool) or not isinstance(item, int):
            issues.errors.append(f"{field_name}[{idx}] must be an integer")
            continue
        out.append(item)
    return out


def _load_ip_ranges_file(path_value: str, field_name: str, issues: ValidationIssues) -> Tuple[str, List[str]]:
    repo_root = Path(__file__).resolve().parents[1]
    raw_path = Path(path_value).expanduser()
    if raw_path.is_absolute():
        issues.errors.append(
            f"{field_name} must be repository-relative; absolute paths are not allowed"
        )
        return str(raw_path), []

    path = (repo_root / raw_path).resolve()
    try:
        path.relative_to(repo_root)
    except ValueError:
        issues.errors.append(
            f"{field_name} must stay inside repository root; got: {raw_path}"
        )
        return str(raw_path), []

    if not path.exists():
        issues.errors.append(f"{field_name} not found: {path}")
        return str(path), []

    cidrs: List[str] = []
    seen: Set[str] = set()
    for line_number, line in enumerate(path.read_text().splitlines(), start=1):
        entry = line.strip()
        if not entry or entry.startswith("#"):
            continue
        try:
            if "/" in entry:
                normalized = str(ipaddress.ip_network(entry, strict=False))
            else:
                normalized = str(ipaddress.ip_address(entry))
        except ValueError:
            issues.errors.append(f"{field_name} invalid entry at line {line_number}: {entry}")
            continue
        if normalized in seen:
            continue
        seen.add(normalized)
        cidrs.append(normalized)

    if not cidrs:
        issues.errors.append(f"{field_name} must contain at least one IPv4 range or address")

    return str(path), cidrs


def _resolve_repo_relative_path(
    path_value: str,
    field_name: str,
    issues: ValidationIssues,
    *,
    must_exist: bool,
) -> Tuple[str, str]:
    repo_root = Path(__file__).resolve().parents[1]
    raw_path = Path(path_value).expanduser()
    if raw_path.is_absolute():
        issues.errors.append(
            f"{field_name} must be repository-relative; absolute paths are not allowed"
        )
        return str(raw_path), str(raw_path)

    path = (repo_root / raw_path).resolve()
    try:
        relative = str(path.relative_to(repo_root))
    except ValueError:
        issues.errors.append(
            f"{field_name} must stay inside repository root; got: {raw_path}"
        )
        return str(raw_path), str(raw_path)

    if must_exist and not path.exists():
        issues.errors.append(f"{field_name} not found: {path}")

    return relative, str(path)


def _slug_group_name(raw: str) -> str:
    return raw.replace("-", "_")


def _slug_proxmox_tag(raw: str) -> str:
    tag = re.sub(r"[^a-z0-9_.+-]", "_", raw.strip().lower())
    tag = re.sub(r"_+", "_", tag).strip("_.+-")
    return tag


def _is_kebab_name(value: str) -> bool:
    return bool(re.match(r"^[a-z0-9]+(?:-[a-z0-9]+)*$", value))


def _is_yaml_filename(value: str) -> bool:
    return value.lower().endswith((".yml", ".yaml"))


def _ensure_repo_relative_path(
    value: Any,
    field_name: str,
    issues: ValidationIssues,
) -> str | None:
    path_value = _ensure_non_empty_string(value, field_name, issues)
    if path_value is None:
        return None
    path_obj = Path(path_value)
    if path_obj.is_absolute():
        issues.errors.append(f"{field_name} must be repository-relative")
        return None
    if ".." in path_obj.parts:
        issues.errors.append(f"{field_name} must not escape repository root")
        return None
    return path_value


def _parse_fqdn(
    value: str,
    field_name: str,
    issues: ValidationIssues,
) -> Tuple[str, str, str] | None:
    fqdn = value.strip().lower().rstrip(".")
    labels = fqdn.split(".")
    if len(labels) < 2:
        issues.errors.append(f"{field_name} must be a valid FQDN")
        return None

    for label in labels:
        if len(label) == 0 or len(label) > 63:
            issues.errors.append(f"{field_name} has invalid label length: {label}")
            return None
        if label[0] == "-" or label[-1] == "-":
            issues.errors.append(f"{field_name} has invalid label: {label}")
            return None
        if not re.match(r"^[a-z0-9-]+$", label):
            issues.errors.append(f"{field_name} has invalid label: {label}")
            return None

    host = labels[0]
    zone = ".".join(labels[1:])
    return fqdn, host, zone


def _parse_zone_name(
    value: str,
    field_name: str,
    issues: ValidationIssues,
) -> str | None:
    zone = value.strip().lower().rstrip(".")
    labels = zone.split(".")
    if len(labels) < 2:
        issues.errors.append(f"{field_name} must be a valid DNS zone name")
        return None

    for label in labels:
        if len(label) == 0 or len(label) > 63:
            issues.errors.append(f"{field_name} has invalid label length: {label}")
            return None
        if label[0] == "-" or label[-1] == "-":
            issues.errors.append(f"{field_name} has invalid label: {label}")
            return None
        if not re.match(r"^[a-z0-9-]+$", label):
            issues.errors.append(f"{field_name} has invalid label: {label}")
            return None
    return zone


def validate_and_normalize(config: Dict[str, Any], env_values: Dict[str, str]) -> Dict[str, Any]:
    issues = ValidationIssues()
    repo_root = Path(__file__).resolve().parents[1]

    required_top = [
        "app_name",
        "dns",
        "proxy_access",
        "kubespray_config",
        "runtime",
        "nexus",
        "gitlab",
        "kubespray",
        "proxmox",
        "defaults",
        "networking",
        "routeros",
        "vmid",
        "vms",
    ]
    for key in required_top:
        if key not in config:
            issues.missing_fields.append(key)

    app_name_raw = _ensure_non_empty_string(config.get("app_name"), "app_name", issues)
    app_name = None
    if app_name_raw is not None:
        app_name = _slug_proxmox_tag(app_name_raw)
        if not app_name:
            issues.errors.append("app_name must contain at least one tag-compatible character")

    dns_cfg = _get(config, ["dns"], issues) or {}
    dns_zones_raw = _ensure_string_list_or_csv(
        _get(config, ["dns", "zones"], issues),
        "dns.zones",
        issues,
    )
    dns_zones: List[str] = []
    seen_dns_zones: Set[str] = set()
    for idx, zone_raw in enumerate(dns_zones_raw):
        zone = _parse_zone_name(zone_raw, f"dns.zones[{idx}]", issues)
        if zone is None:
            continue
        if zone in seen_dns_zones:
            issues.errors.append(f"dns.zones[{idx}] duplicates {zone}")
            continue
        seen_dns_zones.add(zone)
        dns_zones.append(zone)
    if not dns_zones:
        issues.errors.append("dns.zones must include at least one zone")

    proxy_access_cfg = _get(config, ["proxy_access"], issues) or {}
    if not isinstance(proxy_access_cfg, dict):
        issues.errors.append("proxy_access must be an object")
        proxy_access_cfg = {}
    else:
        _get(config, ["proxy_access", "defaults"], issues)
        _get(config, ["proxy_access", "profiles"], issues)
        _get(config, ["proxy_access", "bindings"], issues)
        _get(config, ["proxy_access", "defaults", "internal_profile"], issues)
        _get(config, ["proxy_access", "defaults", "dmz_profile"], issues)

    runtime = _get(config, ["runtime"], issues) or {}
    required_env = _ensure_string_list(runtime.get("required_env"), "runtime.required_env", issues)
    for env_name in required_env:
        if env_name not in env_values or str(env_values.get(env_name, "")).strip() == "":
            issues.missing_env_vars.append(env_name)

    apt_proxy_cfg = _get(config, ["nexus", "apt_proxy"], issues) or {}
    if not isinstance(apt_proxy_cfg, dict):
        issues.errors.append("nexus.apt_proxy must be an object")
        apt_proxy_cfg = {}
    apt_proxy_repository_name = _ensure_non_empty_string(
        apt_proxy_cfg.get("repository_name"),
        "nexus.apt_proxy.repository_name",
        issues,
    )
    if apt_proxy_repository_name and not _is_kebab_name(apt_proxy_repository_name):
        issues.errors.append(
            "nexus.apt_proxy.repository_name must be kebab-case (lowercase letters, numbers, hyphens)"
        )
    apt_proxy_remote_url = _ensure_non_empty_string(
        apt_proxy_cfg.get("remote_url"),
        "nexus.apt_proxy.remote_url",
        issues,
    )
    if apt_proxy_remote_url and not re.match(r"^https?://", apt_proxy_remote_url):
        issues.errors.append("nexus.apt_proxy.remote_url must start with http:// or https://")
    apt_distribution = _ensure_non_empty_string(
        apt_proxy_cfg.get("distribution"),
        "nexus.apt_proxy.distribution",
        issues,
    )

    pip_proxy_cfg = _get(config, ["nexus", "pip_proxy"], issues) or {}
    if not isinstance(pip_proxy_cfg, dict):
        issues.errors.append("nexus.pip_proxy must be an object")
        pip_proxy_cfg = {}
    pip_proxy_repository_name = _ensure_non_empty_string(
        pip_proxy_cfg.get("repository_name"),
        "nexus.pip_proxy.repository_name",
        issues,
    )
    if pip_proxy_repository_name and not _is_kebab_name(pip_proxy_repository_name):
        issues.errors.append(
            "nexus.pip_proxy.repository_name must be kebab-case (lowercase letters, numbers, hyphens)"
        )
    pip_proxy_remote_url = _ensure_non_empty_string(
        pip_proxy_cfg.get("remote_url"),
        "nexus.pip_proxy.remote_url",
        issues,
    )
    if pip_proxy_remote_url and not re.match(r"^https?://", pip_proxy_remote_url):
        issues.errors.append("nexus.pip_proxy.remote_url must start with http:// or https://")

    docker_proxies_raw = _get(config, ["nexus", "docker_proxies"], issues)
    if not isinstance(docker_proxies_raw, list):
        issues.errors.append("nexus.docker_proxies must be a list")
        docker_proxies_raw = []

    normalized_docker_proxies: List[Dict[str, Any]] = []
    seen_proxy_names: Set[str] = set()
    seen_proxy_ports: Set[int] = set()
    for proxy_index, proxy_obj in enumerate(docker_proxies_raw):
        proxy_path = f"nexus.docker_proxies[{proxy_index}]"
        if not isinstance(proxy_obj, dict):
            issues.errors.append(f"{proxy_path} must be an object")
            continue

        proxy_name = _ensure_non_empty_string(proxy_obj.get("name"), f"{proxy_path}.name", issues)
        proxy_http_port = _ensure_int(proxy_obj.get("http_port"), f"{proxy_path}.http_port", issues)
        proxy_index_type = _ensure_non_empty_string(
            proxy_obj.get("index_type"), f"{proxy_path}.index_type", issues
        )
        proxy_remote_url = _ensure_non_empty_string(
            proxy_obj.get("remote_url"), f"{proxy_path}.remote_url", issues
        )

        if proxy_http_port is not None and not (1 <= proxy_http_port <= 65535):
            issues.errors.append(f"{proxy_path}.http_port must be in range 1..65535")
            proxy_http_port = None

        if proxy_remote_url and not re.match(r"^https?://", proxy_remote_url):
            issues.errors.append(f"{proxy_path}.remote_url must start with http:// or https://")

        if proxy_name:
            if not _is_kebab_name(proxy_name):
                issues.errors.append(
                    f"{proxy_path}.name must be kebab-case (lowercase letters, numbers, hyphens)"
                )
            if proxy_name in seen_proxy_names:
                issues.errors.append(f"{proxy_path}.name duplicates {proxy_name}")
            seen_proxy_names.add(proxy_name)

        if proxy_http_port is not None:
            if proxy_http_port in seen_proxy_ports:
                issues.errors.append(f"{proxy_path}.http_port duplicates {proxy_http_port}")
            seen_proxy_ports.add(proxy_http_port)

        if (
            proxy_name is not None
            and proxy_http_port is not None
            and proxy_index_type is not None
            and proxy_remote_url is not None
        ):
            normalized_docker_proxies.append(
                {
                    "name": proxy_name,
                    "http_port": proxy_http_port,
                    "index_type": proxy_index_type,
                    "remote_url": proxy_remote_url,
                }
            )

    if not normalized_docker_proxies:
        issues.errors.append("nexus.docker_proxies must include at least one proxy")

    helm_proxies_raw = _get(config, ["nexus", "helm_proxies"], issues)
    if not isinstance(helm_proxies_raw, list):
        issues.errors.append("nexus.helm_proxies must be a list")
        helm_proxies_raw = []

    normalized_helm_proxies: List[Dict[str, Any]] = []
    seen_helm_proxy_names: Set[str] = set()
    seen_helm_repository_names: Set[str] = set()
    for proxy_index, proxy_obj in enumerate(helm_proxies_raw):
        proxy_path = f"nexus.helm_proxies[{proxy_index}]"
        if not isinstance(proxy_obj, dict):
            issues.errors.append(f"{proxy_path} must be an object")
            continue

        proxy_name = _ensure_non_empty_string(proxy_obj.get("name"), f"{proxy_path}.name", issues)
        proxy_remote_url = _ensure_non_empty_string(
            proxy_obj.get("remote_url"), f"{proxy_path}.remote_url", issues
        )
        repository_name_raw = proxy_obj.get("repository_name")
        repository_name = (
            _ensure_non_empty_string(repository_name_raw, f"{proxy_path}.repository_name", issues)
            if repository_name_raw is not None
            else None
        )

        if proxy_name:
            if not _is_kebab_name(proxy_name):
                issues.errors.append(
                    f"{proxy_path}.name must be kebab-case (lowercase letters, numbers, hyphens)"
                )
            if proxy_name in seen_helm_proxy_names:
                issues.errors.append(f"{proxy_path}.name duplicates {proxy_name}")
            seen_helm_proxy_names.add(proxy_name)
            if repository_name is None:
                repository_name = f"helm-proxy-{proxy_name}"

        if proxy_remote_url and not re.match(r"^https?://", proxy_remote_url):
            issues.errors.append(f"{proxy_path}.remote_url must start with http:// or https://")

        if repository_name:
            if not _is_kebab_name(repository_name):
                issues.errors.append(
                    f"{proxy_path}.repository_name must be kebab-case (lowercase letters, numbers, hyphens)"
                )
            if repository_name in seen_helm_repository_names:
                issues.errors.append(f"{proxy_path}.repository_name duplicates {repository_name}")
            seen_helm_repository_names.add(repository_name)

        if proxy_name is not None and proxy_remote_url is not None and repository_name is not None:
            normalized_helm_proxies.append(
                {
                    "name": proxy_name,
                    "repository_name": repository_name,
                    "remote_url": proxy_remote_url,
                }
            )

    raw_hosted_repositories_raw = _get(config, ["nexus", "raw_hosted_repositories"], issues)
    raw_hosted_repositories_list = _ensure_string_list(
        raw_hosted_repositories_raw,
        "nexus.raw_hosted_repositories",
        issues,
    )
    normalized_raw_hosted_repositories: List[str] = []
    seen_raw_hosted_repositories: Set[str] = set()
    for repo_index, repo_name in enumerate(raw_hosted_repositories_list):
        field_name = f"nexus.raw_hosted_repositories[{repo_index}]"
        if not _is_kebab_name(repo_name):
            issues.errors.append(
                f"{field_name} must be kebab-case (lowercase letters, numbers, hyphens)"
            )
            continue
        if repo_name in seen_raw_hosted_repositories:
            issues.errors.append(f"{field_name} duplicates {repo_name}")
            continue
        seen_raw_hosted_repositories.add(repo_name)
        normalized_raw_hosted_repositories.append(repo_name)
    if not normalized_raw_hosted_repositories:
        issues.errors.append("nexus.raw_hosted_repositories must include at least one repository")

    gitlab_cfg = _get(config, ["gitlab"], issues) or {}
    if not isinstance(gitlab_cfg, dict):
        issues.errors.append("gitlab must be an object")
        gitlab_cfg = {}
    gitlab_gitops_cfg = _get(config, ["gitlab", "gitops"], issues) or {}
    if not isinstance(gitlab_gitops_cfg, dict):
        issues.errors.append("gitlab.gitops must be an object")
        gitlab_gitops_cfg = {}
    gitlab_managed_groups_raw = _get(config, ["gitlab", "managed_groups"], issues) or []
    if not isinstance(gitlab_managed_groups_raw, list):
        issues.errors.append("gitlab.managed_groups must be a non-empty list")
        gitlab_managed_groups_raw = []
    gitlab_terraform_cfg = _get(config, ["gitlab", "terraform"], issues) or {}
    if not isinstance(gitlab_terraform_cfg, dict):
        issues.errors.append("gitlab.terraform must be an object")
        gitlab_terraform_cfg = {}

    normalized_gitlab_managed_groups: List[Dict[str, str | None]] = []
    seen_gitlab_group_ids: Set[str] = set()
    for group_index, group_raw in enumerate(gitlab_managed_groups_raw):
        group_path = f"gitlab.managed_groups[{group_index}]"
        if not isinstance(group_raw, dict):
            issues.errors.append(f"{group_path} must be an object")
            continue

        group_id = _ensure_non_empty_string(group_raw.get("id"), f"{group_path}.id", issues)
        group_name = _ensure_non_empty_string(group_raw.get("name"), f"{group_path}.name", issues)
        group_slug = _ensure_non_empty_string(group_raw.get("path"), f"{group_path}.path", issues)
        group_parent_id = _ensure_optional_non_empty_string(
            group_raw.get("parent_id"),
            f"{group_path}.parent_id",
            issues,
        )
        group_visibility = _ensure_optional_non_empty_string(
            group_raw.get("visibility"),
            f"{group_path}.visibility",
            issues,
        ) or "private"

        if group_id:
            if not _is_kebab_name(group_id):
                issues.errors.append(f"{group_path}.id must be kebab-case")
            if group_id in seen_gitlab_group_ids:
                issues.errors.append(f"{group_path}.id duplicates {group_id}")
            seen_gitlab_group_ids.add(group_id)
        if group_slug and not _is_kebab_name(group_slug):
            issues.errors.append(f"{group_path}.path must be kebab-case")
        if group_parent_id and not _is_kebab_name(group_parent_id):
            issues.errors.append(f"{group_path}.parent_id must be kebab-case")
        if group_visibility not in GITLAB_VISIBILITY_LEVELS:
            issues.errors.append(
                f"{group_path}.visibility must be one of: {', '.join(sorted(GITLAB_VISIBILITY_LEVELS))}"
            )

        if group_id and group_name and group_slug:
            normalized_gitlab_managed_groups.append(
                {
                    "id": group_id,
                    "name": group_name,
                    "path": group_slug,
                    "parent_id": group_parent_id,
                    "visibility_level": group_visibility,
                }
            )

    if not normalized_gitlab_managed_groups:
        issues.errors.append("gitlab.managed_groups must include at least one group")

    known_gitlab_group_ids = {
        group["id"]
        for group in normalized_gitlab_managed_groups
        if isinstance(group.get("id"), str)
    }
    for group in normalized_gitlab_managed_groups:
        parent_id = group.get("parent_id")
        if parent_id and parent_id not in known_gitlab_group_ids:
            issues.errors.append(
                f"gitlab.managed_groups[{group['id']}].parent_id references unknown group id {parent_id}"
            )

    gitlab_gitops_username = _ensure_non_empty_string(
        gitlab_gitops_cfg.get("username"),
        "gitlab.gitops.username",
        issues,
    )
    if gitlab_gitops_username and not re.match(r"^[A-Za-z0-9_.-]+$", gitlab_gitops_username):
        issues.errors.append(
            "gitlab.gitops.username may contain only letters, numbers, underscores, dots, and hyphens"
        )
    if gitlab_gitops_username:
        root_group_path_collisions = [
            group["id"]
            for group in normalized_gitlab_managed_groups
            if not group.get("parent_id")
            and isinstance(group.get("path"), str)
            and group["path"].lower() == gitlab_gitops_username.lower()
        ]
        if root_group_path_collisions:
            issues.errors.append(
                "top-level gitlab.managed_groups paths must not match gitlab.gitops.username "
                f"because GitLab group paths share the same namespace as users; collisions: {', '.join(root_group_path_collisions)}"
            )
    gitlab_gitops_password = _ensure_non_empty_string(
        gitlab_gitops_cfg.get("password"),
        "gitlab.gitops.password",
        issues,
    )
    gitlab_gitops_email = _ensure_non_empty_string(
        gitlab_gitops_cfg.get("email"),
        "gitlab.gitops.email",
        issues,
    )
    if gitlab_gitops_email and "@" not in gitlab_gitops_email:
        issues.errors.append("gitlab.gitops.email must look like an email address")
    gitlab_gitops_name = _ensure_non_empty_string(
        gitlab_gitops_cfg.get("name"),
        "gitlab.gitops.name",
        issues,
    )
    gitlab_gitops_source_path = _ensure_repo_relative_path(
        gitlab_gitops_cfg.get("source_path"),
        "gitlab.gitops.source_path",
        issues,
    )
    gitlab_gitops_project_group_id = _ensure_non_empty_string(
        gitlab_gitops_cfg.get("project_group_id"),
        "gitlab.gitops.project_group_id",
        issues,
    )
    if gitlab_gitops_project_group_id:
        if not _is_kebab_name(gitlab_gitops_project_group_id):
            issues.errors.append("gitlab.gitops.project_group_id must be kebab-case")
        elif gitlab_gitops_project_group_id not in known_gitlab_group_ids:
            issues.errors.append(
                f"gitlab.gitops.project_group_id references unknown group id {gitlab_gitops_project_group_id}"
            )
    gitlab_gitops_project_visibility = _ensure_optional_non_empty_string(
        gitlab_gitops_cfg.get("project_visibility"),
        "gitlab.gitops.project_visibility",
        issues,
    ) or "private"
    if gitlab_gitops_project_visibility not in GITLAB_VISIBILITY_LEVELS:
        issues.errors.append(
            f"gitlab.gitops.project_visibility must be one of: {', '.join(sorted(GITLAB_VISIBILITY_LEVELS))}"
        )
    gitlab_gitops_bootstrap_cfg = gitlab_gitops_cfg.get("bootstrap") or {}
    if not isinstance(gitlab_gitops_bootstrap_cfg, dict):
        issues.errors.append("gitlab.gitops.bootstrap must be an object")
        gitlab_gitops_bootstrap_cfg = {}
    gitlab_gitops_bootstrap_revision = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("revision"),
        "gitlab.gitops.bootstrap.revision",
        issues,
    )
    gitlab_gitops_bootstrap_argocd_project_name = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("argocd_project_name"),
        "gitlab.gitops.bootstrap.argocd_project_name",
        issues,
    )
    if gitlab_gitops_bootstrap_argocd_project_name and not _is_kebab_name(
        gitlab_gitops_bootstrap_argocd_project_name
    ):
        issues.errors.append("gitlab.gitops.bootstrap.argocd_project_name must be kebab-case")
    gitlab_gitops_bootstrap_argocd_chart_path = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("argocd_chart_path"),
        "gitlab.gitops.bootstrap.argocd_chart_path",
        issues,
    )
    if gitlab_gitops_bootstrap_argocd_chart_path:
        argocd_chart_path_obj = Path(gitlab_gitops_bootstrap_argocd_chart_path)
        if argocd_chart_path_obj.is_absolute() or ".." in argocd_chart_path_obj.parts:
            issues.errors.append("gitlab.gitops.bootstrap.argocd_chart_path must be a safe relative path")
    gitlab_gitops_bootstrap_argocd_application_manifest_path = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("argocd_application_manifest_path"),
        "gitlab.gitops.bootstrap.argocd_application_manifest_path",
        issues,
    )
    if gitlab_gitops_bootstrap_argocd_application_manifest_path:
        argocd_application_manifest_path_obj = Path(
            gitlab_gitops_bootstrap_argocd_application_manifest_path
        )
        if (
            argocd_application_manifest_path_obj.is_absolute()
            or ".." in argocd_application_manifest_path_obj.parts
        ):
            issues.errors.append(
                "gitlab.gitops.bootstrap.argocd_application_manifest_path must be a safe relative path"
            )
    gitlab_gitops_bootstrap_platform_applicationset_manifest_path = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("platform_applicationset_manifest_path"),
        "gitlab.gitops.bootstrap.platform_applicationset_manifest_path",
        issues,
    )
    if gitlab_gitops_bootstrap_platform_applicationset_manifest_path:
        platform_applicationset_manifest_path_obj = Path(
            gitlab_gitops_bootstrap_platform_applicationset_manifest_path
        )
        if (
            platform_applicationset_manifest_path_obj.is_absolute()
            or ".." in platform_applicationset_manifest_path_obj.parts
        ):
            issues.errors.append(
                "gitlab.gitops.bootstrap.platform_applicationset_manifest_path must be a safe relative path"
            )
    gitlab_gitops_bootstrap_argocd_repo_creds_secret_name = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("argocd_repo_creds_secret_name"),
        "gitlab.gitops.bootstrap.argocd_repo_creds_secret_name",
        issues,
    )
    if (
        gitlab_gitops_bootstrap_argocd_repo_creds_secret_name
        and not _is_kebab_name(gitlab_gitops_bootstrap_argocd_repo_creds_secret_name)
    ):
        issues.errors.append("gitlab.gitops.bootstrap.argocd_repo_creds_secret_name must be kebab-case")
    gitlab_gitops_bootstrap_prometheus_crds_repository_url = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("prometheus_crds_repository_url"),
        "gitlab.gitops.bootstrap.prometheus_crds_repository_url",
        issues,
    )
    if (
        gitlab_gitops_bootstrap_prometheus_crds_repository_url
        and not re.match(r"^https?://", gitlab_gitops_bootstrap_prometheus_crds_repository_url)
    ):
        issues.errors.append(
            "gitlab.gitops.bootstrap.prometheus_crds_repository_url must start with http:// or https://"
        )
    gitlab_gitops_bootstrap_traefik_crds_repository_url = _ensure_non_empty_string(
        gitlab_gitops_bootstrap_cfg.get("traefik_crds_repository_url"),
        "gitlab.gitops.bootstrap.traefik_crds_repository_url",
        issues,
    )
    if (
        gitlab_gitops_bootstrap_traefik_crds_repository_url
        and not re.match(r"^https?://", gitlab_gitops_bootstrap_traefik_crds_repository_url)
    ):
        issues.errors.append(
            "gitlab.gitops.bootstrap.traefik_crds_repository_url must start with http:// or https://"
        )
    gitlab_gitops_deploy_token_cfg = gitlab_gitops_cfg.get("deploy_token") or {}
    if not isinstance(gitlab_gitops_deploy_token_cfg, dict):
        issues.errors.append("gitlab.gitops.deploy_token must be an object")
        gitlab_gitops_deploy_token_cfg = {}
    gitlab_gitops_deploy_token_name = _ensure_non_empty_string(
        gitlab_gitops_deploy_token_cfg.get("name"),
        "gitlab.gitops.deploy_token.name",
        issues,
    )
    gitlab_gitops_deploy_token_username = _ensure_non_empty_string(
        gitlab_gitops_deploy_token_cfg.get("username"),
        "gitlab.gitops.deploy_token.username",
        issues,
    )
    if gitlab_gitops_deploy_token_username and not re.match(
        r"^[A-Za-z0-9_.-]+$",
        gitlab_gitops_deploy_token_username,
    ):
        issues.errors.append(
            "gitlab.gitops.deploy_token.username may contain only letters, numbers, underscores, dots, and hyphens"
        )
    gitlab_gitops_deploy_token_scopes = _ensure_string_list(
        gitlab_gitops_deploy_token_cfg.get("scopes"),
        "gitlab.gitops.deploy_token.scopes",
        issues,
    )
    if "read_repository" not in gitlab_gitops_deploy_token_scopes:
        issues.errors.append("gitlab.gitops.deploy_token.scopes must include read_repository")

    gitlab_gitops_projects = _ensure_string_list(
        _get(config, ["gitlab", "gitops", "projects"], issues),
        "gitlab.gitops.projects",
        issues,
    )
    normalized_gitops_projects: List[str] = []
    seen_gitops_projects: Set[str] = set()
    for project_index, project_name in enumerate(gitlab_gitops_projects):
        if not _is_kebab_name(project_name):
            issues.errors.append(f"gitlab.gitops.projects[{project_index}] must be kebab-case")
            continue
        if project_name in seen_gitops_projects:
            issues.errors.append(
                f"gitlab.gitops.projects[{project_index}] duplicates {project_name}"
            )
            continue
        seen_gitops_projects.add(project_name)
        normalized_gitops_projects.append(project_name)

    if gitlab_gitops_source_path:
        gitops_source_abs = (repo_root / gitlab_gitops_source_path).resolve()
        try:
            gitops_source_abs.relative_to(repo_root)
        except ValueError:
            issues.errors.append("gitlab.gitops.source_path must stay inside repository root")
        else:
            if not gitops_source_abs.exists():
                issues.errors.append(f"gitlab.gitops.source_path not found: {gitops_source_abs}")
            elif not gitops_source_abs.is_dir():
                issues.errors.append(f"gitlab.gitops.source_path must be a directory: {gitops_source_abs}")
            else:
                for project_name in normalized_gitops_projects:
                    project_path = gitops_source_abs / project_name
                    if not project_path.exists():
                        issues.errors.append(
                            f"gitlab.gitops.projects includes {project_name}, but {project_path} does not exist"
                        )
                    elif not project_path.is_dir():
                        issues.errors.append(
                            f"gitlab.gitops.projects includes {project_name}, but {project_path} is not a directory"
                        )
                if gitlab_gitops_bootstrap_argocd_project_name:
                    if gitlab_gitops_bootstrap_argocd_project_name not in normalized_gitops_projects:
                        issues.errors.append(
                            "gitlab.gitops.bootstrap.argocd_project_name must be listed in gitlab.gitops.projects"
                        )
                    else:
                        argocd_project_path = gitops_source_abs / gitlab_gitops_bootstrap_argocd_project_name
                        if gitlab_gitops_bootstrap_argocd_chart_path:
                            argocd_chart_path = (
                                argocd_project_path / gitlab_gitops_bootstrap_argocd_chart_path
                            )
                            if not argocd_chart_path.exists():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.argocd_chart_path not found: "
                                    f"{argocd_chart_path}"
                                )
                            elif not argocd_chart_path.is_dir():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.argocd_chart_path must be a directory: "
                                    f"{argocd_chart_path}"
                                )
                        if gitlab_gitops_bootstrap_argocd_application_manifest_path:
                            argocd_application_manifest_path = (
                                argocd_project_path
                                / gitlab_gitops_bootstrap_argocd_application_manifest_path
                            )
                            if not argocd_application_manifest_path.exists():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.argocd_application_manifest_path not found: "
                                    f"{argocd_application_manifest_path}"
                                )
                            elif not argocd_application_manifest_path.is_file():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.argocd_application_manifest_path must be a file: "
                                    f"{argocd_application_manifest_path}"
                                )
                        if gitlab_gitops_bootstrap_platform_applicationset_manifest_path:
                            platform_applicationset_manifest_path = (
                                argocd_project_path
                                / gitlab_gitops_bootstrap_platform_applicationset_manifest_path
                            )
                            if not platform_applicationset_manifest_path.exists():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.platform_applicationset_manifest_path not found: "
                                    f"{platform_applicationset_manifest_path}"
                                )
                            elif not platform_applicationset_manifest_path.is_file():
                                issues.errors.append(
                                    "gitlab.gitops.bootstrap.platform_applicationset_manifest_path must be a file: "
                                    f"{platform_applicationset_manifest_path}"
                                )
    if not normalized_gitops_projects:
        issues.errors.append("gitlab.gitops.projects must include at least one project")
    gitlab_terraform_token_name = _ensure_non_empty_string(
        gitlab_terraform_cfg.get("token_name"),
        "gitlab.terraform.token_name",
        issues,
    )

    kubespray_cfg = _get(config, ["kubespray"], issues) or {}
    if not isinstance(kubespray_cfg, dict):
        issues.errors.append("kubespray must be an object")
        kubespray_cfg = {}
    kubespray_offline_cfg = _get(config, ["kubespray", "offline"], issues) or {}
    if not isinstance(kubespray_offline_cfg, dict):
        issues.errors.append("kubespray.offline must be an object")
        kubespray_offline_cfg = {}
    kubespray_submodule_path = _ensure_repo_relative_path(
        kubespray_offline_cfg.get("submodule_path"),
        "kubespray.offline.submodule_path",
        issues,
    )
    kubespray_files_list_relative_path = _ensure_repo_relative_path(
        kubespray_offline_cfg.get("files_list_relative_path"),
        "kubespray.offline.files_list_relative_path",
        issues,
    )
    kubespray_files_endpoint_name = _ensure_non_empty_string(
        kubespray_offline_cfg.get("files_endpoint_name"),
        "kubespray.offline.files_endpoint_name",
        issues,
    )
    kubespray_target_arch = _ensure_non_empty_string(
        kubespray_offline_cfg.get("target_arch"),
        "kubespray.offline.target_arch",
        issues,
    )
    if kubespray_target_arch:
        kubespray_target_arch = kubespray_target_arch.lower()
        allowed_kubespray_target_arch = {"amd64", "arm64", "arm", "ppc64le", "s390x"}
        if kubespray_target_arch not in allowed_kubespray_target_arch:
            allowed = ", ".join(sorted(allowed_kubespray_target_arch))
            issues.errors.append(f"kubespray.offline.target_arch must be one of: {allowed}")
    kubespray_submodule_abs: Path | None = None
    if kubespray_submodule_path:
        kubespray_submodule_abs = (repo_root / kubespray_submodule_path).resolve()
        try:
            kubespray_submodule_abs.relative_to(repo_root)
        except ValueError:
            issues.errors.append("kubespray.offline.submodule_path must stay inside repository root")
        else:
            if not kubespray_submodule_abs.exists():
                issues.errors.append(
                    f"kubespray.offline.submodule_path not found: {kubespray_submodule_abs}"
                )

    kubespray_config_cfg = _get(config, ["kubespray_config"], issues) or {}
    if not isinstance(kubespray_config_cfg, dict):
        issues.errors.append("kubespray_config must be an object")
        kubespray_config_cfg = {}

    kubespray_group_vars_source_dir = "config/kubespray_vars"
    kubespray_group_vars_source_abs = (repo_root / kubespray_group_vars_source_dir).resolve()
    if not kubespray_group_vars_source_abs.exists() or not kubespray_group_vars_source_abs.is_dir():
        issues.errors.append(
            f"kubespray vars source directory not found: {kubespray_group_vars_source_abs}"
        )
    for required_group_name in ("all", "k8s_cluster"):
        required_group_dir = kubespray_group_vars_source_abs / required_group_name
        if not required_group_dir.exists() or not required_group_dir.is_dir():
            issues.errors.append(
                f"kubespray vars source group directory not found: {required_group_dir}"
            )

    kubespray_group_vars_overrides_raw = _get(
        config,
        ["kubespray_config", "group_vars_overrides"],
        issues,
    )
    if not isinstance(kubespray_group_vars_overrides_raw, dict):
        issues.errors.append("kubespray_config.group_vars_overrides must be an object")
        kubespray_group_vars_overrides_raw = {}

    normalized_kubespray_group_vars_overrides: Dict[str, Dict[str, Any]] = {}
    allowed_kubespray_group_var_names = {"all", "k8s_cluster"}
    for group_name_raw, group_files_obj in kubespray_group_vars_overrides_raw.items():
        if not isinstance(group_name_raw, str) or not group_name_raw.strip():
            issues.errors.append(
                "kubespray_config.group_vars_overrides keys must be non-empty strings"
            )
            continue
        group_name = group_name_raw.strip()
        group_path = f"kubespray_config.group_vars_overrides.{group_name}"
        if group_name not in allowed_kubespray_group_var_names:
            issues.errors.append(
                f"{group_path} must be one of: {', '.join(sorted(allowed_kubespray_group_var_names))}"
            )
            continue
        if not isinstance(group_files_obj, dict):
            issues.errors.append(f"{group_path} must be an object")
            continue

        normalized_file_overrides: Dict[str, Any] = {}

        def _collect_kubespray_file_overrides(node: Dict[str, Any], path_parts: List[str]) -> None:
            for entry_key_raw, entry_value in node.items():
                if not isinstance(entry_key_raw, str) or not entry_key_raw.strip():
                    issues.errors.append(
                        f"{group_path} entries must use non-empty string keys"
                    )
                    continue
                entry_key = entry_key_raw.strip()
                if "/" in entry_key or "\\" in entry_key:
                    issues.errors.append(
                        f"{group_path}.{'.'.join(path_parts + [entry_key])} keys must be plain names, not paths"
                    )
                    continue

                entry_path_parts = path_parts + [entry_key]
                entry_path = f"{group_path}.{'.'.join(entry_path_parts)}"
                if _is_yaml_filename(entry_key):
                    if not isinstance(entry_value, dict):
                        issues.errors.append(f"{entry_path} must be an object of variable overrides")
                        continue
                    source_file_path = kubespray_group_vars_source_abs / group_name / Path(
                        *entry_path_parts
                    )
                    if not source_file_path.exists() or not source_file_path.is_file():
                        issues.errors.append(
                            f"{entry_path} targets missing source file: {source_file_path}"
                        )
                        continue
                    if entry_value:
                        relative_file = str(Path(*entry_path_parts))
                        normalized_file_overrides[relative_file] = entry_value
                    continue

                if not isinstance(entry_value, dict):
                    issues.errors.append(
                        f"{entry_path} must be an object; folders must contain nested entries"
                    )
                    continue
                _collect_kubespray_file_overrides(entry_value, entry_path_parts)

        _collect_kubespray_file_overrides(group_files_obj, [])

        if normalized_file_overrides:
            normalized_kubespray_group_vars_overrides[group_name] = normalized_file_overrides

    proxmox = _get(config, ["proxmox"], issues) or {}
    _ensure_non_empty_string(_get(config, ["proxmox", "host_url"], issues), "proxmox.host_url", issues)
    _ensure_bool(_get(config, ["proxmox", "insecure"], issues), "proxmox.insecure", issues)
    _ensure_non_empty_string(_get(config, ["proxmox", "user"], issues), "proxmox.user", issues)

    credential_source = _ensure_non_empty_string(
        _get(config, ["proxmox", "credential_source"], issues), "proxmox.credential_source", issues
    )
    if credential_source is not None and credential_source != "environment":
        issues.errors.append("proxmox.credential_source must be environment")

    defaults = _get(config, ["defaults"], issues) or {}
    _ensure_non_empty_string(_get(config, ["defaults", "target_node"], issues), "defaults.target_node", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "linux_template"], issues), "defaults.linux_template", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "chr_template"], issues), "defaults.chr_template", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "sudo_user"], issues), "defaults.sudo_user", issues)
    _ensure_non_empty_string(
        _get(config, ["defaults", "sudo_user_password_env"], issues),
        "defaults.sudo_user_password_env",
        issues,
    )
    client_apt_mirror_uri = _ensure_non_empty_string(
        _get(config, ["defaults", "client_apt_mirror_uri"], issues),
        "defaults.client_apt_mirror_uri",
        issues,
    )
    if client_apt_mirror_uri and not re.match(r"^https?://", client_apt_mirror_uri):
        issues.errors.append("defaults.client_apt_mirror_uri must start with http:// or https://")
    client_docker_mirror_uri = _ensure_non_empty_string(
        _get(config, ["defaults", "client_docker_mirror_uri"], issues),
        "defaults.client_docker_mirror_uri",
        issues,
    )
    if client_docker_mirror_uri and not re.match(r"^https?://", client_docker_mirror_uri):
        issues.errors.append("defaults.client_docker_mirror_uri must start with http:// or https://")
    client_pip_index_url = _ensure_non_empty_string(
        _get(config, ["defaults", "client_pip_index_url"], issues),
        "defaults.client_pip_index_url",
        issues,
    )
    if client_pip_index_url and not re.match(r"^https?://", client_pip_index_url):
        issues.errors.append("defaults.client_pip_index_url must start with http:// or https://")
    _ensure_non_empty_string(_get(config, ["defaults", "data_dir_suffix"], issues), "defaults.data_dir_suffix", issues)

    sudo_user_password_env = defaults.get("sudo_user_password_env")
    if isinstance(sudo_user_password_env, str):
        if sudo_user_password_env not in env_values or str(env_values.get(sudo_user_password_env, "")).strip() == "":
            issues.missing_env_vars.append(sudo_user_password_env)

    ssh_keys = _ensure_string_list(_get(config, ["defaults", "ssh_keys"], issues), "defaults.ssh_keys", issues)
    bootstrap_dns_servers = _ensure_string_list_or_csv(
        _get(config, ["defaults", "bootstrap_dns_servers"], issues),
        "defaults.bootstrap_dns_servers",
        issues,
    )
    if not bootstrap_dns_servers:
        issues.errors.append("defaults.bootstrap_dns_servers must include at least one DNS server")

    disks_raw = _get(config, ["defaults", "disks"], issues)
    if not isinstance(disks_raw, dict):
        issues.errors.append("defaults.disks must be an object")
        disks_raw = {}

    disks: Dict[str, Any] = {}
    for profile_raw, profile_obj in disks_raw.items():
        if not isinstance(profile_raw, str) or not profile_raw.strip():
            issues.errors.append("defaults.disks keys must be non-empty strings")
            continue
        profile = profile_raw.strip().replace("_", "-")
        if profile in disks:
            issues.errors.append(
                f"defaults.disks has duplicate profile alias for '{profile}' "
                f"({profile_raw} conflicts with another key)"
            )
            continue
        disks[profile] = profile_obj

    if not disks:
        issues.errors.append("defaults.disks must contain at least one disk profile")
    for profile, profile_obj in disks.items():
        if not isinstance(profile_obj, dict):
            issues.errors.append(f"defaults.disks.{profile} must be an object")
            continue
        _ensure_non_empty_string(profile_obj.get("storage_pool"), f"defaults.disks.{profile}.storage_pool", issues)
        _ensure_bool(profile_obj.get("is_ssd"), f"defaults.disks.{profile}.is_ssd", issues)
    default_disk_profile = next(iter(disks.keys()), "")

    networking = _get(config, ["networking"], issues) or {}
    bridges = _get(config, ["networking", "bridges"], issues) or {}
    _ensure_non_empty_string(_get(config, ["networking", "subnet_rule"], issues), "networking.subnet_rule", issues)
    _ensure_non_empty_string(_get(config, ["networking", "gateway_rule"], issues), "networking.gateway_rule", issues)

    if isinstance(bridges, dict):
        wan = _ensure_non_empty_string(bridges.get("wan"), "networking.bridges.wan", issues)
        lan = _ensure_non_empty_string(bridges.get("lan"), "networking.bridges.lan", issues)
        if wan and wan != "vmbr0":
            issues.errors.append("networking.bridges.wan must be vmbr0")
        if lan and lan != "vmbr1":
            issues.errors.append("networking.bridges.lan must be vmbr1")
    else:
        issues.errors.append("networking.bridges must be an object")
        bridges = {}

    vlan_tags = _get(config, ["networking", "vlan_tags"], issues)
    if not isinstance(vlan_tags, dict):
        issues.errors.append("networking.vlan_tags must be an object")
        vlan_tags = {}

    internet_enabled_vlans = _ensure_string_list(
        _get(config, ["networking", "internet_enabled_vlans"], issues),
        "networking.internet_enabled_vlans",
        issues,
    )

    for vlan_name in REQUIRED_VLANS:
        if vlan_name not in vlan_tags:
            issues.missing_fields.append(f"networking.vlan_tags.{vlan_name}")

    vlan_networks: Dict[str, ipaddress.IPv4Network] = {}
    for vlan_name, tag in sorted(vlan_tags.items(), key=lambda item: str(item[0])):
        if not isinstance(tag, int):
            issues.errors.append(f"networking.vlan_tags.{vlan_name} must be integer")
            continue
        vlan_networks[vlan_name] = ipaddress.ip_network(f"192.168.{tag}.0/24")

    vlan_items = list(vlan_networks.items())
    for idx, (name_a, net_a) in enumerate(vlan_items):
        for name_b, net_b in vlan_items[idx + 1 :]:
            if net_a.overlaps(net_b):
                issues.errors.append(
                    f"CIDR overlap detected: {name_a} {net_a} overlaps {name_b} {net_b}"
                )

    if not internet_enabled_vlans:
        issues.errors.append("networking.internet_enabled_vlans must include at least one VLAN name")
    else:
        invalid_egress_vlans = sorted(
            {name for name in internet_enabled_vlans if name not in vlan_tags}
        )
        if invalid_egress_vlans:
            issues.errors.append(
                "networking.internet_enabled_vlans contains unknown VLAN names: "
                + ", ".join(invalid_egress_vlans)
            )

    routeros = _get(config, ["routeros"], issues) or {}
    for field in [
        "vm_name",
        "description",
        "cpu",
        "memory",
        "disk_storage",
        "disk_size",
        "static_host_ip",
        "provider_scheme",
        "provider_port",
        "wan_static_cidr",
        "wan_gateway",
        "wan_interface_name",
        "lan_interface_name",
        "lan_bridge_name",
        "username",
        "insecure",
    ]:
        _get(config, ["routeros", field], issues)

    _ensure_non_empty_string(routeros.get("vm_name"), "routeros.vm_name", issues)
    _ensure_non_empty_string(routeros.get("description"), "routeros.description", issues)
    cpu_router = _ensure_int(routeros.get("cpu"), "routeros.cpu", issues)
    mem_router = _ensure_int(routeros.get("memory"), "routeros.memory", issues)
    if isinstance(cpu_router, int) and cpu_router <= 0:
        issues.errors.append("routeros.cpu must be > 0")
    if isinstance(mem_router, int) and mem_router <= 0:
        issues.errors.append("routeros.memory must be > 0")
    _ensure_non_empty_string(routeros.get("disk_storage"), "routeros.disk_storage", issues)
    _ensure_non_empty_string(routeros.get("disk_size"), "routeros.disk_size", issues)
    initial_host_ip = _ensure_optional_non_empty_string(
        routeros.get("initial_host_ip"), "routeros.initial_host_ip", issues
    )
    static_host_ip = _ensure_non_empty_string(routeros.get("static_host_ip"), "routeros.static_host_ip", issues)
    provider_scheme = _ensure_non_empty_string(
        routeros.get("provider_scheme"), "routeros.provider_scheme", issues
    )
    if provider_scheme:
        provider_scheme = provider_scheme.lower()
        routeros["provider_scheme"] = provider_scheme
    provider_port = _ensure_int(routeros.get("provider_port"), "routeros.provider_port", issues)
    wan_static_cidr = _ensure_non_empty_string(routeros.get("wan_static_cidr"), "routeros.wan_static_cidr", issues)
    _ensure_non_empty_string(routeros.get("wan_gateway"), "routeros.wan_gateway", issues)
    _ensure_non_empty_string(routeros.get("wan_interface_name"), "routeros.wan_interface_name", issues)
    _ensure_non_empty_string(routeros.get("lan_interface_name"), "routeros.lan_interface_name", issues)
    _ensure_non_empty_string(routeros.get("lan_bridge_name"), "routeros.lan_bridge_name", issues)
    _ensure_non_empty_string(routeros.get("username"), "routeros.username", issues)
    _ensure_bool(routeros.get("insecure"), "routeros.insecure", issues)

    if provider_scheme and provider_scheme not in ("http", "https"):
        issues.errors.append("routeros.provider_scheme must be one of: http, https")
    if isinstance(provider_port, int) and not (1 <= provider_port <= 65535):
        issues.errors.append("routeros.provider_port must be in range 1..65535")

    routeros_password_env = routeros.get("password_env")
    if routeros_password_env is not None:
        routeros_password_env = _ensure_non_empty_string(
            routeros_password_env, "routeros.password_env", issues
        )
        if routeros_password_env and (
            routeros_password_env not in env_values
            or str(env_values.get(routeros_password_env, "")).strip() == ""
        ):
            issues.missing_env_vars.append(routeros_password_env)

    external_vpn_cfg = _get(config, ["routeros", "external_vpn"], issues) or {}
    external_vpn_routing_enabled = _ensure_bool(
        external_vpn_cfg.get("routing_enabled", True),
        "routeros.external_vpn.routing_enabled",
        issues,
    )
    if external_vpn_routing_enabled is None:
        external_vpn_routing_enabled = True

    for field in [
        "interface_name",
        "routing_table",
        "l2tp_server",
        "l2tp_user",
        "l2tp_password",
        "l2tp_shared_secret",
        "iran_cidrs_file",
        "http_destination_ports",
    ]:
        _get(config, ["routeros", "external_vpn", field], issues)

    external_vpn_interface_name = _ensure_non_empty_string(
        external_vpn_cfg.get("interface_name"),
        "routeros.external_vpn.interface_name",
        issues,
    )
    external_vpn_routing_table = _ensure_non_empty_string(
        external_vpn_cfg.get("routing_table"),
        "routeros.external_vpn.routing_table",
        issues,
    )
    external_vpn_server = _ensure_non_empty_string(
        external_vpn_cfg.get("l2tp_server"),
        "routeros.external_vpn.l2tp_server",
        issues,
    )
    external_vpn_user = _ensure_non_empty_string(
        external_vpn_cfg.get("l2tp_user"),
        "routeros.external_vpn.l2tp_user",
        issues,
    )
    external_vpn_password = _ensure_non_empty_string(
        external_vpn_cfg.get("l2tp_password"),
        "routeros.external_vpn.l2tp_password",
        issues,
    )
    external_vpn_shared_secret = _ensure_non_empty_string(
        external_vpn_cfg.get("l2tp_shared_secret"),
        "routeros.external_vpn.l2tp_shared_secret",
        issues,
    )
    iran_cidrs_file = _ensure_non_empty_string(
        external_vpn_cfg.get("iran_cidrs_file"),
        "routeros.external_vpn.iran_cidrs_file",
        issues,
    )
    http_destination_ports = _ensure_int_list(
        external_vpn_cfg.get("http_destination_ports"),
        "routeros.external_vpn.http_destination_ports",
        issues,
    )

    if http_destination_ports:
        for idx, port in enumerate(http_destination_ports):
            if port < 1 or port > 65535:
                issues.errors.append(
                    f"routeros.external_vpn.http_destination_ports[{idx}] must be in range 1..65535"
                )

    iran_cidrs_file_resolved = ""
    iran_cidrs: List[str] = []
    if iran_cidrs_file:
        iran_cidrs_file_resolved, iran_cidrs = _load_ip_ranges_file(
            iran_cidrs_file,
            "routeros.external_vpn.iran_cidrs_file",
            issues,
        )

    if static_host_ip and wan_static_cidr:
        try:
            static_iface = ipaddress.ip_interface(wan_static_cidr)
            static_ip = ipaddress.ip_address(static_host_ip)
        except ValueError:
            issues.errors.append(
                "routeros.static_host_ip and routeros.wan_static_cidr must be valid IPv4 values"
            )
        else:
            if static_iface.ip != static_ip:
                issues.errors.append(
                    "routeros.static_host_ip must match host part of routeros.wan_static_cidr"
                )

    if initial_host_ip:
        try:
            initial_ip = ipaddress.ip_address(initial_host_ip)
        except ValueError:
            issues.errors.append("routeros.initial_host_ip must be valid IPv4 when provided")
        else:
            if initial_ip.version != 4:
                issues.errors.append("routeros.initial_host_ip must be IPv4 when provided")

    routeros["initial_host_ip"] = initial_host_ip
    external_vpn_cfg["routing_enabled"] = external_vpn_routing_enabled
    if external_vpn_interface_name:
        external_vpn_cfg["interface_name"] = external_vpn_interface_name
    if external_vpn_routing_table:
        external_vpn_cfg["routing_table"] = external_vpn_routing_table
    if external_vpn_server:
        external_vpn_cfg["l2tp_server"] = external_vpn_server
    if external_vpn_user:
        external_vpn_cfg["l2tp_user"] = external_vpn_user
    if external_vpn_password:
        external_vpn_cfg["l2tp_password"] = external_vpn_password
    if external_vpn_shared_secret:
        external_vpn_cfg["l2tp_shared_secret"] = external_vpn_shared_secret
    external_vpn_cfg["iran_cidrs_file"] = iran_cidrs_file_resolved
    external_vpn_cfg["iran_cidrs"] = iran_cidrs
    external_vpn_cfg["http_destination_ports"] = http_destination_ports
    routeros["external_vpn"] = external_vpn_cfg

    admin_vpn_cfg = _get(config, ["routeros", "admin_vpn"], issues) or {}
    for field in [
        "interface_name",
        "interface_cidr",
        "peer_name",
        "client_cidr",
        "server_private_key",
        "server_public_key",
        "client_private_key",
        "client_public_key",
        "config_output_path",
    ]:
        _get(config, ["routeros", "admin_vpn", field], issues)
    admin_vpn_forward_allow_any = _ensure_bool(
        admin_vpn_cfg.get("forward_allow_any", True),
        "routeros.admin_vpn.forward_allow_any",
        issues,
    )
    if admin_vpn_forward_allow_any is None:
        admin_vpn_forward_allow_any = True

    admin_vpn_interface_name = _ensure_non_empty_string(
        admin_vpn_cfg.get("interface_name"),
        "routeros.admin_vpn.interface_name",
        issues,
    )
    admin_vpn_interface_cidr = _ensure_non_empty_string(
        admin_vpn_cfg.get("interface_cidr"),
        "routeros.admin_vpn.interface_cidr",
        issues,
    )
    admin_vpn_peer_name = _ensure_non_empty_string(
        admin_vpn_cfg.get("peer_name"),
        "routeros.admin_vpn.peer_name",
        issues,
    )
    admin_vpn_client_cidr = _ensure_non_empty_string(
        admin_vpn_cfg.get("client_cidr"),
        "routeros.admin_vpn.client_cidr",
        issues,
    )
    admin_vpn_server_private_key = _ensure_non_empty_string(
        admin_vpn_cfg.get("server_private_key"),
        "routeros.admin_vpn.server_private_key",
        issues,
    )
    admin_vpn_server_public_key = _ensure_non_empty_string(
        admin_vpn_cfg.get("server_public_key"),
        "routeros.admin_vpn.server_public_key",
        issues,
    )
    admin_vpn_client_private_key = _ensure_non_empty_string(
        admin_vpn_cfg.get("client_private_key"),
        "routeros.admin_vpn.client_private_key",
        issues,
    )
    admin_vpn_client_public_key = _ensure_non_empty_string(
        admin_vpn_cfg.get("client_public_key"),
        "routeros.admin_vpn.client_public_key",
        issues,
    )
    admin_vpn_output_path = _ensure_non_empty_string(
        admin_vpn_cfg.get("config_output_path"),
        "routeros.admin_vpn.config_output_path",
        issues,
    )

    admin_vpn_listen_port = 51820
    admin_vpn_persistent_keepalive_seconds = 25
    admin_vpn_endpoint_host = static_host_ip
    if not admin_vpn_endpoint_host:
        issues.errors.append(
            "routeros.static_host_ip is required because admin VPN endpoint is fixed to router static WAN IP"
        )

    admin_vpn_interface_subnet = ""
    admin_vpn_interface_ip: ipaddress.IPv4Address | None = None
    if admin_vpn_interface_cidr:
        try:
            interface_obj = ipaddress.ip_interface(admin_vpn_interface_cidr)
        except ValueError:
            issues.errors.append("routeros.admin_vpn.interface_cidr must be valid IPv4 CIDR")
        else:
            if interface_obj.version != 4:
                issues.errors.append("routeros.admin_vpn.interface_cidr must be IPv4 CIDR")
            else:
                admin_vpn_interface_subnet = str(interface_obj.network)
                admin_vpn_interface_ip = interface_obj.ip

    admin_vpn_client_ip: ipaddress.IPv4Address | None = None
    if admin_vpn_client_cidr:
        try:
            client_net = ipaddress.ip_network(admin_vpn_client_cidr, strict=False)
        except ValueError:
            issues.errors.append("routeros.admin_vpn.client_cidr must be valid IPv4 CIDR")
        else:
            if client_net.version != 4:
                issues.errors.append("routeros.admin_vpn.client_cidr must be IPv4 CIDR")
            elif client_net.prefixlen != 32:
                issues.errors.append("routeros.admin_vpn.client_cidr must be /32")
            else:
                admin_vpn_client_ip = client_net.network_address

    if admin_vpn_interface_subnet and admin_vpn_client_ip is not None:
        subnet_obj = ipaddress.ip_network(admin_vpn_interface_subnet)
        if admin_vpn_client_ip not in subnet_obj:
            issues.errors.append(
                "routeros.admin_vpn.client_cidr must belong to routeros.admin_vpn.interface_cidr subnet"
            )
    if admin_vpn_interface_ip is not None and admin_vpn_client_ip is not None:
        if admin_vpn_interface_ip == admin_vpn_client_ip:
            issues.errors.append(
                "routeros.admin_vpn.client_cidr must not be the same IP as routeros.admin_vpn.interface_cidr"
            )

    admin_vpn_allowed_ips: List[str] = []
    allowed_ips: Set[str] = {str(net) for net in vlan_networks.values()}
    admin_vpn_allowed_ips = sorted(allowed_ips)

    admin_vpn_output_relative = ""
    if admin_vpn_output_path:
        admin_vpn_output_relative, _ = _resolve_repo_relative_path(
            admin_vpn_output_path,
            "routeros.admin_vpn.config_output_path",
            issues,
            must_exist=False,
        )
        if admin_vpn_output_relative and not admin_vpn_output_relative.startswith("generated/"):
            issues.errors.append(
                "routeros.admin_vpn.config_output_path must stay under generated/"
            )

    if admin_vpn_interface_name:
        admin_vpn_cfg["interface_name"] = admin_vpn_interface_name
    admin_vpn_cfg["listen_port"] = admin_vpn_listen_port
    if admin_vpn_interface_cidr:
        admin_vpn_cfg["interface_cidr"] = admin_vpn_interface_cidr
    if admin_vpn_peer_name:
        admin_vpn_cfg["peer_name"] = admin_vpn_peer_name
    if admin_vpn_client_cidr:
        admin_vpn_cfg["client_cidr"] = admin_vpn_client_cidr
    if admin_vpn_endpoint_host:
        admin_vpn_cfg["endpoint_host"] = admin_vpn_endpoint_host
    if admin_vpn_server_private_key:
        admin_vpn_cfg["server_private_key"] = admin_vpn_server_private_key
    if admin_vpn_server_public_key:
        admin_vpn_cfg["server_public_key"] = admin_vpn_server_public_key
    if admin_vpn_client_private_key:
        admin_vpn_cfg["client_private_key"] = admin_vpn_client_private_key
    if admin_vpn_client_public_key:
        admin_vpn_cfg["client_public_key"] = admin_vpn_client_public_key
    admin_vpn_cfg["persistent_keepalive_seconds"] = admin_vpn_persistent_keepalive_seconds
    admin_vpn_cfg["interface_subnet"] = admin_vpn_interface_subnet
    admin_vpn_cfg["client_allowed_ips"] = admin_vpn_allowed_ips
    admin_vpn_cfg["config_output_path"] = admin_vpn_output_relative
    admin_vpn_cfg["forward_allow_any"] = admin_vpn_forward_allow_any
    routeros["admin_vpn"] = admin_vpn_cfg

    vmid_cfg = _get(config, ["vmid"], issues) or {}
    starting_vm_id = _ensure_int(_get(config, ["vmid", "starting_vm_id"], issues), "vmid.starting_vm_id", issues)
    block_size = _ensure_int(_get(config, ["vmid", "block_size"], issues), "vmid.block_size", issues)
    vlan_multiplier = _ensure_int(_get(config, ["vmid", "vlan_multiplier"], issues), "vmid.vlan_multiplier", issues)

    if isinstance(block_size, int) and block_size != 100:
        issues.errors.append("vmid.block_size must be 100")
    if isinstance(vlan_multiplier, int) and vlan_multiplier != 10:
        issues.errors.append("vmid.vlan_multiplier must be 10")

    vms_cfg = _get(config, ["vms"], issues)
    if not isinstance(vms_cfg, dict):
        issues.errors.append("vms must be an object keyed by vlan name")
        vms_cfg = {}

    normalized_vms: List[Dict[str, Any]] = []
    seen_vm_names: Set[str] = set()
    seen_vmids: Dict[int, str] = {}
    seen_ips: Dict[str, str] = {}

    router_vmid = starting_vm_id if isinstance(starting_vm_id, int) else None

    for vlan_name, vm_list in vms_cfg.items():
        if vlan_name not in vlan_tags:
            issues.errors.append(f"vms.{vlan_name} is not a configured vlan")
            continue
        if not isinstance(vm_list, list):
            issues.errors.append(f"vms.{vlan_name} must be a list")
            continue

        vlan_tag = vlan_tags[vlan_name]
        if not isinstance(vlan_tag, int):
            continue

        base_vmid = None
        if isinstance(starting_vm_id, int) and isinstance(vlan_multiplier, int):
            base_vmid = starting_vm_id + (vlan_tag * vlan_multiplier)

        subnet = ipaddress.ip_network(f"192.168.{vlan_tag}.0/24")
        gateway_ip = f"192.168.{vlan_tag}.1"

        for idx, vm in enumerate(vm_list):
            vm_path = f"vms.{vlan_name}[{idx}]"
            if not isinstance(vm, dict):
                issues.errors.append(f"{vm_path} must be an object")
                continue

            for field in [
                "name",
                "is_core",
                "vmid_offset",
                "cpu",
                "memory",
                "main_disk_size",
                "disk_profiles",
                "ansible_groups",
                "description",
            ]:
                if field not in vm:
                    issues.missing_fields.append(f"{vm_path}.{field}")

            vm_name = _ensure_non_empty_string(vm.get("name"), f"{vm_path}.name", issues)
            if vm_name is not None:
                if vm_name in seen_vm_names:
                    issues.errors.append(f"Duplicate VM name: {vm_name}")
                seen_vm_names.add(vm_name)

            is_core = _ensure_bool(vm.get("is_core"), f"{vm_path}.is_core", issues)

            vmid_offset = _ensure_int(vm.get("vmid_offset"), f"{vm_path}.vmid_offset", issues)
            vmid = None
            if vmid_offset is not None and block_size is not None:
                if vmid_offset < 0 or vmid_offset >= block_size:
                    issues.errors.append(
                        f"{vm_path}.vmid_offset must be in range 0..{block_size - 1}"
                    )
                elif base_vmid is not None:
                    vmid = base_vmid + vmid_offset

            if vmid is not None:
                if router_vmid is not None and vmid == router_vmid:
                    issues.duplicate_vmids.append(vmid)
                    issues.errors.append(
                        f"{vm_path} VMID {vmid} collides with router VMID {router_vmid}"
                    )
                if vmid in seen_vmids:
                    issues.duplicate_vmids.append(vmid)
                    issues.errors.append(
                        f"{vm_path} VMID {vmid} duplicates {seen_vmids[vmid]}"
                    )
                elif vm_name is not None:
                    seen_vmids[vmid] = vm_name

            ip_value: str | None = None
            if "ip" in vm and vm.get("ip") is not None:
                ip_raw = vm.get("ip")
                if not isinstance(ip_raw, str):
                    issues.errors.append(f"{vm_path}.ip must be string")
                else:
                    try:
                        addr = ipaddress.ip_address(ip_raw)
                    except ValueError:
                        issues.errors.append(f"{vm_path}.ip is not valid IPv4: {ip_raw}")
                    else:
                        if addr.version != 4:
                            issues.errors.append(f"{vm_path}.ip must be IPv4")
                        elif addr not in subnet:
                            issues.errors.append(
                                f"{vm_path}.ip {ip_raw} is outside VLAN subnet {subnet}"
                            )
                        elif addr.packed[-1] == 1:
                            issues.errors.append(
                                f"{vm_path}.ip {ip_raw} uses .1 which is reserved for gateway"
                            )
                        else:
                            ip_value = ip_raw
            else:
                host_offset_raw = vm.get("ip_last_octet", vm.get("host_offset"))
                octet_int = _ensure_int(host_offset_raw, f"{vm_path}.host_offset", issues)
                if octet_int is None:
                    issues.missing_fields.append(f"{vm_path}.ip or {vm_path}.host_offset")
                elif octet_int < 2 or octet_int > 254:
                    issues.errors.append(f"{vm_path}.host_offset must be in range 2..254")
                else:
                    ip_value = f"192.168.{vlan_tag}.{octet_int}"

            if ip_value is not None:
                if ip_value in seen_ips:
                    issues.duplicate_ips.append(ip_value)
                    issues.errors.append(
                        f"{vm_path} IP {ip_value} duplicates {seen_ips[ip_value]}"
                    )
                elif vm_name is not None:
                    seen_ips[ip_value] = vm_name

            vm_disk_profiles = vm.get("disk_profiles")
            if not isinstance(vm_disk_profiles, dict):
                issues.errors.append(f"{vm_path}.disk_profiles must be an object")
                vm_disk_profiles = {}

            def _normalize_vm_disk_profile(profile_key: str) -> str:
                field_path = f"{vm_path}.disk_profiles.{profile_key}"
                profile_value = vm_disk_profiles.get(profile_key)
                if profile_value is None:
                    issues.missing_fields.append(field_path)
                    return default_disk_profile
                if not isinstance(profile_value, str):
                    issues.errors.append(f"{field_path} must be a string")
                    return default_disk_profile
                normalized_profile = profile_value.strip().replace("_", "-")
                if not normalized_profile:
                    issues.errors.append(f"{field_path} must be a non-empty string")
                    return default_disk_profile
                if normalized_profile not in disks:
                    issues.errors.append(
                        f"{field_path}={normalized_profile} does not exist in defaults.disks"
                    )
                    return default_disk_profile
                return normalized_profile

            efi_disk_profile = _normalize_vm_disk_profile("efi")
            main_disk_profile = _normalize_vm_disk_profile("main")
            cloudinit_disk_profile = _normalize_vm_disk_profile("cloudinit")

            ansible_groups = vm.get("ansible_groups")
            if not isinstance(ansible_groups, list):
                issues.errors.append(f"{vm_path}.ansible_groups must be a list")
                ansible_groups = []
            else:
                for group_index, group_name in enumerate(ansible_groups):
                    if not isinstance(group_name, str) or not group_name.strip():
                        issues.errors.append(
                            f"{vm_path}.ansible_groups[{group_index}] must be a non-empty string"
                        )

            normalized_ansible_groups = [
                _slug_group_name(group_name)
                for group_name in ansible_groups
                if isinstance(group_name, str) and group_name.strip()
            ]
            if is_core is True and "core" not in normalized_ansible_groups:
                normalized_ansible_groups.append("core")
            if is_core is False:
                normalized_ansible_groups = [
                    group_name for group_name in normalized_ansible_groups if group_name != "core"
                ]
            # Keep first occurrence order stable after core normalization.
            seen_group_names: Set[str] = set()
            normalized_ansible_groups = [
                group_name
                for group_name in normalized_ansible_groups
                if not (group_name in seen_group_names or seen_group_names.add(group_name))
            ]
            vm_tags = sorted(
                set(
                    [
                        tag
                        for tag in [
                            _slug_proxmox_tag(group_name)
                            for group_name in normalized_ansible_groups
                        ]
                        if tag
                    ]
                    + ([app_name] if app_name else [])
                )
            )

            services_raw = vm.get("services", [])
            if services_raw is None:
                services_raw = []
            if not isinstance(services_raw, list):
                issues.errors.append(f"{vm_path}.services must be a list")
                services_raw = []

            normalized_vm_services: List[Dict[str, Any]] = []
            seen_vm_service_names: Set[str] = set()
            for service_index, service_obj in enumerate(services_raw):
                service_path = f"{vm_path}.services[{service_index}]"
                if not isinstance(service_obj, dict):
                    issues.errors.append(f"{service_path} must be an object")
                    continue

                service_name = _ensure_non_empty_string(
                    service_obj.get("name"),
                    f"{service_path}.name",
                    issues,
                )
                if service_name:
                    if service_name in seen_vm_service_names:
                        issues.errors.append(f"{service_path}.name duplicates another service in {vm_path}")
                    seen_vm_service_names.add(service_name)

                enabled = _ensure_bool(service_obj.get("enabled", True), f"{service_path}.enabled", issues)
                if enabled is None:
                    enabled = True

                service_type = _ensure_non_empty_string(
                    service_obj.get("type"),
                    f"{service_path}.type",
                    issues,
                )
                if service_type and service_type not in ("internal", "dmz"):
                    issues.errors.append(
                        f"{service_path}.type must be one of: internal, dmz"
                    )

                params = service_obj.get("params", {})
                if params is None:
                    params = {}
                if not isinstance(params, dict):
                    issues.errors.append(f"{service_path}.params must be an object when provided")
                    params = {}

                endpoints_raw = service_obj.get("endpoints", [])
                if endpoints_raw is None:
                    endpoints_raw = []
                if not isinstance(endpoints_raw, list):
                    issues.errors.append(f"{service_path}.endpoints must be a list")
                    endpoints_raw = []
                if len(endpoints_raw) == 0:
                    issues.missing_fields.append(f"{service_path}.endpoints")

                normalized_endpoints: List[Dict[str, Any]] = []
                seen_endpoint_names: Set[str] = set()
                for endpoint_index, endpoint_obj in enumerate(endpoints_raw):
                    endpoint_path = f"{service_path}.endpoints[{endpoint_index}]"
                    if not isinstance(endpoint_obj, dict):
                        issues.errors.append(f"{endpoint_path} must be an object")
                        continue

                    endpoint_params = endpoint_obj.get("params", {})
                    if endpoint_params is None:
                        endpoint_params = {}
                    if not isinstance(endpoint_params, dict):
                        issues.errors.append(
                            f"{endpoint_path}.params must be an object when provided"
                        )
                        endpoint_params = {}

                    merged_endpoint_params: Dict[str, Any] = {}
                    if params:
                        merged_endpoint_params = _deep_merge(merged_endpoint_params, params)
                    if endpoint_params:
                        merged_endpoint_params = _deep_merge(
                            merged_endpoint_params, endpoint_params
                        )
                    traefik_endpoint_params = merged_endpoint_params.get("traefik", {})
                    has_internal_service_ref = (
                        isinstance(traefik_endpoint_params, dict)
                        and isinstance(traefik_endpoint_params.get("service"), str)
                        and bool(traefik_endpoint_params.get("service").strip())
                    )

                    endpoint_name = _ensure_non_empty_string(
                        endpoint_obj.get("name"),
                        f"{endpoint_path}.name",
                        issues,
                    )
                    if endpoint_name:
                        if endpoint_name in seen_endpoint_names:
                            issues.errors.append(
                                f"{endpoint_path}.name duplicates another endpoint in {service_path}"
                            )
                        seen_endpoint_names.add(endpoint_name)

                    target_port = _ensure_int(
                        endpoint_obj.get("target_port"),
                        f"{endpoint_path}.target_port",
                        issues,
                    )
                    if target_port is not None and not (1 <= target_port <= 65535):
                        issues.errors.append(f"{endpoint_path}.target_port must be in range 1..65535")
                        target_port = None

                    local_fqdn_raw = _ensure_non_empty_string(
                        endpoint_obj.get("local_fqdn"),
                        f"{endpoint_path}.local_fqdn",
                        issues,
                    )
                    local_fqdn: str | None = None
                    local_host: str | None = None
                    local_zone: str | None = None
                    if local_fqdn_raw:
                        parsed_local = _parse_fqdn(
                            local_fqdn_raw,
                            f"{endpoint_path}.local_fqdn",
                            issues,
                        )
                        if parsed_local:
                            local_fqdn, local_host, local_zone = parsed_local

                    public_fqdn_raw = _ensure_optional_non_empty_string(
                        endpoint_obj.get("public_fqdn"),
                        f"{endpoint_path}.public_fqdn",
                        issues,
                    )
                    public_fqdn: str | None = None
                    public_host: str | None = None
                    public_zone: str | None = None
                    if public_fqdn_raw:
                        parsed_public = _parse_fqdn(
                            public_fqdn_raw,
                            f"{endpoint_path}.public_fqdn",
                            issues,
                        )
                        if parsed_public:
                            public_fqdn, public_host, public_zone = parsed_public

                    has_backend_fields = (
                        target_port is not None
                        and local_fqdn is not None
                        and local_host is not None
                        and local_zone is not None
                    )

                    if endpoint_name and (has_backend_fields or has_internal_service_ref):
                        normalized_endpoint: Dict[str, Any] = {
                            "name": endpoint_name,
                        }
                        if has_backend_fields:
                            normalized_endpoint["target_port"] = target_port
                            normalized_endpoint["local_fqdn"] = local_fqdn
                            normalized_endpoint["local_host"] = local_host
                            normalized_endpoint["local_zone"] = local_zone
                        if (
                            public_fqdn is not None
                            and public_host is not None
                            and public_zone is not None
                        ):
                            normalized_endpoint["public_fqdn"] = public_fqdn
                            normalized_endpoint["public_host"] = public_host
                            normalized_endpoint["public_zone"] = public_zone
                        if endpoint_params:
                            normalized_endpoint["params"] = endpoint_params
                        normalized_endpoints.append(normalized_endpoint)
                    elif endpoint_name:
                        issues.errors.append(
                            f"{endpoint_path} must define either backend fields (target_port + local_fqdn) or params.traefik.service"
                        )

                if service_name and service_type and normalized_endpoints:
                    normalized_service: Dict[str, Any] = {
                        "name": service_name,
                        "enabled": enabled,
                        "type": service_type,
                        "endpoints": normalized_endpoints,
                    }
                    if params:
                        normalized_service["params"] = params
                    normalized_vm_services.append(normalized_service)

            for int_field in ["cpu", "memory", "main_disk_size"]:
                value = _ensure_int(vm.get(int_field), f"{vm_path}.{int_field}", issues)
                if isinstance(value, int) and value <= 0:
                    issues.errors.append(f"{vm_path}.{int_field} must be > 0")

            if vm_name and vmid is not None and ip_value is not None and is_core is not None:
                normalized_vms.append(
                    {
                        "name": vm_name,
                        "description": vm.get("description"),
                        "is_core": is_core,
                        "vlan_name": vlan_name,
                        "vlan_group": _slug_group_name(vlan_name),
                        "vlan_tag": vlan_tag,
                        "vmid_offset": vmid_offset,
                        "vmid": vmid,
                        "ip": ip_value,
                        "gateway": gateway_ip,
                        "cpu": vm.get("cpu"),
                        "memory": vm.get("memory"),
                        "main_disk_size": vm.get("main_disk_size"),
                        "efi_disk_profile": efi_disk_profile,
                        "main_disk_profile": main_disk_profile,
                        "cloudinit_disk_profile": cloudinit_disk_profile,
                        "ansible_groups": normalized_ansible_groups,
                        "vm_tags": vm_tags,
                        "services": normalized_vm_services,
                    }
                )

    if issues.has_issues():
        raise ConfigValidationError(issues)

    normalized_vms.sort(key=lambda item: (item["vmid"], item["name"]))

    core_vms = [vm for vm in normalized_vms if vm["is_core"]]
    segmented_vms = [vm for vm in normalized_vms if not vm["is_core"]]
    if not core_vms:
        issues.errors.append("At least one VM must be marked is_core: true")
    bind9_ip = next((vm["ip"] for vm in normalized_vms if vm["name"] == "bind9"), None)
    if bind9_ip is None:
        issues.errors.append(
            "VM named 'bind9' is required because admin VPN DNS is fixed to bind9"
        )

    internal_proxy_candidates = [
        vm for vm in normalized_vms if "internal_ingress" in vm["ansible_groups"]
    ]
    dmz_proxy_candidates = [
        vm for vm in normalized_vms if "dmz_reverse_proxy" in vm["ansible_groups"]
    ]
    proxy_targets: Dict[str, Dict[str, str]] = {}

    if len(internal_proxy_candidates) != 1:
        issues.errors.append(
            "Exactly one VM with ansible group internal_ingress is required"
        )
    else:
        proxy_targets["internal"] = {
            "vm_name": internal_proxy_candidates[0]["name"],
            "ip": internal_proxy_candidates[0]["ip"],
        }

    if len(dmz_proxy_candidates) != 1:
        issues.errors.append(
            "Exactly one VM with ansible group dmz_reverse_proxy is required"
        )
    else:
        proxy_targets["dmz"] = {
            "vm_name": dmz_proxy_candidates[0]["name"],
            "ip": dmz_proxy_candidates[0]["ip"],
        }

    normalized_services: List[Dict[str, Any]] = []
    dns_records: List[Dict[str, Any]] = []
    bind9_zones_set: Set[str] = set(dns_zones)
    seen_fqdn_targets: Dict[str, Dict[str, str]] = {}

    def _append_dns_record(
        fqdn: str,
        zone: str,
        host: str,
        target_ip: str,
        source_key: str,
    ) -> None:
        if zone not in bind9_zones_set:
            issues.errors.append(
                f"FQDN {fqdn} uses zone {zone} which is not present in dns.zones"
            )
            return
        existing = seen_fqdn_targets.get(fqdn)
        if existing is not None:
            if existing["target_ip"] != target_ip:
                issues.errors.append(
                    f"FQDN {fqdn} has conflicting targets: {existing['target_ip']} ({existing['source']}) vs {target_ip} ({source_key})"
                )
            return
        seen_fqdn_targets[fqdn] = {"target_ip": target_ip, "source": source_key}
        dns_records.append(
            {
                "fqdn": fqdn,
                "zone": zone,
                "name": host,
                "target_ip": target_ip,
            }
        )

    for vm in normalized_vms:
        for service in vm["services"]:
            for endpoint in service["endpoints"]:
                flattened: Dict[str, Any] = {
                    "service_name": service["name"],
                    "enabled": service["enabled"],
                    "service_type": service["type"],
                    "endpoint_name": endpoint["name"],
                    "vm_name": vm["name"],
                    "vm_ip": vm["ip"],
                }
                if endpoint.get("target_port") is not None:
                    flattened["target_port"] = endpoint["target_port"]
                if endpoint.get("local_fqdn") is not None:
                    flattened["local_fqdn"] = endpoint["local_fqdn"]
                if endpoint.get("local_zone") is not None:
                    flattened["local_zone"] = endpoint["local_zone"]
                if endpoint.get("local_host") is not None:
                    flattened["local_host"] = endpoint["local_host"]
                merged_params: Dict[str, Any] = {}
                if service.get("params"):
                    merged_params = _deep_merge(merged_params, service["params"])
                if endpoint.get("params"):
                    merged_params = _deep_merge(merged_params, endpoint["params"])
                if merged_params:
                    flattened["params"] = merged_params

                public_target_ip: str | None = None
                public_target_vm: str | None = None
                if endpoint.get("public_fqdn") is not None:
                    service_type = service["type"]
                    target = proxy_targets.get(service_type)
                    if target is None:
                        issues.errors.append(
                            f"Cannot resolve proxy target for service type {service_type} on {vm['name']}.{service['name']}.{endpoint['name']}"
                        )
                    else:
                        public_target_ip = target["ip"]
                        public_target_vm = target["vm_name"]
                        flattened["public_fqdn"] = endpoint["public_fqdn"]
                        flattened["public_zone"] = endpoint["public_zone"]
                        flattened["public_host"] = endpoint["public_host"]
                        flattened["public_target_vm"] = public_target_vm
                        flattened["public_target_ip"] = public_target_ip

                normalized_services.append(flattened)

                if not service["enabled"]:
                    continue

                service_key = f"{vm['name']}.{service['name']}.{endpoint['name']}"
                if (
                    endpoint.get("local_fqdn") is not None
                    and endpoint.get("local_zone") is not None
                    and endpoint.get("local_host") is not None
                ):
                    _append_dns_record(
                        endpoint["local_fqdn"],
                        endpoint["local_zone"],
                        endpoint["local_host"],
                        vm["ip"],
                        f"{service_key}.local",
                    )

                if (
                    endpoint.get("public_fqdn") is not None
                    and endpoint.get("public_zone") is not None
                    and endpoint.get("public_host") is not None
                    and public_target_ip is not None
                ):
                    _append_dns_record(
                        endpoint["public_fqdn"],
                        endpoint["public_zone"],
                        endpoint["public_host"],
                        public_target_ip,
                        f"{service_key}.public",
                    )

    normalized_services.sort(
        key=lambda item: (
            item["vm_name"],
            item["service_name"],
            item["endpoint_name"],
        )
    )
    dns_records.sort(key=lambda item: (item["zone"], item["name"], item["target_ip"]))
    bind9_zones = sorted(bind9_zones_set)

    proxy_access_defaults = proxy_access_cfg.get("defaults", {})
    if not isinstance(proxy_access_defaults, dict):
        issues.errors.append("proxy_access.defaults must be an object")
        proxy_access_defaults = {}
    proxy_access_internal_profile = _ensure_non_empty_string(
        proxy_access_defaults.get("internal_profile"),
        "proxy_access.defaults.internal_profile",
        issues,
    )
    proxy_access_dmz_profile = _ensure_non_empty_string(
        proxy_access_defaults.get("dmz_profile"),
        "proxy_access.defaults.dmz_profile",
        issues,
    )
    proxy_access_wireguard_always_allow = _ensure_bool(
        proxy_access_defaults.get("wireguard_always_allow", True),
        "proxy_access.defaults.wireguard_always_allow",
        issues,
    )
    if proxy_access_wireguard_always_allow is None:
        proxy_access_wireguard_always_allow = True

    proxy_access_profiles_raw = proxy_access_cfg.get("profiles")
    if not isinstance(proxy_access_profiles_raw, dict):
        issues.errors.append("proxy_access.profiles must be an object")
        proxy_access_profiles_raw = {}

    normalized_proxy_access_profiles: Dict[str, Dict[str, Any]] = {}
    for profile_name_raw, profile_obj in proxy_access_profiles_raw.items():
        if not isinstance(profile_name_raw, str) or not profile_name_raw.strip():
            issues.errors.append("proxy_access.profiles keys must be non-empty strings")
            continue
        profile_name = profile_name_raw.strip()
        profile_path = f"proxy_access.profiles.{profile_name}"
        if not _is_kebab_name(profile_name):
            issues.errors.append(
                f"{profile_path} name must be kebab-case (lowercase letters, numbers, hyphens)"
            )
            continue
        if not isinstance(profile_obj, dict):
            issues.errors.append(f"{profile_path} must be an object")
            continue
        allow_endpoints_raw = _ensure_string_list(
            profile_obj.get("allow_endpoints"),
            f"{profile_path}.allow_endpoints",
            issues,
        )
        normalized_allow_endpoints: List[str] = []
        seen_allow_endpoints: Set[str] = set()
        for endpoint_index, endpoint_ref in enumerate(allow_endpoints_raw):
            endpoint_path = f"{profile_path}.allow_endpoints[{endpoint_index}]"
            endpoint_ref_normalized = endpoint_ref.strip()
            if endpoint_ref_normalized == "*":
                if endpoint_ref_normalized in seen_allow_endpoints:
                    continue
                seen_allow_endpoints.add(endpoint_ref_normalized)
                normalized_allow_endpoints.append(endpoint_ref_normalized)
                continue
            if not re.match(
                r"^[a-z0-9]+(?:-[a-z0-9]+)*\.[a-z0-9]+(?:-[a-z0-9]+)*$",
                endpoint_ref_normalized,
            ):
                issues.errors.append(
                    f"{endpoint_path} must be '*' or endpoint ref in format <service>.<endpoint> (kebab-case)"
                )
                continue
            if endpoint_ref_normalized in seen_allow_endpoints:
                continue
            seen_allow_endpoints.add(endpoint_ref_normalized)
            normalized_allow_endpoints.append(endpoint_ref_normalized)
        if "*" in normalized_allow_endpoints and len(normalized_allow_endpoints) > 1:
            issues.errors.append(
                f"{profile_path}.allow_endpoints cannot mix '*' with explicit endpoint refs"
            )
        normalized_proxy_access_profiles[profile_name] = {
            "allow_endpoints": normalized_allow_endpoints,
        }

    if not normalized_proxy_access_profiles:
        issues.errors.append("proxy_access.profiles must define at least one profile")

    if (
        proxy_access_internal_profile
        and proxy_access_internal_profile not in normalized_proxy_access_profiles
    ):
        issues.errors.append(
            "proxy_access.defaults.internal_profile must reference an existing profile"
        )
    if proxy_access_dmz_profile and proxy_access_dmz_profile not in normalized_proxy_access_profiles:
        issues.errors.append("proxy_access.defaults.dmz_profile must reference an existing profile")

    proxy_access_bindings_raw = proxy_access_cfg.get("bindings", [])
    if not isinstance(proxy_access_bindings_raw, list):
        issues.errors.append("proxy_access.bindings must be a list")
        proxy_access_bindings_raw = []

    normalized_proxy_access_bindings: List[Dict[str, Any]] = []
    known_vm_names = {vm["name"] for vm in normalized_vms}
    known_vm_group_names = {
        group_name
        for vm in normalized_vms
        for group_name in vm["ansible_groups"]
    }
    known_vlans = set(vlan_tags.keys())
    for binding_index, binding_obj in enumerate(proxy_access_bindings_raw):
        binding_path = f"proxy_access.bindings[{binding_index}]"
        if not isinstance(binding_obj, dict):
            issues.errors.append(f"{binding_path} must be an object")
            continue
        binding_profile = _ensure_non_empty_string(
            binding_obj.get("profile"),
            f"{binding_path}.profile",
            issues,
        )
        binding_profile_is_valid = (
            isinstance(binding_profile, str)
            and binding_profile in normalized_proxy_access_profiles
        )
        if (
            binding_profile
            and binding_profile not in normalized_proxy_access_profiles
        ):
            issues.errors.append(f"{binding_path}.profile references unknown profile {binding_profile}")

        match_obj = binding_obj.get("match")
        if not isinstance(match_obj, dict):
            issues.errors.append(f"{binding_path}.match must be an object")
            continue

        match_vms = _ensure_string_list(match_obj.get("vms"), f"{binding_path}.match.vms", issues)
        match_groups_raw = _ensure_string_list(
            match_obj.get("groups"),
            f"{binding_path}.match.groups",
            issues,
        )
        match_vlans = _ensure_string_list(match_obj.get("vlans"), f"{binding_path}.match.vlans", issues)
        match_groups = sorted({_slug_group_name(group_name) for group_name in match_groups_raw})
        match_vms = sorted(set(match_vms))
        match_vlans = sorted(set(match_vlans))

        if not match_vms and not match_groups and not match_vlans:
            issues.errors.append(
                f"{binding_path}.match must include at least one of: vms, groups, vlans"
            )
            continue

        unknown_vms = [vm_name for vm_name in match_vms if vm_name not in known_vm_names]
        for unknown_vm in unknown_vms:
            issues.errors.append(f"{binding_path}.match.vms references unknown VM {unknown_vm}")
        unknown_groups = [
            group_name for group_name in match_groups if group_name not in known_vm_group_names
        ]
        for unknown_group in unknown_groups:
            issues.errors.append(
                f"{binding_path}.match.groups references unknown ansible group {unknown_group}"
            )
        unknown_vlans = [vlan_name for vlan_name in match_vlans if vlan_name not in known_vlans]
        for unknown_vlan in unknown_vlans:
            issues.errors.append(f"{binding_path}.match.vlans references unknown vlan {unknown_vlan}")

        binding_rank = 1
        if match_groups:
            binding_rank = 2
        if match_vms:
            binding_rank = 3

        if binding_profile and binding_profile_is_valid:
            normalized_proxy_access_bindings.append(
                {
                    "profile": binding_profile,
                    "match": {
                        "vms": match_vms,
                        "groups": match_groups,
                        "vlans": match_vlans,
                    },
                    "rank": binding_rank,
                    "index": binding_index,
                }
            )

    available_public_endpoint_refs: Dict[str, str] = {}
    available_public_endpoint_hosts: Dict[str, str] = {}
    available_public_endpoint_types: Dict[str, str] = {}
    for service in normalized_services:
        if not service.get("enabled"):
            continue
        public_fqdn = service.get("public_fqdn")
        if not isinstance(public_fqdn, str) or not public_fqdn.strip():
            continue
        endpoint_ref = f"{service['service_name']}.{service['endpoint_name']}"
        endpoint_source = f"{service['vm_name']}({public_fqdn})"
        existing_source = available_public_endpoint_refs.get(endpoint_ref)
        if existing_source is not None and existing_source != endpoint_source:
            issues.errors.append(
                f"proxy_access endpoint ref {endpoint_ref} is ambiguous: {existing_source} and {endpoint_source}"
            )
            continue
        available_public_endpoint_refs[endpoint_ref] = endpoint_source
        available_public_endpoint_hosts[endpoint_ref] = public_fqdn
        available_public_endpoint_types[endpoint_ref] = str(service.get("service_type", ""))

    for helm_proxy in normalized_helm_proxies:
        proxy_name = helm_proxy["name"]
        repository_name = helm_proxy["repository_name"]
        endpoint_ref = f"nexus.{proxy_name}"
        endpoint_candidates = [
            service
            for service in normalized_services
            if service["service_name"] == "nexus"
            and service["endpoint_name"] == proxy_name
            and service["enabled"]
        ]
        if not endpoint_candidates:
            issues.errors.append(
                f"nexus.helm_proxies entry '{proxy_name}' must have a matching enabled nexus.{proxy_name} endpoint"
            )
            continue
        if len(endpoint_candidates) > 1:
            issues.errors.append(
                f"nexus.helm_proxies entry '{proxy_name}' resolves to multiple enabled nexus.{proxy_name} endpoints"
            )
            continue
        if endpoint_ref not in available_public_endpoint_refs:
            issues.errors.append(
                f"nexus.helm_proxies entry '{proxy_name}' matching endpoint must define public_fqdn"
            )
            continue

        helm_endpoint = endpoint_candidates[0]
        traefik_cfg = {}
        params_obj = helm_endpoint.get("params", {})
        if isinstance(params_obj, dict):
            traefik_value = params_obj.get("traefik", {})
            if isinstance(traefik_value, dict):
                traefik_cfg = traefik_value
        expected_add_prefix = f"/repository/{repository_name}"
        add_prefix_value = traefik_cfg.get("add_prefix")
        if not isinstance(add_prefix_value, str) or add_prefix_value.strip() != expected_add_prefix:
            issues.errors.append(
                f"nexus.helm_proxies entry '{proxy_name}' endpoint add_prefix must be {expected_add_prefix}"
            )

    pip_endpoint_candidates = [
        service
        for service in normalized_services
        if service["service_name"] == "nexus" and service["endpoint_name"] == "pip" and service["enabled"]
    ]
    if not pip_endpoint_candidates:
        issues.errors.append("nexus.pip_proxy must have a matching enabled nexus.pip endpoint")
    elif len(pip_endpoint_candidates) > 1:
        issues.errors.append("nexus.pip_proxy resolves to multiple enabled nexus.pip endpoints")
    elif "nexus.pip" not in available_public_endpoint_refs:
        issues.errors.append("nexus.pip_proxy matching endpoint must define public_fqdn")
    else:
        pip_endpoint = pip_endpoint_candidates[0]
        traefik_cfg = {}
        params_obj = pip_endpoint.get("params", {})
        if isinstance(params_obj, dict):
            traefik_value = params_obj.get("traefik", {})
            if isinstance(traefik_value, dict):
                traefik_cfg = traefik_value
        expected_add_prefix = f"/repository/{pip_proxy_repository_name}"
        add_prefix_value = traefik_cfg.get("add_prefix")
        if not isinstance(add_prefix_value, str) or add_prefix_value.strip() != expected_add_prefix:
            issues.errors.append(f"nexus.pip_proxy endpoint add_prefix must be {expected_add_prefix}")

    for profile_name, profile_obj in normalized_proxy_access_profiles.items():
        allow_endpoints = profile_obj.get("allow_endpoints", [])
        for endpoint_ref in allow_endpoints:
            if endpoint_ref == "*":
                continue
            if endpoint_ref not in available_public_endpoint_refs:
                issues.errors.append(
                    f"proxy_access.profiles.{profile_name}.allow_endpoints references unknown endpoint {endpoint_ref}"
                )

    internal_policy_profile_names: Set[str] = set()
    if isinstance(proxy_access_internal_profile, str):
        internal_policy_profile_names.add(proxy_access_internal_profile)
    for binding in normalized_proxy_access_bindings:
        profile_name = binding.get("profile")
        if isinstance(profile_name, str) and profile_name:
            internal_policy_profile_names.add(profile_name)

    for profile_name in sorted(internal_policy_profile_names):
        profile_obj = normalized_proxy_access_profiles.get(profile_name, {})
        for endpoint_ref in profile_obj.get("allow_endpoints", []):
            if endpoint_ref == "*":
                continue
            endpoint_type = available_public_endpoint_types.get(endpoint_ref)
            if endpoint_type and endpoint_type != "internal":
                issues.errors.append(
                    f"proxy_access profile '{profile_name}' is used for internal policy and cannot reference non-internal endpoint {endpoint_ref}"
                )

    dmz_profile_obj = normalized_proxy_access_profiles.get(proxy_access_dmz_profile or "", {})
    for endpoint_ref in dmz_profile_obj.get("allow_endpoints", []):
        if endpoint_ref == "*":
            continue
        endpoint_type = available_public_endpoint_types.get(endpoint_ref)
        if endpoint_type and endpoint_type != "dmz":
            issues.errors.append(
                f"proxy_access.defaults.dmz_profile '{proxy_access_dmz_profile}' cannot reference non-dmz endpoint {endpoint_ref}"
            )

    k8s_cluster_nodes = sorted(
        vm["name"] for vm in normalized_vms if "k8s_cluster" in vm["ansible_groups"]
    )
    k8s_control_plane_nodes = sorted(
        vm["name"] for vm in normalized_vms if "k8s_control_plane" in vm["ansible_groups"]
    )
    k8s_worker_nodes = sorted(
        vm["name"] for vm in normalized_vms if "k8s_worker" in vm["ansible_groups"]
    )
    required_k8s_groups = {"k8s_cluster", "k8s_control_plane", "k8s_worker"}
    missing_k8s_groups = sorted(required_k8s_groups - known_vm_group_names)
    if missing_k8s_groups:
        issues.errors.append(
            "Missing required kubespray ansible groups: " + ", ".join(missing_k8s_groups)
        )
    if not k8s_control_plane_nodes:
        issues.errors.append("Kubespray install requires at least one VM in k8s_control_plane group")
    if not k8s_worker_nodes:
        issues.errors.append("Kubespray install requires at least one VM in k8s_worker group")

    resolved_kubespray_group_vars_overrides = normalized_kubespray_group_vars_overrides

    proxy_access_effective_vm_profile: Dict[str, Dict[str, Any]] = {}
    for vm in normalized_vms:
        winning_binding_profile: str | None = None
        winning_binding_rank = -1
        winning_binding_index = -1
        vm_groups = set(vm["ansible_groups"])
        vm_vlan_name = vm["vlan_name"]
        vm_name = vm["name"]
        for binding in normalized_proxy_access_bindings:
            match = binding["match"]
            if match["vms"] and vm_name not in match["vms"]:
                continue
            if match["groups"] and vm_groups.isdisjoint(match["groups"]):
                continue
            if match["vlans"] and vm_vlan_name not in match["vlans"]:
                continue
            binding_rank = int(binding["rank"])
            binding_index = int(binding["index"])
            if (
                binding_rank > winning_binding_rank
                or (
                    binding_rank == winning_binding_rank
                    and binding_index > winning_binding_index
                )
            ):
                winning_binding_profile = binding["profile"]
                winning_binding_rank = binding_rank
                winning_binding_index = binding_index

        # Bindings are internal-only. DMZ always uses the global defaults.dmz_profile.
        effective_internal_profile = winning_binding_profile or proxy_access_internal_profile
        effective_dmz_profile = proxy_access_dmz_profile
        proxy_access_effective_vm_profile[vm_name] = {
            "binding_profile": winning_binding_profile,
            "internal_binding_profile": winning_binding_profile,
            "internal_profile": effective_internal_profile,
            "dmz_profile": effective_dmz_profile,
        }

    proxy_access_endpoint_source_cidrs: Dict[str, List[str]] = {}
    internal_ingress_allowed_source_cidrs_set: Set[str] = set()
    wireguard_source_cidr = admin_vpn_cfg.get("interface_subnet")
    wireguard_forward_enabled = bool(admin_vpn_cfg.get("forward_allow_any", True))
    for service in normalized_services:
        allowed_sources: Set[str] = set()
        public_fqdn = service.get("public_fqdn")
        if service.get("enabled") and isinstance(public_fqdn, str) and public_fqdn.strip():
            endpoint_ref = f"{service['service_name']}.{service['endpoint_name']}"
            service_type = service.get("service_type")
            if service_type == "internal":
                for vm in normalized_vms:
                    effective_profile_cfg = proxy_access_effective_vm_profile.get(vm["name"], {})
                    profile_name = effective_profile_cfg.get("internal_profile")
                    profile_obj = normalized_proxy_access_profiles.get(profile_name or "", {})
                    allow_endpoints = profile_obj.get("allow_endpoints", [])
                    if "*" in allow_endpoints or endpoint_ref in allow_endpoints:
                        allowed_sources.add(f"{vm['ip']}/32")
            elif service_type == "dmz":
                dmz_profile_obj = normalized_proxy_access_profiles.get(proxy_access_dmz_profile or "", {})
                dmz_allow_endpoints = dmz_profile_obj.get("allow_endpoints", [])
                if "*" not in dmz_allow_endpoints:
                    for vm in normalized_vms:
                        if endpoint_ref in dmz_allow_endpoints:
                            allowed_sources.add(f"{vm['ip']}/32")
                    # DMZ global profile can intentionally deny by not listing endpoint refs.
                    if endpoint_ref not in dmz_allow_endpoints:
                        allowed_sources.add("127.255.255.255/32")
            if (
                service_type == "internal"
                and proxy_access_wireguard_always_allow
                and wireguard_forward_enabled
                and isinstance(wireguard_source_cidr, str)
                and wireguard_source_cidr
            ):
                allowed_sources.add(wireguard_source_cidr)
            ordered_sources = sorted(allowed_sources)
            if ordered_sources:
                proxy_access_endpoint_source_cidrs[endpoint_ref] = ordered_sources
                service["allowed_source_cidrs"] = ordered_sources
                if service_type == "internal":
                    internal_ingress_allowed_source_cidrs_set.update(ordered_sources)
            else:
                service.pop("allowed_source_cidrs", None)
        else:
            service.pop("allowed_source_cidrs", None)

    internal_ingress_allowed_source_cidrs = sorted(internal_ingress_allowed_source_cidrs_set)

    kubespray_files_repo_host: str | None = None
    kubespray_files_repo_name: str | None = None
    kubespray_files_target_port: int | None = None
    if kubespray_files_endpoint_name:
        kubespray_endpoint_candidates = [
            service
            for service in normalized_services
            if service["service_name"] == "nexus"
            and service["endpoint_name"] == kubespray_files_endpoint_name
            and service["enabled"]
        ]
        if not kubespray_endpoint_candidates:
            issues.errors.append(
                f"kubespray.offline.files_endpoint_name '{kubespray_files_endpoint_name}' does not resolve to an enabled nexus endpoint"
            )
        elif len(kubespray_endpoint_candidates) > 1:
            issues.errors.append(
                f"kubespray.offline.files_endpoint_name '{kubespray_files_endpoint_name}' resolves to multiple enabled nexus endpoints"
            )
        else:
            kubespray_endpoint = kubespray_endpoint_candidates[0]
            public_fqdn = kubespray_endpoint.get("public_fqdn")
            if not isinstance(public_fqdn, str) or not public_fqdn.strip():
                issues.errors.append(
                    f"nexus endpoint '{kubespray_files_endpoint_name}' must define public_fqdn"
                )
            else:
                kubespray_files_repo_host = public_fqdn
            target_port = kubespray_endpoint.get("target_port")
            if not isinstance(target_port, int) or not (1 <= target_port <= 65535):
                issues.errors.append(
                    f"nexus endpoint '{kubespray_files_endpoint_name}' must define target_port in range 1..65535"
                )
            else:
                kubespray_files_target_port = target_port
            traefik_cfg = {}
            params_obj = kubespray_endpoint.get("params", {})
            if isinstance(params_obj, dict):
                traefik_value = params_obj.get("traefik", {})
                if isinstance(traefik_value, dict):
                    traefik_cfg = traefik_value
            add_prefix_value = traefik_cfg.get("add_prefix")
            if not isinstance(add_prefix_value, str) or not add_prefix_value.strip():
                issues.errors.append(
                    f"nexus endpoint '{kubespray_files_endpoint_name}' must set params.traefik.add_prefix"
                )
            else:
                add_prefix = add_prefix_value.strip()
                add_prefix_match = re.match(
                    r"^/repository/([a-z0-9]+(?:-[a-z0-9]+)*)/?$",
                    add_prefix,
                )
                if not add_prefix_match:
                    issues.errors.append(
                        f"nexus endpoint '{kubespray_files_endpoint_name}' params.traefik.add_prefix must match /repository/<kebab-repo-name>"
                    )
                else:
                    kubespray_files_repo_name = add_prefix_match.group(1)
                    if kubespray_files_repo_name not in normalized_raw_hosted_repositories:
                        issues.errors.append(
                            f"nexus endpoint '{kubespray_files_endpoint_name}' add_prefix repository '{kubespray_files_repo_name}' is not present in nexus.raw_hosted_repositories"
                        )

    if issues.has_issues():
        raise ConfigValidationError(issues)

    return {
        "app_name": app_name,
        "dns": {
            "zones": dns_zones,
        },
        "proxy_access": {
            "defaults": {
                "internal_profile": proxy_access_internal_profile,
                "dmz_profile": proxy_access_dmz_profile,
                "wireguard_always_allow": proxy_access_wireguard_always_allow,
            },
            "profiles": normalized_proxy_access_profiles,
            "bindings": [
                {
                    "profile": binding["profile"],
                    "match": binding["match"],
                }
                for binding in normalized_proxy_access_bindings
            ],
        },
        "runtime": {
            "required_env": required_env,
        },
        "nexus": {
            "apt_proxy": {
                "repository_name": apt_proxy_repository_name,
                "remote_url": apt_proxy_remote_url,
                "distribution": apt_distribution,
            },
            "pip_proxy": {
                "repository_name": pip_proxy_repository_name,
                "remote_url": pip_proxy_remote_url,
            },
            "raw_hosted_repositories": normalized_raw_hosted_repositories,
            "docker_proxies": normalized_docker_proxies,
            "helm_proxies": normalized_helm_proxies,
        },
        "gitlab": {
            "managed_groups": normalized_gitlab_managed_groups,
            "gitops": {
                "username": gitlab_gitops_username,
                "password": gitlab_gitops_password,
                "email": gitlab_gitops_email,
                "name": gitlab_gitops_name,
                "source_path": gitlab_gitops_source_path,
                "project_group_id": gitlab_gitops_project_group_id,
                "project_visibility": gitlab_gitops_project_visibility,
                "bootstrap": {
                    "revision": gitlab_gitops_bootstrap_revision,
                    "argocd_project_name": gitlab_gitops_bootstrap_argocd_project_name,
                    "argocd_chart_path": gitlab_gitops_bootstrap_argocd_chart_path,
                    "argocd_application_manifest_path": gitlab_gitops_bootstrap_argocd_application_manifest_path,
                    "platform_applicationset_manifest_path": gitlab_gitops_bootstrap_platform_applicationset_manifest_path,
                    "argocd_repo_creds_secret_name": gitlab_gitops_bootstrap_argocd_repo_creds_secret_name,
                    "prometheus_crds_repository_url": gitlab_gitops_bootstrap_prometheus_crds_repository_url,
                    "traefik_crds_repository_url": gitlab_gitops_bootstrap_traefik_crds_repository_url,
                },
                "projects": normalized_gitops_projects,
                "deploy_token": {
                    "name": gitlab_gitops_deploy_token_name,
                    "username": gitlab_gitops_deploy_token_username,
                    "scopes": gitlab_gitops_deploy_token_scopes,
                },
            },
            "terraform": {
                "token_name": gitlab_terraform_token_name,
            },
        },
        "kubespray": {
            "offline": {
                "submodule_path": kubespray_submodule_path,
                "files_list_relative_path": kubespray_files_list_relative_path,
                "files_endpoint_name": kubespray_files_endpoint_name,
                "target_arch": kubespray_target_arch,
                "files_repo_host": kubespray_files_repo_host,
                "files_raw_repository_name": kubespray_files_repo_name,
                "files_target_port": kubespray_files_target_port,
            }
        },
        "kubespray_config": {
            "group_vars_source_dir": kubespray_group_vars_source_dir,
            "group_vars_overrides": normalized_kubespray_group_vars_overrides,
            "group_vars_overrides_resolved": resolved_kubespray_group_vars_overrides,
        },
        "proxmox": proxmox,
        "defaults": {
            **defaults,
            "disks": disks,
            "ssh_keys": ssh_keys,
            "bootstrap_dns_servers": bootstrap_dns_servers,
            "client_apt_mirror_uri": client_apt_mirror_uri,
            "client_docker_mirror_uri": client_docker_mirror_uri,
            "client_pip_index_url": client_pip_index_url,
        },
        "networking": {
            "bridges": bridges,
            "vlan_tags": vlan_tags,
            "internet_enabled_vlans": internet_enabled_vlans,
            "vlans": [
                {
                    "name": vlan_name,
                    "group": _slug_group_name(vlan_name),
                    "tag": vlan_tags[vlan_name],
                    "subnet": f"192.168.{vlan_tags[vlan_name]}.0/24",
                    "gateway": f"192.168.{vlan_tags[vlan_name]}.1",
                    "gateway_cidr": f"192.168.{vlan_tags[vlan_name]}.1/24",
                    # RouterOS VLAN interface names are the exact segment names.
                    "interface_name": vlan_name,
                }
                for vlan_name in sorted(vlan_tags.keys(), key=lambda key: vlan_tags[key])
            ],
        },
        "routeros": routeros,
        "services": normalized_services,
        "proxy_access_effective_vm_profile": proxy_access_effective_vm_profile,
        "proxy_access_endpoint_source_cidrs": proxy_access_endpoint_source_cidrs,
        "internal_ingress_allowed_source_cidrs": internal_ingress_allowed_source_cidrs,
        "dns_records": dns_records,
        "bind9_zones": bind9_zones,
        "vmid": {
            "starting_vm_id": starting_vm_id,
            "block_size": block_size,
            "vlan_multiplier": vlan_multiplier,
            "router_vmid": router_vmid,
        },
        "vms": normalized_vms,
        "core_vms": core_vms,
        "segmented_vms": segmented_vms,
        "bind9_ip": bind9_ip,
    }


def to_pretty_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, indent=2, sort_keys=True)
