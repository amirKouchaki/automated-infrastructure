# Terraform Phase 03 - Core VMs

## Responsibilities

- Provision core Linux VMs via `proxmox_cloudinit_linux_vm` module.
- Configure static IP, gateway, and VLAN tagging on `vmbr1`.
- Core VM membership is determined by `is_core: true` in `config/vms.yaml`.

## Does NOT Manage

- Application installation inside VMs.
- Firewall policy beyond router baseline.

## Inputs

- Rendered VM list for core set
- Proxmox provider auth values
- Linux template and SSH keys
- `default_dns_servers` from `defaults.bootstrap_dns_servers` (public resolver list sourced from `BOOTSTRAP_DNS_SERVERS`)
- Optional per-VM `dns_servers` override from render policy (core `reverse_proxy` VMs are forced to bind9 DNS)
- Per-VM `disk_profiles` mapping (`efi`, `main`, `cloudinit`) resolved from `defaults.disks` (no global EFI/cloud-init storage vars)
- `sudo_user_password` from environment (`TF_VAR_sudo_user_password`)

## Outputs

- Core VM IP map
- Core VM VMID map

## Idempotency Notes

- VM definitions are deterministic from generated config.
- Re-apply converges if VM templates and immutable IDs are unchanged.

## Related Components

- `terraform/04-segmented-vms`
- `ansible/playbooks/02-core-services.yml`

## Secrets Required

- Proxmox token data from environment variables (`PROXMOX_API_TOKEN_ID`, `PROXMOX_API_TOKEN_SECRET`).
