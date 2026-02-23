# 01 - Architecture

## Platform Layers

- Configuration source of truth:
  - categorized config files in `config/*.yaml`
  - runtime environment variables from `.env` (gitignored)
- Configuration template: `.env.example`
- Validation and rendering: `scripts/validate-config.py`, `scripts/render-config.py`
- Provisioning: phased Terraform roots in `terraform/`
- Configuration management: Ansible roles and playbooks in `ansible/`

## Phase Isolation

Each Terraform phase is an isolated state root:

- `terraform/01-router`
- `terraform/02-router-config`
- `terraform/03-core-vms`
- `terraform/04-segmented-vms`
- `terraform/05-nexus-config`

## Core Components

- RouterOS CHR VM on Proxmox
- Segmented VLAN network model
- Core service VMs: Bind9, Registry, DMZ proxy, Internal proxy, Homelab essentials
- Phase split for Linux VMs is data-driven by `is_core` flag in `config/vms.yaml`
- Reverse proxies are intentionally split across `dmz-rp-1` and `internal-proxy-1`
- Docker Compose based service deployment via Ansible

## Current Scope

Baseline includes provisioning, RouterOS VLAN/firewall policy, protocol-agnostic L2TP policy-routing for non-Iran destinations, admin WireGuard VPN access, inventory generation, phased Ansible bootstrap/service orchestration, and Nexus apt/docker repository configuration.
