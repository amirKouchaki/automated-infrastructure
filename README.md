# Homelab Automation Platform

This repository provides a phased, idempotent homelab automation workflow built around Terraform, Ansible, and generated artifacts from `config/*.yaml` plus `.env`.

## Phases

1. `01-router` - Proxmox RouterOS VM provisioning
2. `02-router-config` - RouterOS interface/VLAN/NAT/firewall baseline configuration
3. `03-core-vms` - Linux VMs marked `is_core: true` in `config/vms.yaml`
4. `04-segmented-vms` - Linux VMs marked `is_core: false` in `config/vms.yaml`
5. `05-nexus-config` - Nexus provider wiring scaffold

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
   - Set DNS zone allow-list in `config/app.yaml` (`dns.zones`).
3. Run `make setup` (creates venv, installs Python deps and Ansible collections locally).
4. Run `make key-generate` to write WireGuard key values into `.env` (it prompts before overwriting existing keys).
5. Run `make validate`.
6. Run `make render`.
7. Run `make infra-stage1` (`router-vm` only).
8. Perform manual router bootstrap checkpoint (discover DHCP IP if needed).
9. Run `make infra-stage2` (`router-config -> core-vms -> segmented-vms -> nexus-config`).
10. Run `make ansible` (`bootstrap-hosts -> core-services -> proxy-services`).

Router bootstrap note:

- For first `router-config`, discover RouterOS DHCP IP manually and set:
  - `ROUTEROS_INITIAL_HOST_IP=<discovered-ip>`
  - `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true`
- After static IP is configured, set `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false`.
- RouterOS Terraform provider uses REST transport (`ROUTEROS_PROVIDER_SCHEME` and `ROUTEROS_PROVIDER_PORT`), not WinBox protocol.
- `router-config` requires L2TP policy-routing env values: `L2TP_SERVER`, `L2TP_USER`, `L2TP_PASSWORD`, `L2TP_SHARED_SECRET`.
- `router-config` requires WireGuard admin key pair values (written by `make key-generate`).
- WireGuard endpoint is always `routeros.static_host_ip` and port is fixed to `51820`.
- Admin WireGuard subnet defaults are `10.80.0.1/24` (router) and `10.80.0.2/32` (peer).
- Admin WireGuard client DNS is fixed to the `bind9` VM IP.
- After successful `router-config`, the generated admin client profile is written to `generated/wireguard/admin-vpn.conf`.

## Make Targets

- `make help` prints the execution order and target groups.
- `make setup` prepares local Ansible tooling in `.venv-ansible`.
- `make validate` validates config inputs.
- `make render` regenerates all `generated/` artifacts.
- `make infra-stage1` runs only Terraform phase 01.
- `make infra-stage2` runs Terraform phases 02-05.
- `make infra` is a compatibility alias for stage1 + manual checkpoint reminder.
- `make ansible` runs Ansible phases in strict order.
- `make all` runs `validate + render + infra` and stops at manual checkpoint.
- `make key-generate` generates and writes stable WireGuard server/client key pairs into `.env`.
- Legacy aliases still work: `tf01..tf05`, `ansible-bootstrap`, `ansible-core`, `ansible-proxies`.

## Documentation Contract

Canonical docs live in `docs/00` through `docs/09`. Structural or behavior changes must update those docs and impacted component `README.md` files.
