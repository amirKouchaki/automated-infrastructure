# Config Layout

Configuration is split by concern, Laravel-style.

- `app.yaml`: global app/runtime settings, DNS zones, and required environment variable names
- `defaults.yaml`: shared defaults for VM provisioning
- `proxmox.yaml`: Proxmox connection settings
- `networking.yaml`: bridge/VLAN/network model
- `routeros.yaml`: RouterOS VM and RouterOS provider baseline settings
- `vmid.yaml`: deterministic VMID rules
- `vms.yaml`: VM inventory, per-VM attributes, and per-VM `services` (`is_core` decides phase 03 vs 04)

VM notes:

- `host_offset` sets the last octet in VLAN subnet (`192.168.<tag>.<host_offset>`).
- `disk_profile` defaults to `vm_drives` if omitted.
- Each VM can define `services: []` for DNS/role wiring.

Runtime secret and environment values are read from `.env` (gitignored).

Common environment-driven settings:
- `DNS_ZONES` (comma-separated DNS zones, for example `mumla.ir,homelab.arpa`)
- `NEXUS_APT_DISTRIBUTION` (APT distribution codename, for example `noble`)

Nexus repository model:

- `app.yaml` `nexus.apt_proxy`: managed APT proxy repository contract.
- `app.yaml` `nexus.docker_proxies`: managed Docker proxy list contract.
- `app.yaml` `nexus.raw_hosted_repositories`: managed raw hosted repository names (kebab-case).

Kubespray offline files model:

- `app.yaml` `kubespray.offline.submodule_path`: repository-relative path to Kubespray checkout.
- `app.yaml` `kubespray.offline.files_list_relative_path`: path inside Kubespray checkout to `files.list`.
- `app.yaml` `kubespray.offline.cache_dir`: repository-relative local cache path used by sync.
- `app.yaml` `kubespray.offline.files_endpoint_name`: Nexus endpoint name from `vms.yaml` used for file uploads/downloads.
- `app.yaml` `kubespray.offline.files_repo_scheme`: URL scheme (`http` or `https`) for files endpoint access.
- In `vms.yaml`, that endpoint must be an enabled Nexus endpoint with:
  - `public_fqdn`
  - `params.traefik.add_prefix` in form `/repository/<raw-repo-name>`
- `<raw-repo-name>` in endpoint `add_prefix` must exist in `nexus.raw_hosted_repositories`.

Scope note:

- `defaults.yaml` is for infrastructure/provisioning defaults only.
- Service-specific runtime paths (for example Docker compose root paths) belong in the owning Ansible role defaults, not global config.

RouterOS bootstrap note:

- `routeros.initial_host_ip` is optional and should be set only for first-time bootstrap after manual DHCP discovery.
- Normal steady-state operations use `routeros.static_host_ip`.
- `routeros.provider_scheme` / `routeros.provider_port` control Terraform RouterOS REST transport.
- `routeros.external_vpn.*` controls L2TP policy routing and Iran CIDR source file.
- `routeros.external_vpn.iran_cidrs_file` must be repository-relative (for example `terraform/02-router-config/iran_ips.txt`).
- `routeros.admin_vpn.*` controls admin WireGuard access, peer keys, and generated client profile location.
- Admin WireGuard client DNS is fixed to the `bind9` VM IP (no admin-vpn DNS override setting).
- Admin WireGuard endpoint host is fixed to `routeros.static_host_ip` and listen port is fixed to `51820`.
- Default admin WireGuard addressing is `10.80.0.1/24` (router) and `10.80.0.2/32` (peer).
- `routeros.admin_vpn.config_output_path` must stay under `generated/` and must be repository-relative.
- Do not source filesystem paths from environment variables.

Networking policy note:

- `networking.internet_enabled_vlans` is the authoritative VLAN allow-list for internet egress.

Service model note:

- Services are declared inside each VM entry in `vms.yaml`.
- Required per-service fields:
  - `name`
  - `type`: `internal` or `dmz` (selects public DNS proxy target)
  - `endpoints` (non-empty list)
- Optional per-service fields:
  - `enabled` (default `true`)
  - `params` (optional map for service metadata consumed by DNS/proxy workflows)
  - `params.traefik` (optional reverse proxy tuning map)
- Required per-endpoint fields:
  - `name`
  - Backend mode:
    - `target_port`
    - `local_fqdn`
  - Internal-service mode (Traefik-only):
    - `params.traefik.service` (for example `api@internal`)
- Optional per-endpoint fields:
  - `public_fqdn` (optional; when set, it resolves to the proxy selected by service `type`)
  - `params` (optional endpoint-specific overrides; merged over service-level `params`)
- Public exposure rule:
  - Traefik routes are rendered only for endpoints with `public_fqdn`.
  - `local_fqdn` is backend-only and does not expose a route by itself.
- Render flattens per-VM services into one generated list `services` in `generated/ansible/group_vars_all.yml`.
- Render also generates `dns_records` and `bind9_zones` for Bind9.
- Bind9 zones come from `DNS_ZONES` env (through `config/app.yaml` `dns.zones`) and are passed via generated vars/playbook.
