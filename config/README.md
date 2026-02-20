# Config Layout

Configuration is split by concern, Laravel-style.

- `app.yaml`: global app/runtime settings and required environment variable names
- `defaults.yaml`: shared defaults for VM provisioning
- `proxmox.yaml`: Proxmox connection settings
- `networking.yaml`: bridge/VLAN/network model
- `routeros.yaml`: RouterOS VM and RouterOS provider baseline settings
- `vmid.yaml`: deterministic VMID rules
- `vms.yaml`: VM inventory and per-VM attributes (`is_core` decides phase 03 vs 04)

Runtime secret and environment values are read from `.env` (gitignored).
