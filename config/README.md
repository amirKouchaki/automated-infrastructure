# Config Layout

Configuration is split by concern, Laravel-style.

- `app.yaml`: global app/runtime settings and required environment variable names
- `defaults.yaml`: shared defaults for VM provisioning
- `proxmox.yaml`: Proxmox connection settings
- `networking.yaml`: bridge/VLAN/network model
- `routeros.yaml`: RouterOS VM and RouterOS provider baseline settings
- `vmid.yaml`: deterministic VMID rules
- `vms.yaml`: VM inventory and per-VM attributes (`is_core` decides phase 03 vs 04)

VM notes:

- `host_offset` sets the last octet in VLAN subnet (`192.168.<tag>.<host_offset>`).
- `disk_profile` defaults to `vm_drives` if omitted.

Runtime secret and environment values are read from `.env` (gitignored).

RouterOS bootstrap note:

- `routeros.initial_host_ip` is optional and should be set only for first-time bootstrap after manual DHCP discovery.
- Normal steady-state operations use `routeros.static_host_ip`.
- `routeros.provider_scheme` / `routeros.provider_port` control Terraform RouterOS REST transport.
- `routeros.external_vpn.*` controls L2TP policy routing and Iran CIDR source file.
- `routeros.external_vpn.iran_cidrs_file` must be repository-relative (for example `terraform/02-router-config/iran_ips.txt`).
- `routeros.external_vpn.iran_cidrs_apply_limit` controls temporary test-size reduction:
  - `0` = apply full CIDR file (default behavior)
  - `N > 0` = apply first `N` CIDRs only (fast testing)
- Do not source filesystem paths from environment variables.

Networking policy note:

- `networking.internet_enabled_vlans` is the authoritative VLAN allow-list for internet egress.
