"""Endpoint transform rule."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from config_transforms.types import ConfigTransformContext


@dataclass(frozen=True)
class EndpointReference:
    service_name: str
    service_type: str | None
    endpoint_name: str
    public_fqdn: str
    local_fqdn: str | None = None
    target_port: int | None = None
    traefik: dict[str, Any] = field(default_factory=dict)

    @property
    def host(self) -> str:
        return self.public_fqdn

    @property
    def url(self) -> str:
        return self.https_url

    @property
    def https_url(self) -> str:
        return f"https://{self.public_fqdn}"

    @property
    def http_url(self) -> str:
        return f"http://{self.public_fqdn}"

    @property
    def traefik_service(self) -> str | None:
        value = self.traefik.get("service")
        return value if isinstance(value, str) and value else None

    @property
    def traefik_service_url(self) -> str | None:
        value = self.traefik.get("service_url")
        return value if isinstance(value, str) and value else None

    @property
    def traefik_add_prefix(self) -> str | None:
        value = self.traefik.get("add_prefix")
        return value if isinstance(value, str) and value else None

    @classmethod
    def property_names(cls) -> set[str]:
        return {
            "host",
            "http_url",
            "https_url",
            "traefik_add_prefix",
            "traefik_service",
            "traefik_service_url",
            "url",
        }

    def resolve_property(self, property_name: str) -> str | None:
        if property_name not in self.property_names():
            return None
        value = getattr(self, property_name)
        return str(value) if value is not None else None


class EndpointConfigTransformRule:
    name = "endpoint"

    def build_index(self, config: dict[str, Any], ctx: ConfigTransformContext) -> None:
        rows = (
            ctx.select(config)
            .field("vms")
            .map_values(key_as="vm_group")
            .list_items()
            .field("services")
            .list_items()
            .keep("name", as_="service_name")
            .keep("type", as_="service_type")
            .keep("enabled", as_="service_enabled")
            .field("endpoints")
            .list_items()
            .keep("name", as_="endpoint_name")
            .keep("public_fqdn")
            .keep("local_fqdn")
            .keep("target_port")
            .keep("params.traefik", as_="traefik")
            .as_array()
        )

        ctx.indexes.setdefault(self.name, {})
        for row in rows:
            if row.data.get("service_enabled", True) is False:
                continue

            service_name = row.data.get("service_name")
            endpoint_name = row.data.get("endpoint_name")
            public_fqdn = row.data.get("public_fqdn")

            if not service_name or not endpoint_name:
                continue
            if not isinstance(public_fqdn, str) or not public_fqdn.strip():
                continue

            ctx.add_unique_index(
                index_name=self.name,
                key=f"{service_name}.{endpoint_name}",
                value=EndpointReference(
                    service_name=service_name,
                    service_type=row.data.get("service_type"),
                    endpoint_name=endpoint_name,
                    public_fqdn=public_fqdn.strip(),
                    local_fqdn=row.data.get("local_fqdn"),
                    target_port=row.data.get("target_port"),
                    traefik=row.data.get("traefik") or {},
                ),
                source_path=row.path,
            )

    def resolve(
        self,
        reference: str,
        property_name: str,
        ctx: ConfigTransformContext,
        path: str,
    ) -> str | None:
        endpoints = ctx.indexes.get(self.name, {})
        endpoint = endpoints.get(reference) if isinstance(endpoints, dict) else None
        if endpoint is None:
            ctx.add_error(f"{path} references unknown, disabled, or private endpoint {reference}")
            return None

        if property_name not in EndpointReference.property_names():
            allowed_properties = ", ".join(sorted(EndpointReference.property_names()))
            ctx.add_error(
                f"{path} endpoint property for {reference} must be one of: {allowed_properties}"
            )
            return None

        value = endpoint.resolve_property(property_name)
        if value is None:
            ctx.add_error(
                f"{path} endpoint {reference} has no value for property {property_name}"
            )
            return None
        return value
