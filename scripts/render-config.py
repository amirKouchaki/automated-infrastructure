#!/usr/bin/env python3
"""Render generated artifacts from config/*.yaml + .env."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

from config_engine import ConfigValidationError, load_config_bundle, validate_and_normalize
from simple_yaml import safe_dump


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Render generated config artifacts")
    parser.add_argument(
        "--config-dir",
        default="config",
        help="Path to config directory (default: config)",
    )
    parser.add_argument(
        "--env-file",
        default=".env",
        help="Path to env file relative to repo root (default: .env)",
    )
    return parser.parse_args()


def write_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")


def write_yaml(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(safe_dump(data, sort_keys=False))


def build_proxmox_auth_vars(proxmox: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "proxmox_credential_source": proxmox["credential_source"],
    }


def _resolve_client_mirror_uri(normalized: Dict[str, Any], endpoint_name: str, scheme: str) -> str:
    candidates = sorted(
        {
            f"{scheme}://{service['public_fqdn']}"
            for service in normalized["services"]
            if service.get("enabled")
            and service.get("service_name") == "nexus"
            and service.get("endpoint_name") == endpoint_name
            and isinstance(service.get("public_fqdn"), str)
            and service.get("public_fqdn", "").strip()
        }
    )
    if not candidates:
        raise ValueError(
            f"Missing enabled nexus.{endpoint_name} public endpoint; cannot derive client {endpoint_name} mirror URI."
        )
    if len(candidates) > 1:
        raise ValueError(
            f"Multiple enabled nexus.{endpoint_name} public endpoints found: {', '.join(candidates)}"
        )
    return candidates[0]


def _resolve_nexus_url(normalized: Dict[str, Any]) -> str:
    public_candidates = sorted(
        {
            service["public_fqdn"]
            for service in normalized["services"]
            if service.get("enabled")
            and service.get("service_name") == "nexus"
            and service.get("endpoint_name") == "ui"
            and isinstance(service.get("public_fqdn"), str)
            and service.get("public_fqdn", "").strip()
        }
    )
    if len(public_candidates) > 1:
        raise ValueError(
            f"Multiple enabled nexus.ui public endpoints found: {', '.join(public_candidates)}"
        )
    if len(public_candidates) == 1:
        return f"https://{public_candidates[0]}"

    local_candidates = sorted(
        {
            service["local_fqdn"]
            for service in normalized["services"]
            if service.get("enabled")
            and service.get("service_name") == "nexus"
            and service.get("endpoint_name") == "ui"
            and isinstance(service.get("local_fqdn"), str)
            and service.get("local_fqdn", "").strip()
        }
    )
    if len(local_candidates) > 1:
        raise ValueError(
            f"Multiple enabled nexus.ui local endpoints found: {', '.join(local_candidates)}"
        )
    if len(local_candidates) == 1:
        return f"https://{local_candidates[0]}"

    raise ValueError(
        "Missing enabled nexus.ui endpoint with a public_fqdn or local_fqdn; cannot derive nexus_url."
    )


def _resolve_gitlab_base_url(normalized: Dict[str, Any]) -> str:
    public_candidates = sorted(
        {
            service["public_fqdn"]
            for service in normalized["services"]
            if service.get("enabled")
            and service.get("service_name") == "gitlab"
            and service.get("endpoint_name") == "ui"
            and isinstance(service.get("public_fqdn"), str)
            and service.get("public_fqdn", "").strip()
        }
    )
    if len(public_candidates) > 1:
        raise ValueError(
            f"Multiple enabled gitlab.ui public endpoints found: {', '.join(public_candidates)}"
        )
    if len(public_candidates) == 1:
        return f"https://{public_candidates[0]}"

    local_candidates = sorted(
        {
            service["local_fqdn"]
            for service in normalized["services"]
            if service.get("enabled")
            and service.get("service_name") == "gitlab"
            and service.get("endpoint_name") == "ui"
            and isinstance(service.get("local_fqdn"), str)
            and service.get("local_fqdn", "").strip()
        }
    )
    if len(local_candidates) > 1:
        raise ValueError(
            f"Multiple enabled gitlab.ui local endpoints found: {', '.join(local_candidates)}"
        )
    if len(local_candidates) == 1:
        return f"https://{local_candidates[0]}"

    raise ValueError(
        "Missing enabled gitlab.ui endpoint with a public_fqdn or local_fqdn; cannot derive gitlab_base_url."
    )


def build_inventory(normalized: Dict[str, Any]) -> Dict[str, Any]:
    hosts = normalized["vms"]
    ansible_user = normalized["defaults"]["sudo_user"]
    host_names = {vm["name"] for vm in hosts}
    inventory: Dict[str, Any] = {
        "all": {
            "children": {},
        }
    }

    children = inventory["all"]["children"]

    for vm in hosts:
        vm_name = vm["name"]
        host_vars = {
            "ansible_host": vm["ip"],
            "ansible_user": ansible_user,
        }

        vlan_group = vm["vlan_group"]
        children.setdefault(vlan_group, {"hosts": {}})
        children[vlan_group]["hosts"][vm_name] = host_vars

        for group_name in vm["ansible_groups"]:
            # Avoid Ansible warning: "Found both group and host with same name".
            if group_name in host_names:
                continue
            children.setdefault(group_name, {"hosts": {}})
            children[group_name]["hosts"][vm_name] = host_vars

    linux_hosts = {
        vm["name"]: {
            "ansible_host": vm["ip"],
            "ansible_user": ansible_user,
        }
        for vm in hosts
    }
    children["linux_servers"] = {"hosts": linux_hosts}

    reverse_proxy_hosts = {
        vm["name"]: {
            "ansible_host": vm["ip"],
            "ansible_user": ansible_user,
        }
        for vm in hosts
        if vm["name"] in {"dmz-rp-1", "internal-proxy-1"}
        or "reverse_proxy" in vm["ansible_groups"]
    }
    children["reverse_proxy"] = {"hosts": reverse_proxy_hosts}

    for group_name in sorted(children.keys()):
        host_map = children[group_name].get("hosts", {})
        children[group_name]["hosts"] = dict(sorted(host_map.items(), key=lambda item: item[0]))

    inventory["all"]["children"] = dict(sorted(children.items(), key=lambda item: item[0]))
    return inventory


def build_group_vars(normalized: Dict[str, Any]) -> Dict[str, Any]:
    defaults = normalized["defaults"]
    client_apt_mirror_uri = _resolve_client_mirror_uri(normalized, "apt", "https")
    client_docker_mirror_uri = _resolve_client_mirror_uri(normalized, "docker", "https")
    output = {
        "data_dir_suffix": defaults["data_dir_suffix"],
        "services": normalized["services"],
        "gitlab": normalized["gitlab"],
        "dns_records": normalized["dns_records"],
        "bind9_zones": normalized["bind9_zones"],
        "client_apt_mirror_uri": client_apt_mirror_uri,
        "client_docker_mirror_uri": client_docker_mirror_uri,
        "proxy_access_effective_vm_profile": normalized["proxy_access_effective_vm_profile"],
        "proxy_access_endpoint_source_cidrs": normalized["proxy_access_endpoint_source_cidrs"],
    }
    if normalized.get("bind9_ip"):
        output["dns_server_ip"] = normalized["bind9_ip"]
    return output


def main() -> int:
    args = parse_args()
    repo_root = Path(__file__).resolve().parents[1]

    try:
        raw, env_values = load_config_bundle(
            repo_root,
            config_dir=args.config_dir,
            env_file=args.env_file,
        )
        normalized = validate_and_normalize(raw, env_values)
        rendered_group_vars = build_group_vars(normalized)
    except (FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1
    except ConfigValidationError as err:
        print(err.format_message(), file=sys.stderr)
        return 1

    proxmox = normalized["proxmox"]
    defaults = normalized["defaults"]
    networking = normalized["networking"]
    routeros = normalized["routeros"]
    nexus = normalized["nexus"]

    common_proxmox = {
        "proxmox_api_url": proxmox["host_url"],
        "proxmox_user": proxmox["user"],
        "proxmox_insecure": proxmox["insecure"],
        **build_proxmox_auth_vars(proxmox),
    }

    router_vm_tfvars = {
        **common_proxmox,
        "app_name": normalized["app_name"],
        "target_node": defaults["target_node"],
        "chr_template": defaults["chr_template"],
        "router_name": routeros["vm_name"],
        "router_description": routeros["description"],
        "router_cpu": routeros["cpu"],
        "router_memory": routeros["memory"],
        "router_disk_storage": routeros["disk_storage"],
        "router_disk_size": routeros["disk_size"],
        "router_vmid": normalized["vmid"]["router_vmid"],
        "wan_bridge": networking["bridges"]["wan"],
        "lan_bridge": networking["bridges"]["lan"],
        "wan_gateway": routeros["wan_gateway"],
        "router_initial_host_ip": routeros["initial_host_ip"],
        "router_static_host_ip": routeros["static_host_ip"],
    }

    vlan_defs = {
        vlan["name"]: {
            "name": vlan["name"],
            "tag": vlan["tag"],
            "subnet": vlan["subnet"],
            "gateway": vlan["gateway"],
            "gateway_cidr": vlan["gateway_cidr"],
            "interface_name": vlan["interface_name"],
        }
        for vlan in networking["vlans"]
    }
    bind9_ip = normalized.get("bind9_ip")
    if not bind9_ip:
        print(
            "ERROR: bind9 VM/IP not found; admin VPN DNS is fixed to bind9",
            file=sys.stderr,
        )
        return 1

    router_config_tfvars = {
        "routeros_host": routeros["static_host_ip"],
        "routeros_initial_host": routeros["initial_host_ip"],
        "routeros_scheme": routeros["provider_scheme"],
        "routeros_port": routeros["provider_port"],
        "routeros_username": routeros["username"],
        "routeros_insecure": routeros["insecure"],
        "internet_enabled_vlans": networking["internet_enabled_vlans"],
        "external_vpn_routing_enabled": routeros["external_vpn"]["routing_enabled"],
        "external_vpn_interface_name": routeros["external_vpn"]["interface_name"],
        "vpn_routing_table_name": routeros["external_vpn"]["routing_table"],
        "l2tp_server": routeros["external_vpn"]["l2tp_server"],
        "l2tp_user": routeros["external_vpn"]["l2tp_user"],
        "l2tp_password": routeros["external_vpn"]["l2tp_password"],
        "l2tp_shared_secret": routeros["external_vpn"]["l2tp_shared_secret"],
        "iran_cidrs": routeros["external_vpn"]["iran_cidrs"],
        "http_destination_ports": routeros["external_vpn"]["http_destination_ports"],
        "wireguard_admin_interface_name": routeros["admin_vpn"]["interface_name"],
        "wireguard_admin_interface_cidr": routeros["admin_vpn"]["interface_cidr"],
        "wireguard_admin_interface_subnet": routeros["admin_vpn"]["interface_subnet"],
        "wireguard_admin_peer_name": routeros["admin_vpn"]["peer_name"],
        "wireguard_admin_client_cidr": routeros["admin_vpn"]["client_cidr"],
        "wireguard_admin_server_private_key": routeros["admin_vpn"]["server_private_key"],
        "wireguard_admin_server_public_key": routeros["admin_vpn"]["server_public_key"],
        "wireguard_admin_client_private_key": routeros["admin_vpn"]["client_private_key"],
        "wireguard_admin_client_public_key": routeros["admin_vpn"]["client_public_key"],
        "wireguard_admin_dns_server": bind9_ip,
        "wireguard_admin_client_allowed_ips": routeros["admin_vpn"]["client_allowed_ips"],
        "wireguard_admin_config_output_path": routeros["admin_vpn"]["config_output_path"],
        "forward_allow_admin_vpn_any": routeros["admin_vpn"]["forward_allow_any"],
        "wan_interface_name": routeros["wan_interface_name"],
        "lan_interface_name": routeros["lan_interface_name"],
        "lan_bridge_name": routeros["lan_bridge_name"],
        "wan_static_cidr": routeros["wan_static_cidr"],
        "wan_gateway": routeros["wan_gateway"],
        "vlan_definitions": vlan_defs,
    }

    vm_base = {
        **common_proxmox,
        "target_node": defaults["target_node"],
        "linux_template": defaults["linux_template"],
        "network_bridge": networking["bridges"]["lan"],
        "sudo_user": defaults["sudo_user"],
        "ssh_keys": defaults["ssh_keys"],
        "disk_profiles": defaults["disks"],
        "default_dns_servers": defaults["bootstrap_dns_servers"],
        "bind9_dns_server": bind9_ip,
    }

    core_vms_with_dns_policy: List[Dict[str, Any]] = []
    for vm in normalized["core_vms"]:
        vm_entry: Dict[str, Any] = dict(vm)
        if "reverse_proxy" in vm_entry.get("ansible_groups", []):
            # Proxy core VMs must resolve local_fqdn backends through bind9.
            vm_entry["dns_servers"] = [bind9_ip]
        core_vms_with_dns_policy.append(vm_entry)

    core_vms_tfvars = {
        **vm_base,
        "vms": core_vms_with_dns_policy,
    }

    segmented_vms_tfvars = {
        **vm_base,
        "vms": normalized["segmented_vms"],
    }

    nexus_url = _resolve_nexus_url(normalized)
    nexus_config_tfvars = {
        "nexus_url": nexus_url,
        "apt_proxy_repository_name": nexus["apt_proxy"]["repository_name"],
        "apt_proxy_remote_url": nexus["apt_proxy"]["remote_url"],
        "apt_distribution": nexus["apt_proxy"]["distribution"],
        "raw_hosted_repositories": nexus["raw_hosted_repositories"],
        "docker_proxies": nexus["docker_proxies"],
        "helm_proxies": nexus["helm_proxies"],
    }
    gitlab_config_tfvars = {
        "gitlab_base_url": _resolve_gitlab_base_url(normalized),
        "gitlab_managed_groups": normalized["gitlab"]["managed_groups"],
        "gitops_project_group_id": normalized["gitlab"]["gitops"]["project_group_id"],
        "argocd_deploy_token": normalized["gitlab"]["gitops"]["deploy_token"],
        "gitops_projects": {
            project_name: {
                "name": project_name,
                "path": project_name,
                "visibility_level": normalized["gitlab"]["gitops"]["project_visibility"],
                "description": f"GitOps project for {project_name}",
            }
            for project_name in normalized["gitlab"]["gitops"]["project_names"]
        },
    }

    write_json(repo_root / "generated/terraform/01-router.auto.tfvars.json", router_vm_tfvars)
    write_json(repo_root / "generated/terraform/02-router-config.auto.tfvars.json", router_config_tfvars)
    write_json(repo_root / "generated/terraform/03-core-vms.auto.tfvars.json", core_vms_tfvars)
    write_json(repo_root / "generated/terraform/04-segmented-vms.auto.tfvars.json", segmented_vms_tfvars)
    write_json(repo_root / "generated/terraform/05-nexus-config.auto.tfvars.json", nexus_config_tfvars)
    write_json(repo_root / "generated/terraform/06-gitlab-config.auto.tfvars.json", gitlab_config_tfvars)

    inventory = build_inventory(normalized)
    write_yaml(repo_root / "generated/ansible/inventory.yml", inventory)
    write_yaml(repo_root / "generated/ansible/group_vars_all.yml", rendered_group_vars)

    metadata = {
        "router_vmid": normalized["vmid"]["router_vmid"],
        "core_vm_names": [vm["name"] for vm in normalized["core_vms"]],
        "vms": [
            {
                "vm_name": vm["name"],
                "vmid": vm["vmid"],
                "ip": vm["ip"],
                "vlan_tag": vm["vlan_tag"],
                "vlan_name": vm["vlan_name"],
                "is_core": vm["is_core"],
                "ansible_groups": vm["ansible_groups"],
            }
            for vm in normalized["vms"]
        ],
    }
    write_json(repo_root / "generated/metadata.json", metadata)

    print("Rendered generated artifacts successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
