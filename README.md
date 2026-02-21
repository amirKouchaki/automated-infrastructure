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
- Terraform credentials are sourced from environment variables (`.env` or shell env), not vault files.
- `ansible/vault/` is reserved for Ansible role/application secrets.
- Terraform roots are isolated by phase.
- Ansible roles are reusable; playbooks are thin orchestration layers.
- Config is split by concern under `config/` (see `config/README.md`).
- RouterOS egress policy is list-driven via `networking.internet_enabled_vlans`.
- Non-Iran TCP egress is policy-routed through `external-vpn` L2TP using Iran CIDR exclusions.
- Filesystem paths are config-owned and repository-relative; environment variables must not carry absolute paths.

## Quick Start

1. Copy `.env.example` to `.env`, then fill required values.
2. Edit files under `config/` for categorized defaults and topology.
3. Run `make setup` (creates venv, installs Python deps and Ansible collections locally).
4. Run `make validate`.
5. Run `make render`.
6. Run `make infra-stage1` (`router-vm` only).
7. Perform manual router bootstrap checkpoint (discover DHCP IP if needed).
8. Run `make infra-stage2` (`router-config -> core-vms -> segmented-vms -> nexus-config`).
9. Run `make ansible` (`bootstrap-hosts -> core-services -> proxy-services`).

Router bootstrap note:

- For first `router-config`, discover RouterOS DHCP IP manually and set:
  - `ROUTEROS_INITIAL_HOST_IP=<discovered-ip>`
  - `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=true`
- After static IP is configured, set `ROUTEROS_USE_INITIAL_HOST_FOR_BOOTSTRAP=false`.
- RouterOS Terraform provider uses REST transport (`ROUTEROS_PROVIDER_SCHEME` and `ROUTEROS_PROVIDER_PORT`), not WinBox protocol.
- `router-config` also requires L2TP policy-routing env values: `L2TP_SERVER`, `L2TP_USER`, `L2TP_PASSWORD`, `L2TP_SHARED_SECRET`.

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
- Legacy aliases still work: `tf01..tf05`, `ansible-bootstrap`, `ansible-core`, `ansible-proxies`.

## Documentation Contract

Canonical docs live in `docs/00` through `docs/09`. Structural or behavior changes must update those docs and impacted component `README.md` files.
