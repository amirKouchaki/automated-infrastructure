# 05 - DNS Design

## Domain Model

- Zones are sourced from `DNS_ZONES` env via `config/app.yaml` (`dns.zones`).
- Bind9 serves private records for VPN/home-network clients.
- External internet availability is not a current requirement.

## Split-Horizon Strategy

- Strategy uses absence of public records for private apps.
- No divergent public/private answer sets are required at this baseline.

## Baseline Status

- Bind9 zone records are generated from per-VM service endpoint declarations.
- Each endpoint has:
  - `local_fqdn` -> resolves directly to service VM IP.
  - optional `public_fqdn` -> resolves to the selected proxy VM IP.
- Public DNS target proxy selection is service-driven:
  - `type=internal` -> `internal-proxy-1`
  - `type=dmz` -> `dmz-rp-1`
- Nexus-related public hostnames are split by function and derived from `config/vms.yaml` service endpoints (`public_fqdn`), not hardcoded in roles/render:
  - example: `registry.example.com` for Nexus UI
  - example: `apt.example.com` for APT proxy clients
  - example: `docker.example.com` for Docker mirror clients
- Traefik-facing app domains should use DNS names instead of raw IPs.
- No hardcoded service/FQDN records are embedded in the role; records come from config-driven services input.

## Service Registry Contract

- Source of truth: `config/vms.yaml` (`vms.<vlan>[] .services[]`)
- Render targets:
  - `generated/ansible/group_vars_all.yml` as flattened `services`
  - `generated/ansible/group_vars_all.yml` as `dns_records` and `bind9_zones`
- Zone allow-list source: `DNS_ZONES` env via `config/app.yaml` -> `dns.zones`
- Required per-service fields:
  - `name`
  - `type` (`internal` or `dmz`)
  - `endpoints` (non-empty list)
- Optional per-service fields:
  - `enabled` (default `true`)
  - `params` map
  - `params.traefik` map for reverse proxy behavior overrides (optional)
- Required per-endpoint fields:
  - `name`
  - `target_port`
  - `local_fqdn`
- Optional per-endpoint fields:
  - `public_fqdn`

## Reverse Proxy Override Model

- Traefik role generates baseline routes from flattened `services`.
- Keep role generic: do not add app-name-specific hardcoded modes/templates.
- Generic defaults come from role vars (`traefik_generic_entrypoints`, TLS, resolver, scheme).
- Optional per-service generic overrides are read from `services[].params.traefik`:
  - `entry_points` / `entrypoints`
  - `tls`
  - `cert_resolver`
  - `scheme`
  - `service_url`
