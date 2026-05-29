# 05 - DNS Design

## Domain Model

- Zones are sourced from `DNS_ZONES` env via `config/app.yaml` (`dns.zones`).
- Bind9 serves private records for VPN/home-network clients.
- External internet availability is not a current requirement.

## Split-Horizon Strategy

- Strategy uses absence of public records for private apps.
- No divergent public/private answer sets are required at this baseline.

## Baseline Status

- Bind9 zone records are generated from `config/endpoints.yaml`.
- VM-backed routes can have:
  - `local_fqdn` -> resolves directly to service VM IP.
  - `public_fqdn` -> resolves to the selected edge VM IP.
- Kubernetes ingress is exposed through VM Traefik edges:
  - public Kubernetes app FQDNs resolve to the edge VM IP.
  - `k8s-ingress.homelab.arpa` resolves to the derived ingress VIP.
- Public DNS target selection is edge-driven:
  - VM Traefik edge -> edge VM IP
- Nexus-related public hostnames are split by function and derived from `config/endpoints.yaml` routes (`public_fqdn`), not hardcoded in roles/render:
  - example: `registry.example.com` for Nexus UI
  - example: `apt.example.com` for APT proxy clients
  - example: `docker.example.com` for Docker mirror clients
- Traefik-facing app domains should use DNS names instead of raw IPs.
- No hardcoded service/FQDN records are embedded in the role; records come from the endpoint catalog.

## Service Registry Contract

- Source of truth: `config/endpoints.yaml`
- Render targets:
  - `generated/ansible/group_vars_all.yml` as flattened `services`, `traefik_routes`, and `all_services`
  - `generated/ansible/group_vars_all.yml` as `dns_records` and `bind9_zones`
- Zone allow-list source: `DNS_ZONES` env via `config/app.yaml` -> `dns.zones`
- Edge `access_zone` classifies routes as `internal` or `dmz`.
- VM-backed routes require backend `default_port` or route `target_port`, unless the backend is a Traefik internal service.

## Reverse Proxy Override Model

- Traefik role generates baseline routes from flattened `traefik_routes`.
- Keep role generic: do not add app-name-specific hardcoded modes/templates.
- Generic defaults come from role vars (`traefik_generic_entrypoints`, TLS, resolver, scheme).
- Optional generic overrides are read from `traefik_routes[].params.traefik`:
  - `entry_points` / `entrypoints`
  - `tls`
  - `cert_resolver`
  - `scheme`
  - `service_url`
