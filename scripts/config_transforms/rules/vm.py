"""VM transform rule."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config_transforms.types import ConfigTransformContext


@dataclass(frozen=True)
class VmReference:
    name: str
    ip: str

    @classmethod
    def property_names(cls) -> set[str]:
        return {"ip", "name"}

    def resolve_property(self, property_name: str) -> str | None:
        if property_name not in self.property_names():
            return None
        return getattr(self, property_name)


class VmConfigTransformRule:
    name = "vm"

    def build_index(self, config: dict[str, Any], ctx: ConfigTransformContext) -> None:
        vlan_tags = (
            ctx.select(config)
            .field("networking")
            .field("vlan_tags")
            .as_array()
        )
        vlan_tag_map = vlan_tags[0].value if vlan_tags and isinstance(vlan_tags[0].value, dict) else {}

        rows = (
            ctx.select(config)
            .field("vms")
            .map_values(key_as="vlan_name")
            .list_items()
            .keep("name")
            .keep("ip")
            .keep("host_offset")
            .keep("ip_last_octet")
            .as_array()
        )

        ctx.indexes.setdefault(self.name, {})
        for row in rows:
            vm_name = row.data.get("name")
            if not isinstance(vm_name, str) or not vm_name.strip():
                continue

            ip_value = self._resolve_ip(row.data, vlan_tag_map)
            if ip_value is None:
                continue

            ctx.add_unique_index(
                index_name=self.name,
                key=vm_name.strip(),
                value=VmReference(name=vm_name.strip(), ip=ip_value),
                source_path=row.path,
            )

    def resolve(
        self,
        reference: str,
        property_name: str,
        ctx: ConfigTransformContext,
        path: str,
    ) -> str | None:
        vms = ctx.indexes.get(self.name, {})
        vm = vms.get(reference) if isinstance(vms, dict) else None
        if vm is None:
            ctx.add_error(f"{path} references unknown VM or VM without resolvable IP {reference}")
            return None

        if property_name not in VmReference.property_names():
            allowed_properties = ", ".join(sorted(VmReference.property_names()))
            ctx.add_error(
                f"{path} VM property for {reference} must be one of: {allowed_properties}"
            )
            return None

        return vm.resolve_property(property_name)

    @staticmethod
    def _resolve_ip(row_data: dict[str, Any], vlan_tag_map: dict[str, Any]) -> str | None:
        explicit_ip = row_data.get("ip")
        if isinstance(explicit_ip, str) and explicit_ip.strip():
            return explicit_ip.strip()

        vlan_name = row_data.get("vlan_name")
        vlan_tag = vlan_tag_map.get(vlan_name) if isinstance(vlan_name, str) else None
        octet = row_data.get("ip_last_octet")
        if octet is None:
            octet = row_data.get("host_offset")
        if isinstance(vlan_tag, int) and isinstance(octet, int):
            return f"192.168.{vlan_tag}.{octet}"
        return None


class VmGroupConfigTransformRule:
    name = "vm_group"

    def build_index(self, config: dict[str, Any], ctx: ConfigTransformContext) -> None:
        vlan_tags = (
            ctx.select(config)
            .field("networking")
            .field("vlan_tags")
            .as_array()
        )
        vlan_tag_map = vlan_tags[0].value if vlan_tags and isinstance(vlan_tags[0].value, dict) else {}

        rows = (
            ctx.select(config)
            .field("vms")
            .map_values(key_as="vlan_name")
            .list_items()
            .keep("name")
            .keep("ip")
            .keep("host_offset")
            .keep("ip_last_octet")
            .keep("ansible_groups")
            .as_array()
        )

        index = ctx.indexes.setdefault(self.name, {})
        if not isinstance(index, dict):
            ctx.add_error(f"transform index {self.name} already exists and is not a map")
            return

        source_index = ctx.index_sources.setdefault(self.name, {})
        for row in rows:
            vm_name = row.data.get("name")
            if not isinstance(vm_name, str) or not vm_name.strip():
                continue

            ip_value = VmConfigTransformRule._resolve_ip(row.data, vlan_tag_map)
            if ip_value is None:
                continue

            groups = row.data.get("ansible_groups")
            if not isinstance(groups, list):
                continue

            reference = VmReference(name=vm_name.strip(), ip=ip_value)
            for group_name in groups:
                if not isinstance(group_name, str) or not group_name.strip():
                    continue
                key = _slug_group_name(group_name.strip())
                index.setdefault(key, []).append(reference)
                source_index.setdefault(key, []).append(row.path)

    def resolve(
        self,
        reference: str,
        property_name: str,
        ctx: ConfigTransformContext,
        path: str,
    ) -> str | None:
        groups = ctx.indexes.get(self.name, {})
        key = _slug_group_name(reference.strip())
        matches = groups.get(key) if isinstance(groups, dict) else None
        if not isinstance(matches, list) or not matches:
            ctx.add_error(f"{path} references unknown VM group or group without resolvable IP {reference}")
            return None
        if len(matches) != 1:
            sources = ctx.index_sources.get(self.name, {}).get(key, [])
            source_text = ", ".join(sources) if isinstance(sources, list) else "multiple VMs"
            ctx.add_error(
                f"{path} references VM group {reference}, but it matches {len(matches)} VMs: {source_text}"
            )
            return None

        if property_name not in VmReference.property_names():
            allowed_properties = ", ".join(sorted(VmReference.property_names()))
            ctx.add_error(
                f"{path} VM group property for {reference} must be one of: {allowed_properties}"
            )
            return None

        return matches[0].resolve_property(property_name)


def _slug_group_name(raw: str) -> str:
    return raw.replace("-", "_")
