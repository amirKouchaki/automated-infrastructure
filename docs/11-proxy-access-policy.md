# 11 - Proxy Access Policy

## Purpose

Define proxy route access declaratively by VM/group/VLAN, then compile that policy into:

- RouterOS source filtering to internal ingress (`TCP 443`)
- Traefik per-route `ipAllowList` middleware

`config/vms.yaml` remains topology/source-of-truth for services/endpoints.  
`config/proxy-access.yml` is authorization/source-of-truth for access.

## Config File

- Path: `config/proxy-access.yml`
- Root key: `proxy_access`

## Schema

```yaml
proxy_access:
  defaults:
    internal_profile: <profile-name>
    dmz_profile: <profile-name>
    wireguard_always_allow: <bool>

  profiles:
    <profile-name>:
      allow_endpoints:
        - "*" | "<service>.<endpoint>"

  bindings:
    - profile: <profile-name>
      match:
        vms: [<vm-name>, ...]
        groups: [<ansible-group>, ...]
        vlans: [<vlan-name>, ...]
```

Binding scope:

- Bindings apply to `internal` endpoints only.
- `dmz` endpoints use only `defaults.dmz_profile` globally.

## Endpoint Refs

- Format: `<service>.<endpoint>`
- Derived from enabled public endpoints in `config/vms.yaml`.
- Example refs:
  - `nexus.ui`
  - `nexus.apt`
  - `nexus.docker`
  - `traefik.dashboard`

## Wildcard Semantics

- `allow_endpoints: []` -> deny-all.
- `allow_endpoints: ["*"]` -> full-access.
- `["*", "nexus.apt"]` is invalid (cannot mix wildcard with explicit refs).

## Match Semantics

- `match` can contain `vms`, `groups`, `vlans` in any combination.
- Inside each key list: OR.
- Across keys: AND.

Example:

```yaml
match:
  groups: [core]
  vlans: [infra]
```

Matches only VMs that are in group `core` and VLAN `infra`.

## Precedence

For each VM, effective `internal` profile selection:

1. binding with `match.vms` (highest)
2. binding with `match.groups`
3. binding with `match.vlans`
4. defaults (`internal_profile`) if no binding matches

DMZ precedence:

- bindings do not apply.
- global `defaults.dmz_profile` is used for every DMZ endpoint.

Tie at same precedence: last binding in file wins.

## Minimal Starter

```yaml
proxy_access:
  defaults:
    internal_profile: deny-all
    dmz_profile: full-access
    wireguard_always_allow: true

  profiles:
    deny-all:
      allow_endpoints: []
    full-access:
      allow_endpoints: ["*"]
    mirrors-only:
      allow_endpoints:
        - nexus.apt
        - nexus.docker

  bindings:
    - profile: full-access
      match:
        groups: [core]
    - profile: mirrors-only
      match:
        vlans: [k8s, media, standalone-apps, storage]
```

Outcome:

- `core` hosts can access all internal routes.
- `k8s/media/standalone-apps/storage` hosts can access only `apt` + `docker` routes.
- all other VMs follow defaults (`internal` deny-all).
- DMZ routes follow global `dmz_profile` (`full-access` in this example).

## Generated Outputs

`scripts/render-config.py` emits:

- `generated/ansible/group_vars_all.yml`
  - `services[].allowed_source_cidrs` (present only when route filtering is required)
  - `proxy_access_effective_vm_profile`
  - `proxy_access_endpoint_source_cidrs`
  - `internal_ingress_allowed_source_cidrs`
- `generated/terraform/02-router-config.auto.tfvars.json`
  - `internal_ingress_allowed_source_cidrs`
  - `forward_allow_admin_vpn_any`

## RouterOS Interaction

- Rule `forward_non_infra_to_internal_ingress_https` now requires source to be in address-list `internal-ingress-allowed-sources`.
- Address list is generated from `internal_ingress_allowed_source_cidrs`.
- Admin WireGuard broad forward rule is controlled by `routeros.admin_vpn.forward_allow_any`.

## Traefik Interaction

- Each public route gets:
  - existing optional middlewares (for example `addPrefix`)
  - optional `ipAllowList` generated from `allowed_source_cidrs`
- Internal endpoints use binding-resolved allowlists.
- DMZ endpoints use global `dmz_profile` behavior.

## WireGuard Behavior

Two controls both apply:

1. `routeros.admin_vpn.forward_allow_any`:
   - `true`: create broad admin VPN forward accept rule
   - `false`: do not create it (default drop applies)
2. `proxy_access.defaults.wireguard_always_allow`:
   - `true`: append admin VPN subnet to internal route allowlists
   - `false`: no automatic route-level WG bypass

## Troubleshooting

1. Route resolves, but request gets `403`.
- Check generated `services[].allowed_source_cidrs` for that endpoint.
- Verify your source IP/CIDR is present.

2. Router drops before Traefik.
- Check `internal_ingress_allowed_source_cidrs` contains your source.
- Check RouterOS address list `internal-ingress-allowed-sources`.

3. Validation error: unknown endpoint ref.
- Ensure the endpoint exists and is enabled with `public_fqdn` in `config/vms.yaml`.

4. Unexpected profile choice.
- Check binding precedence (`vms > groups > vlans`) and binding order (last wins at same precedence) for internal routes.

## Apply Order

1. `make validate`
2. `make render`
3. `make router-config`
4. `make proxy-services`
