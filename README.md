# Homelab Automation Platform

This repository provides a phased, idempotent homelab automation workflow built around Terraform, Ansible, and generated artifacts from `config/*.yaml` plus `.env`.

## Phases

1. `01-router` - Proxmox RouterOS VM provisioning
2. `02-router-config` - RouterOS interface/VLAN/NAT/firewall baseline configuration
3. `03-core-vms` - Linux VMs marked `is_core: true` in `config/vms.yaml`
4. `04-segmented-vms` - Linux VMs marked `is_core: false` in `config/vms.yaml`
5. `05-nexus-config` - Nexus provider wiring scaffold

## Key Rules

- Generated files under `generated/` are rebuildable; do not edit them manually.
- Terraform credentials are sourced from environment variables (`.env` or shell env), not vault files.
- `ansible/vault/` is reserved for Ansible role/application secrets.
- Terraform roots are isolated by phase.
- Ansible roles are reusable; playbooks are thin orchestration layers.
- Config is split by concern under `config/` (see `config/README.md`).

## Quick Start

1. Copy `.env.example` to `.env`, then fill required values.
2. Edit files under `config/` for categorized defaults and topology.
3. Run `./scripts/run-phase.sh render`.
4. Apply phases in order with `./scripts/run-phase.sh tf01` through `tf05`.
5. Run Ansible playbooks with `./scripts/run-phase.sh ansible-bootstrap`, `ansible-core`, and `ansible-proxies`.

## Documentation Contract

Canonical docs live in `docs/00` through `docs/08`. Structural or behavior changes must update those docs and impacted component `README.md` files.
