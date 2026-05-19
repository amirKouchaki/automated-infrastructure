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
