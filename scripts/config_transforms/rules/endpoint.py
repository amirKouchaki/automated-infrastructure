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
        ctx.indexes.setdefault(self.name, {})

        endpoint_backends = config.get("endpoint_backends", {})
        if not isinstance(endpoint_backends, dict):
            endpoint_backends = {}

        endpoint_edges = config.get("endpoint_edges", {})
        if not isinstance(endpoint_edges, dict):
            endpoint_edges = {}

        endpoint_services = config.get("endpoints", {})
        if not isinstance(endpoint_services, dict):
            return

        for service_name, service_obj in endpoint_services.items():
            if not isinstance(service_name, str) or not service_name.strip():
                continue
            if not isinstance(service_obj, dict):
                continue

            edge_name = service_obj.get("edge")
            edge_obj = (
                endpoint_edges.get(edge_name)
                if isinstance(edge_name, str)
                else None
            )
            edge_access_zone = (
                edge_obj.get("access_zone")
                if isinstance(edge_obj, dict)
                else None
            )

            backend_name = service_obj.get("backend")
            backend_obj = (
                endpoint_backends.get(backend_name)
                if isinstance(backend_name, str)
                else {}
            )
            if not isinstance(backend_obj, dict):
                backend_obj = {}

            defaults = service_obj.get("defaults", {})
            if not isinstance(defaults, dict):
                defaults = {}

            routes = service_obj.get("routes", {})
            if not isinstance(routes, dict):
                continue

            for endpoint_name, route_obj in routes.items():
                if not isinstance(endpoint_name, str) or not endpoint_name.strip():
                    continue
                if not isinstance(route_obj, dict):
                    continue

                public_fqdn = route_obj.get("public_fqdn")
                if not isinstance(public_fqdn, str) or not public_fqdn.strip():
                    continue

                traefik = {}
                backend_defaults = backend_obj.get("defaults", {})
                if isinstance(backend_defaults, dict):
                    traefik = _merge_traefik(traefik, backend_defaults)
                traefik = _merge_traefik(traefik, defaults)
                traefik = _merge_traefik(traefik, route_obj)

                if (
                    backend_obj.get("kind") == "traefik_internal_service"
                    and "service" not in traefik
                    and isinstance(backend_obj.get("service"), str)
                    and backend_obj.get("service", "").strip()
                ):
                    traefik["service"] = backend_obj["service"].strip()

                target_port = route_obj.get("target_port")
                if target_port is None:
                    target_port = backend_obj.get("default_port")
                local_fqdn = route_obj.get("local_fqdn")
                if local_fqdn is None:
                    local_fqdn = backend_obj.get("local_fqdn")

                ctx.add_unique_index(
                    index_name=self.name,
                    key=f"{service_name.strip()}.{endpoint_name.strip()}",
                    value=EndpointReference(
                        service_name=service_name.strip(),
                        service_type=(
                            edge_access_zone
                            if isinstance(edge_access_zone, str)
                            else None
                        ),
                        endpoint_name=endpoint_name.strip(),
                        public_fqdn=public_fqdn.strip(),
                        local_fqdn=local_fqdn,
                        target_port=target_port if isinstance(target_port, int) else None,
                        traefik=traefik,
                    ),
                    source_path=f"config.endpoints.{service_name}.routes.{endpoint_name}",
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


def _deep_merge(base: dict[str, Any], extra: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for key, value in extra.items():
        if key in out and isinstance(out[key], dict) and isinstance(value, dict):
            out[key] = _deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def _merge_traefik(traefik: dict[str, Any], obj: dict[str, Any]) -> dict[str, Any]:
    value = obj.get("traefik")
    if not isinstance(value, dict):
        return traefik
    return _deep_merge(traefik, value)
