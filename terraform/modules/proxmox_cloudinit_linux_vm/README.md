# Module - proxmox_cloudinit_linux_vm

## Responsibilities

- Provision one cloud-init Linux VM on Proxmox with deterministic networking and storage.

## Does NOT Manage

- Application-level software installation inside the guest.
- Cross-VM orchestration.

## Inputs

- VM identity: `vm_id`, `vm_name`, `description`
- Placement/template: `target_node`, `clone_template_name`
- Resources: `cpu`, `memory`, `main_disk_size`
- Storage: `efi_storage`, `main_disk_storage`, `main_disk_is_ssd`, `cloudinit_storage`
- Networking: `network_bridge_name`, `network_vlan_tag`, `ip`, `gateway`, `dns_servers`
- Access: `sudo_user`, `sudo_user_password`, `sudo_user_sshkeys`

## Outputs

- `vm_id`
- `vm_name`
- `node`
- `ip_address`

## Idempotency Notes

- Declarative `proxmox_vm_qemu` resource with fixed VMID and deterministic network/disk settings.

## Related Components

- `terraform/03-core-vms`
- `terraform/04-segmented-vms`

## Secrets Required

- `sudo_user_password` is passed from Terraform variable (`TF_VAR_sudo_user_password`).
