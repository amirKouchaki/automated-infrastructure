# Terraform Phase 01 - Router

## Responsibilities

- Provision RouterOS CHR VM on Proxmox using `proxmox_routeros_vm` module.
- Keep this phase isolated to router VM creation only.

## Does NOT Manage

- RouterOS interface/VLAN/firewall/NAT rules.
- Any Linux VM provisioning.

## Inputs

- Proxmox API endpoint/user/token values (environment-backed)
- Target node and CHR template
- Router VMID, bridges, and RouterOS VM sizing/storage inputs:
  - `router_description`
  - `router_cpu`
  - `router_memory`
  - `router_disk_storage`
  - `router_disk_size`

## Outputs

- Router VMID
- Static router host IP input value
- Optional initial host IP override value (manual discovery for first bootstrap)

## Idempotency Notes

- Terraform state is isolated in this phase root.
- Re-apply converges when inputs and template remain unchanged.

## Related Components

- `terraform/02-router-config`
- `scripts/render-config.py`

## Secrets Required

- Proxmox token data from environment variables (`PROXMOX_API_TOKEN_ID`, `PROXMOX_API_TOKEN_SECRET`) mapped to Terraform variables.
