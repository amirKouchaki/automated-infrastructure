# 08 - Conventions

## Naming

- VM names are globally unique.
- Nexus-related public DNS names are host-based and derived from `config/endpoints.yaml` route entries (`public_fqdn`):
  - example: `registry.example.com` (Nexus UI)
  - example: `apt.example.com` (APT proxy endpoint)
  - example: `docker.example.com` (Docker mirror endpoint)
- Nexus repository names must be kebab-case only (lowercase letters, numbers, hyphens).
- Docker proxy repository naming pattern is `docker-proxy-<name>`.

## VMID Rules

- `starting_vm_id` default: `2000`
- Router VMID: `starting_vm_id`
- VLAN base: `starting_vm_id + (vlan_tag * 10)`
- VMID: `vlan_base + vmid_offset`
- `vmid_offset` range: `0..99`

## Directories

- Config sources: `config/*.yaml` + `.env`
- Generated outputs: `generated/`
- Generated WireGuard client profile: `generated/wireguard/admin-vpn.conf`
- Terraform roots: `terraform/NN-*`
- Ansible roles: `ansible/roles/<role>`
- Service compose path convention: `/opt/<service>/docker-compose.yml` and `/opt/<service>/_data`

## Networking Naming

- RouterOS VLAN interfaces use exact VLAN names (`dmz`, `internal-ingress`, etc.).
- Inter-VLAN allow-list objects use `src_vlan_name` and `dst_vlan_name`.
- Internet egress allow-list uses `networking.internet_enabled_vlans`.

## Path Rules

- Never pass absolute filesystem paths via environment variables.
- Path inputs in config must be repository-relative.
- Path validation rejects absolute paths and repo-escape patterns.

## VM Phase Selection

- VM definitions include `is_core` boolean in `config/vms.yaml`.
- `is_core: true` routes VM to Terraform phase `03-core-vms`.
- `is_core: false` routes VM to Terraform phase `04-segmented-vms`.
- `host_offset` in VM config maps to `192.168.<vlan_tag>.<host_offset>`.
- `disk_profiles` is required per VM and includes `efi`, `main`, and `cloudinit`.
- `disk_profiles` values are profile keys from `defaults.disks` (kebab-case form); `vm_drives` in VM config is accepted and normalized to `vm-drives`.
- No disk profile names are hardcoded; any profile key under `defaults.disks` is valid.
- Proxmox storage identifiers stay in `defaults.disks.<profile>.storage_pool` (for example `vm-drives`).
- `disk_profiles.efi` maps to EFI disk storage, `disk_profiles.main` maps to main disk storage, and `disk_profiles.cloudinit` maps to cloud-init storage.

## Inventory Contract

- Generated Ansible inventory host vars must stay minimal: `ansible_host`, `ansible_user`.
- VM metadata (`vmid`, `vlan_name`, `vlan_tag`, `is_core`, `ansible_groups`) belongs in `generated/metadata.json`, not inventory host vars.
- Any `ansible_groups` value that exactly matches a host name is omitted from generated inventory groups to avoid Ansible group/host name collisions.

## Endpoint Contract

- Routable endpoints are declared in `config/endpoints.yaml`.
- `endpoint_edges` define VM Traefik edges where client traffic enters.
- `endpoint_backends` define VM backends, VIP backends, and Traefik internal services.
- Stable endpoint refs are `endpoints.<service>.routes.<route>`, rendered as `<service>.<route>` such as `nexus.apt`.
- Edge `access_zone` (`internal` or `dmz`) drives proxy-access classification.
- Route-level `traefik` settings merge over endpoint defaults and support:
  - `entry_points` or `entrypoints`
  - `tls`
  - `cert_resolver`
  - `service`
  - `service_url`
  - `add_prefix`
- Rendered global vars include `services` and `traefik_routes` for VM Traefik routes.
- Rendered global vars include `all_services` for the full endpoint catalog.
- Rendered global vars also include `dns_records` and `bind9_zones` for Bind9.
- Rendered global vars include explicit client mirror contract values from `defaults.yaml`:
  - `client_apt_mirror_uri` from `defaults.client_apt_mirror_uri`
  - `client_docker_mirror_uri` from `defaults.client_docker_mirror_uri`
  - `client_pip_index_url` from `defaults.client_pip_index_url`
  - Prefer endpoint transform tokens, for example `@{endpoint:nexus.apt.url}`, `@{endpoint:nexus.docker.url}`, and `@{endpoint:nexus.pip.url}/simple`.
- Service/DNS roles consume generated `services`/DNS data.
- Application roles (for example Nexus) keep role-owned runtime variables and do not depend on project service metadata.
- Compose port bindings in application roles are pass-through role variables; avoid strict validation logic in role tasks.

## Nexus Repository Access Convention

- Default policy: enable anonymous mode in Nexus for client-facing access.
- Do not attempt to mutate internal Nexus role `nx-anonymous` in Terraform (`terraform/05-nexus-config`).
- If additional anonymous repository privileges are needed beyond Nexus defaults, implement a dedicated custom role + custom user and bind anonymous mode to that user.
