#!/usr/bin/env python3
"""Shared config loading, validation, and normalization for homelab automation."""

from __future__ import annotations

import ipaddress
import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple

from env_loader import load_env_file, merged_env, render_env_templates
from simple_yaml import YamlParseError, safe_load

REQUIRED_VLANS = [
    "k8s",
    "dmz",
    "infra",
    "media",
    "storage",
    "standalone-apps",
    "internal-ingress",
]

REQUIRED_CONFIG_FILES = [
    "app.yaml",
    "defaults.yaml",
    "proxmox.yaml",
    "networking.yaml",
    "routeros.yaml",
    "vmid.yaml",
    "vms.yaml",
]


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

    return merged, env_values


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


def _slug_group_name(raw: str) -> str:
    return raw.replace("-", "_")


def validate_and_normalize(config: Dict[str, Any], env_values: Dict[str, str]) -> Dict[str, Any]:
    issues = ValidationIssues()

    required_top = [
        "domain",
        "runtime",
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

    domain = _ensure_non_empty_string(config.get("domain"), "domain", issues)

    runtime = _get(config, ["runtime"], issues) or {}
    required_env = _ensure_string_list(runtime.get("required_env"), "runtime.required_env", issues)
    for env_name in required_env:
        if env_name not in env_values or str(env_values.get(env_name, "")).strip() == "":
            issues.missing_env_vars.append(env_name)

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
    _ensure_non_empty_string(_get(config, ["defaults", "docker_base_dir"], issues), "defaults.docker_base_dir", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "data_dir_suffix"], issues), "defaults.data_dir_suffix", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "efi_storage"], issues), "defaults.efi_storage", issues)
    _ensure_non_empty_string(_get(config, ["defaults", "cloudinit_storage"], issues), "defaults.cloudinit_storage", issues)

    sudo_user_password_env = defaults.get("sudo_user_password_env")
    if isinstance(sudo_user_password_env, str):
        if sudo_user_password_env not in env_values or str(env_values.get(sudo_user_password_env, "")).strip() == "":
            issues.missing_env_vars.append(sudo_user_password_env)

    ssh_keys = _ensure_string_list(_get(config, ["defaults", "ssh_keys"], issues), "defaults.ssh_keys", issues)
    bootstrap_dns_servers = _ensure_string_list(
        _get(config, ["defaults", "bootstrap_dns_servers"], issues),
        "defaults.bootstrap_dns_servers",
        issues,
    )

    disks = _get(config, ["defaults", "disks"], issues)
    if not isinstance(disks, dict):
        issues.errors.append("defaults.disks must be an object")
        disks = {}

    for profile in ["local_lvm", "vm_drives", "hdd_tank"]:
        if profile not in disks:
            issues.missing_fields.append(f"defaults.disks.{profile}")
            continue
        profile_obj = disks[profile]
        if not isinstance(profile_obj, dict):
            issues.errors.append(f"defaults.disks.{profile} must be an object")
            continue
        _ensure_non_empty_string(profile_obj.get("storage_pool"), f"defaults.disks.{profile}.storage_pool", issues)
        _ensure_bool(profile_obj.get("is_ssd"), f"defaults.disks.{profile}.is_ssd", issues)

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

    routeros = _get(config, ["routeros"], issues) or {}
    for field in [
        "vm_name",
        "description",
        "cpu",
        "memory",
        "disk_storage",
        "disk_size",
        "initial_host_ip",
        "static_host_ip",
        "wan_static_cidr",
        "wan_gateway",
        "wan_interface_name",
        "lan_interface_name",
        "lan_bridge_name",
        "username",
        "password_env",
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
    _ensure_non_empty_string(routeros.get("initial_host_ip"), "routeros.initial_host_ip", issues)
    static_host_ip = _ensure_non_empty_string(routeros.get("static_host_ip"), "routeros.static_host_ip", issues)
    wan_static_cidr = _ensure_non_empty_string(routeros.get("wan_static_cidr"), "routeros.wan_static_cidr", issues)
    _ensure_non_empty_string(routeros.get("wan_gateway"), "routeros.wan_gateway", issues)
    _ensure_non_empty_string(routeros.get("wan_interface_name"), "routeros.wan_interface_name", issues)
    _ensure_non_empty_string(routeros.get("lan_interface_name"), "routeros.lan_interface_name", issues)
    _ensure_non_empty_string(routeros.get("lan_bridge_name"), "routeros.lan_bridge_name", issues)
    _ensure_non_empty_string(routeros.get("username"), "routeros.username", issues)
    _ensure_bool(routeros.get("insecure"), "routeros.insecure", issues)

    routeros_password_env = _ensure_non_empty_string(routeros.get("password_env"), "routeros.password_env", issues)
    if routeros_password_env and (
        routeros_password_env not in env_values or str(env_values.get(routeros_password_env, "")).strip() == ""
    ):
        issues.missing_env_vars.append(routeros_password_env)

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

            disk_profile = vm.get("disk_profile", "vm_drives")
            if isinstance(disk_profile, str):
                if disk_profile not in disks:
                    issues.errors.append(
                        f"{vm_path}.disk_profile {disk_profile} does not exist in defaults.disks"
                    )
            else:
                issues.errors.append(f"{vm_path}.disk_profile must be a string")
                disk_profile = "vm_drives"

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
                        "disk_profile": disk_profile,
                        "ansible_groups": [_slug_group_name(group) for group in ansible_groups],
                    }
                )

    if issues.has_issues():
        raise ConfigValidationError(issues)

    normalized_vms.sort(key=lambda item: (item["vmid"], item["name"]))

    core_vms = [vm for vm in normalized_vms if vm["is_core"]]
    segmented_vms = [vm for vm in normalized_vms if not vm["is_core"]]
    if not core_vms:
        issues.errors.append("At least one VM must be marked is_core: true")
    if issues.has_issues():
        raise ConfigValidationError(issues)

    bind9_ip = next((vm["ip"] for vm in normalized_vms if vm["name"] == "bind9"), None)

    return {
        "domain": domain,
        "runtime": {
            "required_env": required_env,
        },
        "proxmox": proxmox,
        "defaults": {
            **defaults,
            "ssh_keys": ssh_keys,
            "bootstrap_dns_servers": bootstrap_dns_servers,
        },
        "networking": {
            "bridges": bridges,
            "vlan_tags": vlan_tags,
            "vlans": [
                {
                    "name": vlan_name,
                    "group": _slug_group_name(vlan_name),
                    "tag": vlan_tags[vlan_name],
                    "subnet": f"192.168.{vlan_tags[vlan_name]}.0/24",
                    "gateway": f"192.168.{vlan_tags[vlan_name]}.1",
                    "gateway_cidr": f"192.168.{vlan_tags[vlan_name]}.1/24",
                    "interface_name": f"vlan{vlan_tags[vlan_name]}-{_slug_group_name(vlan_name)}",
                }
                for vlan_name in sorted(vlan_tags.keys(), key=lambda key: vlan_tags[key])
            ],
        },
        "routeros": routeros,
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
