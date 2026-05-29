# 11 - Proxy Access Policy

## Purpose

Define proxy route access declaratively by VM/group/VLAN, then compile that policy into:

- Traefik per-route `ipAllowList` middleware

`config/endpoints.yaml` is the source of truth for routable endpoints and gateway access zones.  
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
- Derived from public routes in `config/endpoints.yaml`.
- Example refs:
  - `nexus.ui`
  - `nexus.apt`
  - `nexus.pip`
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
        vlans: [k8s, media, storage]
```

Outcome:

- `core` hosts can access all internal routes.
- `k8s/media/storage` hosts can access only `apt` + `docker` routes.
- all other VMs follow defaults (`internal` deny-all).
- DMZ routes follow global `dmz_profile` (`full-access` in this example).

## Generated Outputs

`scripts/render-config.py` emits:

- `generated/ansible/group_vars_all.yml`
  - `services[].allowed_source_cidrs` and `all_services[].allowed_source_cidrs` (present only when route filtering is required)
  - `proxy_access_effective_vm_profile`
  - `proxy_access_endpoint_source_cidrs`

## RouterOS Interaction

- RouterOS currently allows broad managed inter-VLAN communication, so proxy route policy is enforced at Traefik only.
- Admin WireGuard broad forward rule remains controlled by `routeros.admin_vpn.forward_allow_any`.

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
- Check generated `services[].allowed_source_cidrs` or `all_services[].allowed_source_cidrs` for that endpoint.
- Verify your source IP/CIDR is present.

2. Validation error: unknown endpoint ref.
- Ensure the endpoint exists with `public_fqdn` under `config/endpoints.yaml`.

3. Unexpected profile choice.
- Check binding precedence (`vms > groups > vlans`) and binding order (last wins at same precedence) for internal routes.

## Apply Order

1. `make validate`
2. `make render`
3. `make router-config`
4. `make proxy-services`
