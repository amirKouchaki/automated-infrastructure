# Module - proxmox_routeros_vm

## Responsibilities

- Provision one RouterOS CHR VM on Proxmox with WAN/LAN NICs.

## Does NOT Manage

- RouterOS software configuration (interfaces, VLANs, NAT, firewall).

## Inputs

- VM identity: `vm_id`, `vm_name`, `description`
- Placement/template: `target_node`, `chr_template`
- Resources: `cpu`, `memory`
- Storage: `disk_storage`, `disk_size`
- Networking: `wan_bridge`, `lan_bridge`

## Outputs

- None (module currently defines no outputs).

## Idempotency Notes

- Uses deterministic VMID and static bridge wiring.

## Related Components

- `terraform/01-router`
- `terraform/02-router-config`

## Secrets Required

- None directly. Proxmox provider credentials are supplied by the root phase.
