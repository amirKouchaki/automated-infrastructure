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
