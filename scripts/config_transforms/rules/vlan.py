"""VLAN transform rule."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from config_transforms.types import ConfigTransformContext


@dataclass(frozen=True)
class VlanReference:
    name: str
    tag: int

    @property
    def id(self) -> int:
        return self.tag

    @property
    def group(self) -> str:
        return self.name.replace("-", "_")

    @property
    def subnet(self) -> str:
        return f"192.168.{self.tag}.0/24"

    @property
    def cidr(self) -> str:
        return self.subnet

    @property
    def gateway(self) -> str:
        return f"192.168.{self.tag}.1"

    @property
    def gateway_cidr(self) -> str:
        return f"{self.gateway}/24"

    @property
    def interface_name(self) -> str:
        return self.name

    @classmethod
    def property_names(cls) -> set[str]:
        return {
            "cidr",
            "gateway",
            "gateway_cidr",
            "group",
            "id",
            "interface_name",
            "name",
            "subnet",
            "tag",
        }

    def resolve_property(self, property_name: str) -> str | None:
        if property_name not in self.property_names():
            return None
        value = getattr(self, property_name)
        return str(value)


class VlanConfigTransformRule:
    name = "vlan"

    def build_index(self, config: dict[str, Any], ctx: ConfigTransformContext) -> None:
        rows = (
            ctx.select(config)
            .field("networking")
            .field("vlan_tags")
            .map_values(key_as="vlan_name")
            .as_array()
        )

        ctx.indexes.setdefault(self.name, {})
        for row in rows:
            vlan_name = row.data.get("vlan_name")
            tag = row.value

            if not isinstance(vlan_name, str) or not vlan_name.strip():
                continue
            if not isinstance(tag, int):
                continue

            normalized_name = vlan_name.strip()
            ctx.add_unique_index(
                index_name=self.name,
                key=normalized_name,
                value=VlanReference(name=normalized_name, tag=tag),
                source_path=row.path,
            )

    def resolve(
        self,
        reference: str,
        property_name: str,
        ctx: ConfigTransformContext,
        path: str,
    ) -> str | None:
        vlans = ctx.indexes.get(self.name, {})
        vlan = vlans.get(reference) if isinstance(vlans, dict) else None
        if vlan is None:
            ctx.add_error(f"{path} references unknown VLAN {reference}")
            return None

        if property_name not in VlanReference.property_names():
            allowed_properties = ", ".join(sorted(VlanReference.property_names()))
            ctx.add_error(
                f"{path} VLAN property for {reference} must be one of: {allowed_properties}"
            )
            return None

        return vlan.resolve_property(property_name)
