# 02 - Execution Flow

## Order of Operations

1. Copy `.env.example` to `.env` and update values.
2. Update `config/*.yaml` categorized configuration files.
3. Run setup: `make setup`.
4. Generate admin WireGuard key pairs: `make key-generate`.
5. Validate config: `make validate`.
6. Run render pipeline: `make render`.
7. Apply Terraform phase 01: `make router-vm`.
8. Perform manual router bootstrap checkpoint.
9. Apply Terraform phase 02: `make router-config`.
10. Apply Terraform phase 03: `make core-vms`.
11. Apply Terraform phase 04: `make segmented-vms`.
12. Bootstrap and deploy core services (bind9+nexus): `make core-services`.
13. Deploy reverse proxies (`common` + `docker` + `traefik`): `make proxy-services`.
14. Configure Nexus repositories through rendered Nexus UI endpoint: `make nexus-config`.
15. Bootstrap remaining non-proxy Linux hosts to use bind9+nexus mirrors: `make bootstrap-clients`.
16. Optional Kubespray offline file list generation: `make kubespray-offline-list`.
17. Optional Kubespray offline file mirror sync to Nexus raw repo: `make kubespray-offline-sync`.

## Phase Targets and Meaning

Terraform targets:

- `make router-vm`: Phase 01, creates RouterOS VM in Proxmox.
- `make router-config`: Phase 02, configures RouterOS interfaces, bridge, VLAN gateways, NAT, and baseline firewall.
- `make core-vms`: Phase 03, creates Linux VMs where `is_core: true`.
- `make segmented-vms`: Phase 04, creates Linux VMs where `is_core: false`.
- `make nexus-config`: Phase 05, configures Nexus apt/docker/raw repositories and connectors.

Ansible targets:

- `make core-services`: runs `ansible/playbooks/02-core-services.yml`.
- `make bootstrap-clients`: runs `ansible/playbooks/04-bootstrap-clients.yml`.
- `make proxy-services`: runs `ansible/playbooks/03-reverse-proxies.yml` (`common` + `docker` + `traefik` on `reverse_proxy`).
- `make kubespray-offline-list`: runs `scripts/kubespray_offline.py list` using rendered config.
- `make kubespray-offline-sync`: runs `scripts/kubespray_offline.py sync` using rendered config.

## Notes

- `router-config` can target `routeros_static_host_ip` (default) or initial IP override during first-time bootstrap.
- RouterOS provider transport defaults to `https:443`; override with `ROUTEROS_PROVIDER_SCHEME` and `ROUTEROS_PROVIDER_PORT` if your REST service is exposed differently.
- `router-config` now requires L2TP env values for policy routing: `L2TP_SERVER`, `L2TP_USER`, `L2TP_PASSWORD`, `L2TP_SHARED_SECRET`.
- `router-config` requires WireGuard admin key pair env values; generate and write them with `make key-generate` (prompted before overwrite).
- `nexus-config` requires `NEXUS_ADMIN_PASSWORD` and optional `NEXUS_ADMIN_USERNAME` in `.env`.
- `kubespray-offline-sync` requires `NEXUS_ADMIN_PASSWORD` (and optionally `NEXUS_ADMIN_USERNAME`) for Nexus upload authentication.
- WireGuard endpoint is fixed to `routeros.static_host_ip` and port is fixed to `51820`.
- After successful `router-config`, admin VPN client profile is exported to `generated/wireguard/admin-vpn.conf`.
- For first-time router bootstrap, discover DHCP IP manually and set:
  - `ROUTEROS_INITIAL_HOST_IP=<discovered-ip>`
  - `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true`
- Manual checkpoint is mandatory between `router-vm` and `router-config`.
- After static IP is configured, set `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false`.
- Generated inventory is the authoritative Ansible inventory input.
- Generated inventory host vars are SSH-only (`ansible_host`, `ansible_user`).
- Non-SSH infrastructure metadata (VMID/VLAN/core flags) is emitted to `generated/metadata.json`.
- Per-VM service endpoint entries from `config/vms.yaml` are flattened into `generated/ansible/group_vars_all.yml` (`services`) and DNS materialized as `dns_records`/`bind9_zones`.
- Nexus compose port mapping is role-owned and managed by Nexus role defaults/variables.
- VM phase routing is automatic: `is_core: true` goes to `core-vms`, `is_core: false` goes to `segmented-vms`.
- Use the descriptive Makefile targets (`make router-vm`, `make core-services`, etc.) as the primary execution interface.
- Legacy aliases (`tf01..tf05`, `ansible-bootstrap/seed/core/clients/proxies`) are compatibility-only.
- Generated artifacts are gitignored and must be rebuilt, not committed.
