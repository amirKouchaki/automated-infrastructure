#!/usr/bin/env python3
"""Prepare generated Kubespray install inventory from static vars + mapped endpoint overrides."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List

from config_engine import ConfigValidationError, load_config_bundle, validate_and_normalize
from simple_yaml import safe_dump


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Prepare Kubespray install inventory under generated/kubespray/install"
    )
    parser.add_argument("--config-dir", default="config", help="Config directory path (default: config)")
    parser.add_argument("--env-file", default=".env", help="Env file path relative to repo root (default: .env)")
    return parser.parse_args()


def require_non_empty_string(value: Any, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Missing required value: {field_name}")
    return value.strip()


def build_hosts_yaml(normalized: Dict[str, Any]) -> Dict[str, Any]:
    vms: List[Dict[str, Any]] = normalized["vms"]
    vm_by_name = {vm["name"]: vm for vm in vms}
    ansible_user = require_non_empty_string(
        normalized["defaults"].get("sudo_user"),
        "defaults.sudo_user",
    )

    k8s_cluster_nodes = sorted(
        vm["name"] for vm in vms if "k8s_cluster" in vm.get("ansible_groups", [])
    )
    k8s_control_plane_nodes = sorted(
        vm["name"] for vm in vms if "k8s_control_plane" in vm.get("ansible_groups", [])
    )
    k8s_worker_nodes = sorted(
        vm["name"] for vm in vms if "k8s_worker" in vm.get("ansible_groups", [])
    )

    if not k8s_cluster_nodes:
        raise ValueError("No k8s_cluster nodes found in normalized VM model")
    if not k8s_control_plane_nodes:
        raise ValueError("No k8s_control_plane nodes found in normalized VM model")
    if not k8s_worker_nodes:
        raise ValueError("No k8s_worker nodes found in normalized VM model")

    all_hosts: Dict[str, Dict[str, str]] = {}
    for node_name in k8s_cluster_nodes:
        vm = vm_by_name[node_name]
        vm_ip = require_non_empty_string(vm.get("ip"), f"vms[{node_name}].ip")
        host_vars = {
            "ansible_host": vm_ip,
            "ansible_user": ansible_user,
            "ip": vm_ip,
            "access_ip": vm_ip,
        }
        all_hosts[node_name] = host_vars

    for index, node_name in enumerate(k8s_control_plane_nodes, start=1):
        all_hosts[node_name]["etcd_member_name"] = f"etcd{index}"

    return {
        "all": {
            "hosts": all_hosts,
            "children": {
                "kube_control_plane": {
                    "hosts": {name: {} for name in k8s_control_plane_nodes},
                },
                "kube_node": {
                    "hosts": {name: {} for name in k8s_worker_nodes},
                },
                "etcd": {
                    "hosts": {name: {} for name in k8s_control_plane_nodes},
                },
                "k8s_cluster": {
                    "children": {
                        "kube_control_plane": {},
                        "kube_node": {},
                    }
                },
                "calico_rr": {
                    "hosts": {},
                },
            },
        }
    }


def overlay_static_group_vars(source_dir: Path, generated_inventory_dir: Path) -> None:
    target_group_vars = generated_inventory_dir / "group_vars"
    required_groups = ("all", "k8s_cluster")
    for group_name in required_groups:
        source_group_dir = source_dir / group_name
        if not source_group_dir.exists() or not source_group_dir.is_dir():
            raise ValueError(f"Missing static source group_vars directory: {source_group_dir}")
        for source_file in sorted(source_group_dir.rglob("*")):
            if not source_file.is_file():
                continue
            relative_path = source_file.relative_to(source_group_dir)
            target_file = target_group_vars / group_name / relative_path
            target_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_file, target_file)


def apply_group_var_overrides(
    generated_inventory_dir: Path,
    resolved_overrides: Dict[str, Dict[str, Any]],
) -> None:
    for group_name, file_map in sorted(resolved_overrides.items()):
        for filename, variable_map in sorted(file_map.items()):
            target_file = generated_inventory_dir / "group_vars" / group_name / filename
            if not target_file.exists() or not target_file.is_file():
                raise ValueError(f"Override target file not found in generated inventory: {target_file}")

            target_dir = target_file.parent
            target_dir.mkdir(parents=True, exist_ok=True)
            generated_file_name = f"99-generated-{Path(filename).stem}.yml"
            generated_file = target_dir / generated_file_name
            generated_file.write_text(
                safe_dump(variable_map, sort_keys=False),
                encoding="utf-8",
            )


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
    except (ConfigValidationError, FileNotFoundError, ValueError) as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    kubespray_offline_cfg = normalized["kubespray"]["offline"]
    kubespray_config = normalized["kubespray_config"]
    submodule_path = require_non_empty_string(
        kubespray_offline_cfg.get("submodule_path"),
        "kubespray.offline.submodule_path",
    )
    static_group_vars_source_rel = require_non_empty_string(
        kubespray_config.get("group_vars_source_dir"),
        "kubespray_config.group_vars_source_dir",
    )
    resolved_overrides = kubespray_config.get("group_vars_overrides_resolved", {})
    raw_overrides = kubespray_config.get("group_vars_overrides", {})
    if not isinstance(resolved_overrides, dict):
        print("ERROR: kubespray_config.group_vars_overrides_resolved must be an object", file=sys.stderr)
        return 1
    if not isinstance(raw_overrides, dict):
        print("ERROR: kubespray_config.group_vars_overrides must be an object", file=sys.stderr)
        return 1

    kubespray_root = (repo_root / submodule_path).resolve()
    sample_inventory_dir = kubespray_root / "inventory" / "sample"
    generated_inventory_dir = (repo_root / "generated" / "kubespray" / "install").resolve()
    static_group_vars_source_dir = (repo_root / static_group_vars_source_rel).resolve()

    if not sample_inventory_dir.exists() or not sample_inventory_dir.is_dir():
        print(f"ERROR: Kubespray sample inventory dir not found: {sample_inventory_dir}", file=sys.stderr)
        return 1

    try:
        hosts_yaml = build_hosts_yaml(normalized)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print(f"step: rebuilding generated install inventory at {generated_inventory_dir}")
    if generated_inventory_dir.exists():
        shutil.rmtree(generated_inventory_dir)
    shutil.copytree(sample_inventory_dir, generated_inventory_dir)

    print("step: writing generated hosts.yaml")
    (generated_inventory_dir / "hosts.yaml").write_text(
        safe_dump(hosts_yaml, sort_keys=False),
        encoding="utf-8",
    )

    print(f"step: overlaying static vars from {static_group_vars_source_dir}")
    try:
        overlay_static_group_vars(static_group_vars_source_dir, generated_inventory_dir)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    print("step: applying mapped group_vars overrides")
    try:
        apply_group_var_overrides(generated_inventory_dir, resolved_overrides)
    except ValueError as err:
        print(f"ERROR: {err}", file=sys.stderr)
        return 1

    context = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "kubespray_submodule_path": submodule_path,
        "sample_inventory_dir": str(sample_inventory_dir),
        "generated_inventory_dir": str(generated_inventory_dir),
        "static_group_vars_source_dir": str(static_group_vars_source_dir),
        "k8s_nodes": {
            "k8s_cluster": sorted(
                vm["name"] for vm in normalized["vms"] if "k8s_cluster" in vm.get("ansible_groups", [])
            ),
            "k8s_control_plane": sorted(
                vm["name"] for vm in normalized["vms"] if "k8s_control_plane" in vm.get("ansible_groups", [])
            ),
            "k8s_worker": sorted(
                vm["name"] for vm in normalized["vms"] if "k8s_worker" in vm.get("ansible_groups", [])
            ),
        },
        "group_vars_overrides_raw": raw_overrides,
        "group_vars_overrides_resolved": resolved_overrides,
    }
    (generated_inventory_dir / "context.json").write_text(
        json.dumps(context, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    print(f"done: generated Kubespray install inventory at {generated_inventory_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
