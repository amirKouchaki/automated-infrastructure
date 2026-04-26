# Terraform Phase 04 - Segmented VMs

## Responsibilities

- Provision non-core Linux VMs in segmented VLANs.
- Preserve deterministic VMID and static IP mapping.
- Segmented VM membership is determined by `is_core: false` in `config/vms.yaml`.

## Does NOT Manage

- Core VM provisioning (phase 03).
- Service-level configuration inside guests.

## Inputs

- Rendered segmented VM list
- Proxmox auth and template inputs
- `bind9_dns_server` resolved from VM named `bind9` in generated config
- Per-VM `disk_profiles` mapping (`efi`, `main`, `cloudinit`) resolved from `defaults.disks`
- `sudo_user_password` from environment (`TF_VAR_sudo_user_password`)

## Outputs

- Segmented VM IP map
- Segmented VM VMID map

## Idempotency Notes

- Uses the same deterministic generation logic as phase 03.
- Empty VM list is a no-op and remains convergent.

## Related Components

- `terraform/03-core-vms`
- `scripts/render-config.py`

## Secrets Required

- Proxmox token data from environment variables (`PROXMOX_API_TOKEN_ID`, `PROXMOX_API_TOKEN_SECRET`).
