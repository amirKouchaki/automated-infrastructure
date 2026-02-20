# 08 - Conventions

## Naming

- VM names are globally unique.
- Registry host DNS name is `registry.mumla.ir` (record creation deferred until user confirms full list).

## VMID Rules

- `starting_vm_id` default: `2000`
- Router VMID: `starting_vm_id`
- VLAN base: `starting_vm_id + (vlan_tag * 10)`
- VMID: `vlan_base + vmid_offset`
- `vmid_offset` range: `0..99`

## Directories

- Config sources: `config/*.yaml` + `.env`
- Generated outputs: `generated/`
- Terraform roots: `terraform/NN-*`
- Ansible roles: `ansible/roles/<role>`
- Service compose path convention: `/opt/<service>/docker-compose.yml` and `/opt/<service>/_data`

## VM Phase Selection

- VM definitions include `is_core` boolean in `config/vms.yaml`.
- `is_core: true` routes VM to Terraform phase `03-core-vms`.
- `is_core: false` routes VM to Terraform phase `04-segmented-vms`.
- `host_offset` in VM config maps to `192.168.<vlan_tag>.<host_offset>`.
- If `disk_profile` is omitted, default profile is `vm_drives`.
