# 02 - Execution Flow

## Order of Operations

1. Copy `.env.example` to `.env` and update values.
2. Update `config/*.yaml` categorized configuration files.
3. Run setup: `make setup`.
4. Generate admin WireGuard key pairs: `make key-generate`.
5. Validate config: `make validate`.
6. Run render pipeline: `make render`.
7. Optional Terraform init warm-up for all phases: `make terraform-init-all`.
8. Apply Terraform phase 01: `make router-vm`.
9. Perform manual router bootstrap checkpoint.
10. Apply Terraform phase 02: `make router-config`.
11. Apply Terraform phase 03: `make core-vms`.
12. Apply Terraform phase 04: `make segmented-vms`.
13. Bootstrap core hosts (`common` + `docker` on core VMs only): `make bootstrap-seed`.
14. Deploy core services (bind9+nexus+gitlab): `make core-services`.
15. Deploy reverse proxies (Traefik role): `make proxy-services`.
16. Configure Nexus repositories through rendered Nexus UI endpoint: `make nexus-config`.
17. Bootstrap remaining non-core Linux hosts to use bind9+nexus mirrors: `make bootstrap-clients`.
18. Optional Kubespray install inventory preparation: `make prepare-kubespray-install`.
19. Optional Kubespray offline file preparation and mirror sync: `make prepare-kubespray-files`.
20. Optional Kubespray tooling setup: `make kubespray-venv`.
21. Optional Kubernetes install: `make kubespray-install`.

## Phase Targets and Meaning

Terraform targets:

- `make router-vm`: Phase 01, creates RouterOS VM in Proxmox (`terraform plan` + confirmation prompt before apply).
- `make router-config`: Phase 02, configures RouterOS interfaces, bridge, VLAN gateways, NAT, and baseline firewall (`terraform plan` + confirmation prompt before apply).
- `make core-vms`: Phase 03, creates Linux VMs where `is_core: true` (`terraform plan` + confirmation prompt before apply). Core `reverse_proxy` VMs receive bind9 DNS via per-VM cloud-init override in this phase.
- `make segmented-vms`: Phase 04, creates Linux VMs where `is_core: false` (`terraform plan` + confirmation prompt before apply).
- `make nexus-config`: Phase 05, configures Nexus apt/docker/raw repositories and connectors (`terraform plan` + confirmation prompt before apply).
- `make terraform-init-all`: renders config and initializes all discovered Terraform phase roots in sorted phase order.

Ansible targets:

- `make bootstrap-seed`: runs `ansible/playbooks/01-bootstrap.yml` (`common` + `docker` on `linux_servers:&core`).
- `make core-services`: runs `ansible/playbooks/02-core-services.yml`.
- `make bootstrap-clients`: runs `ansible/playbooks/04-bootstrap-clients.yml`.
- `make proxy-services`: runs `ansible/playbooks/03-reverse-proxies.yml` (`traefik` on `reverse_proxy`).
- `make prepare-kubespray-install`: runs `scripts/prepare_kubespray_install.py` to generate `generated/kubespray/install` from Kubespray sample inventory + `config/kubespray_vars` + `config/kubespray-config.yml`.
- `make prepare-kubespray-files`: runs `scripts/prepare_kubespray_files.py` to generate `files.list` and mirror missing files to Nexus raw repo via SSH on Nexus host.
- `make kubespray-venv`: creates `.venv-kubespray` and installs the vendored Kubespray Python requirements.
- `make kubespray-install`: regenerates the install inventory, then runs Kubespray `cluster.yml` with `generated/kubespray/install/hosts.yaml`.

## Notes

- `router-config` can target `routeros_static_host_ip` (default) or initial IP override during first-time bootstrap.
- RouterOS provider transport defaults to `https:443`; override with `ROUTEROS_PROVIDER_SCHEME` and `ROUTEROS_PROVIDER_PORT` if your REST service is exposed differently.
- `router-config` now requires L2TP env values for policy routing: `L2TP_SERVER`, `L2TP_USER`, `L2TP_PASSWORD`, `L2TP_SHARED_SECRET`.
- `router-config` requires WireGuard admin key pair env values; generate and write them with `make key-generate` (prompted before overwrite).
- `nexus-config` requires `NEXUS_ADMIN_PASSWORD` and optional `NEXUS_ADMIN_USERNAME` in `.env`.
- `prepare-kubespray-install` requires valid `config/kubespray-config.yml` mappings and existing static files in `config/kubespray_vars/{all,k8s_cluster}/`.
- `prepare-kubespray-files` requires `NEXUS_ADMIN_PASSWORD` (and optionally `NEXUS_ADMIN_USERNAME`) for Nexus upload authentication.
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
- GitLab web/SSH port mapping is role-owned and GitLab external domain derives from `gitlab.ui`.
- VM phase routing is automatic: `is_core: true` goes to `core-vms`, `is_core: false` goes to `segmented-vms`.
- Use the descriptive Makefile targets (`make router-vm`, `make core-services`, etc.) as the primary execution interface.
- Generated artifacts are gitignored and must be rebuilt, not committed.
