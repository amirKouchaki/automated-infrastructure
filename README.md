# Homelab Automation Platform

This repository provides a phased, idempotent homelab automation workflow built around Terraform, Ansible, and generated artifacts from `config/*.yaml` plus `.env`.

## Phases

1. `01-router` - Proxmox RouterOS VM provisioning
2. `02-router-config` - RouterOS interface/VLAN/NAT/firewall baseline configuration
3. `03-core-vms` - Linux VMs marked `is_core: true` in `config/vms.yaml`
4. `04-segmented-vms` - Linux VMs marked `is_core: false` in `config/vms.yaml`
5. `05-nexus-config` - Nexus apt/docker/raw repository configuration

## Key Rules

- Generated files under `generated/` are rebuildable, may include sensitive runtime data, and are gitignored.
- `ansible/ansible.cfg` is the default project Ansible config; `scripts/run-phase.sh` auto-selects it when root `ansible.cfg` is absent.
- Terraform credentials are sourced from environment variables (`.env` or shell env), not vault files.
- `ansible/vault/` is reserved for Ansible role/application secrets.
- Terraform roots are isolated by phase.
- Ansible roles are reusable; playbooks are thin orchestration layers.
- Config is split by concern under `config/` (see `config/README.md`).
- RouterOS egress policy is list-driven via `networking.internet_enabled_vlans`.
- Non-Iran egress is policy-routed through `external-vpn` L2TP using Iran CIDR exclusions.
- Admin WireGuard VPN is provisioned in `router-config` for full internal segment access and is explicitly excluded from external-vpn policy routing.
- Filesystem paths are config-owned and repository-relative; environment variables must not carry absolute paths.

## Quick Start

1. Copy `.env.example` to `.env`, then fill required values.
2. Edit files under `config/` for categorized defaults and topology.
   - Define per-VM `services` in `config/vms.yaml` for DNS and role service wiring.
   - Per service: set `type` (`internal`/`dmz`) and `endpoints` with `target_port`, `local_fqdn`, optional `public_fqdn`.
   - Set DNS zone allow-list via `DNS_ZONES` in `.env` (consumed by `config/app.yaml` `dns.zones`).
3. Run `make setup` (creates venv, installs Python deps and Ansible collections locally).
4. Run `make key-generate` to write WireGuard key values into `.env` (it prompts before overwriting existing keys).
5. Run `make validate`.
6. Run `make render`.
7. Optional: Run `make terraform-init-all` (render + `terraform init` for all discovered Terraform phase roots).
8. Run `make router-vm`.
9. Perform manual router bootstrap checkpoint (discover DHCP IP if needed).
10. Run `make router-config`.
11. Run `make core-vms`.
12. Run `make segmented-vms`.
13. Run `make bootstrap-seed` (apply `common` + `docker` on core Linux hosts only).
14. Run `make core-services` (deploy `bind9` + `nexus` + `gitlab` service roles only).
15. Run `make proxy-services` (apply `traefik` on reverse-proxy hosts and render Traefik routes for public endpoints defined in `config/vms.yaml`).
16. Run `make nexus-config` (configure Nexus repositories through the rendered Nexus UI endpoint).
17. Run `make gitlab-config` (create GitLab managed groups/projects and generated Argo CD read credentials).
18. Run `make gitops-sync` (force-publish local `kubernetes/gitops` projects to GitLab).
19. Run `make bootstrap-clients` (switch non-core hosts to bind9+nexus mirrors).
20. Optional: Run `make prepare-kubespray-install` (generate Kubespray install inventory under `generated/kubespray/install` from static vars + mapped endpoint overrides).
21. Optional: Run `make prepare-kubespray-files` (generate Kubespray `files.list` and mirror files into configured Nexus raw hosted repo endpoint).
22. Optional: Run `make kubespray-venv` once, then `make kubespray-install` to install Kubernetes with Kubespray.

Router bootstrap note:

- For first `router-config`, discover RouterOS DHCP IP manually and set:
  - `ROUTEROS_INITIAL_HOST_IP=<discovered-ip>`
  - `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true`
- After static IP is configured, set `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false`.
- RouterOS Terraform provider uses REST transport (`ROUTEROS_PROVIDER_SCHEME` and `ROUTEROS_PROVIDER_PORT`), not WinBox protocol.
- `router-config` requires L2TP policy-routing env values: `L2TP_SERVER`, `L2TP_USER`, `L2TP_PASSWORD`, `L2TP_SHARED_SECRET`.
- `router-config` requires WireGuard admin key pair values (written by `make key-generate`).
- `nexus-config` requires `NEXUS_ADMIN_PASSWORD` and optional `NEXUS_ADMIN_USERNAME` in `.env`.
- `gitops-sync` requires `GITLAB_TERRAFORM_TOKEN`; it force-pushes GitLab `main` from local GitOps directories and may leave credentials in `generated/gitops-sync`.
- WireGuard endpoint is always `routeros.static_host_ip` and port is fixed to `51820`.
- Admin WireGuard subnet defaults are `10.80.0.1/24` (router) and `10.80.0.2/32` (peer).
- Admin WireGuard client DNS is fixed to the `bind9` VM IP.
- After successful `router-config`, the generated admin client profile is written to `generated/wireguard/admin-vpn.conf`.

## Make Targets

- `make help` prints the execution order and target groups.
- `make setup` prepares local Ansible tooling in `.venv-ansible`.
- `make validate` validates config inputs.
- `make render` regenerates all `generated/` artifacts.
- `make terraform-init-all` renders config and runs `terraform init` for all discovered Terraform phase roots under `terraform/`.
- `make router-vm` runs Terraform phase 01.
- `make router-config` runs Terraform phase 02.
- `make core-vms` runs Terraform phase 03 (core `reverse_proxy` VMs receive bind9 DNS via per-VM cloud-init override).
- `make segmented-vms` runs Terraform phase 04.
- `make bootstrap-seed` applies `common` + `docker` roles on core Linux hosts only.
- `make core-services` deploys bind9+nexus+gitlab service roles only.
- `make gitops-sync` force-publishes declared local GitOps projects to GitLab.
- `make bootstrap-clients` bootstraps non-core Linux hosts with bind9+nexus mirrors.
- `make proxy-services` applies `traefik` role on reverse-proxy hosts.
- `make prepare-kubespray-install` prepares Kubespray install inventory from `config/kubespray_vars` and `config/kubespray-config.yml`.
- `make prepare-kubespray-files` generates Kubespray offline `files.list` and mirrors files to the config-defined Nexus raw endpoint.
- `make kubespray-venv` creates an isolated Kubespray Python environment from the vendored Kubespray requirements.
- `make kubespray-install` regenerates the Kubespray install inventory and runs Kubespray `cluster.yml`.
- `make gitops-bootstrap` installs bootstrap CRDs, installs Argo CD once, and applies the self-management Application.
- `make ansible` runs service sequencing in strict order (`bootstrap-seed -> core-services -> proxy-services -> nexus-config -> bootstrap-clients`).
- `make all` runs `validate + render`.
- `make key-generate` generates and writes stable WireGuard server/client key pairs into `.env`.

## Documentation Contract

Canonical docs live in `docs/00` through `docs/12`. Structural or behavior changes must update those docs and impacted component `README.md` files.
