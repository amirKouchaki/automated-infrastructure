# Terraform Structure

This directory contains Terraform **phase roots** plus shared modules.

## Layout

- `01-router/` - Phase 01, RouterOS VM provisioning
- `02-router-config/` - Phase 02, RouterOS network/firewall config
- `03-core-vms/` - Phase 03, core Linux VMs
- `04-segmented-vms/` - Phase 04, segmented Linux VMs
- `05-nexus-config/` - Phase 05, Nexus repository/config setup
- `modules/` - shared Terraform modules (not a runnable phase root)

## Conventions

- Phase roots should use `NN-name` naming (example: `06-foo`).
- A directory is treated as a Terraform phase root only if it has at least one top-level `*.tf` file.
- `modules/` is always excluded from phase discovery.

## How It Is Used

- `make terraform-init-all`:
  - runs render first,
  - discovers phase roots under `terraform/`,
  - initializes them in sorted order (numeric prefix, then name).
- Normal phase commands (`make router-vm`, `make core-vms`, etc.) are init-light:
  - if already initialized, init is skipped,
  - then `terraform plan` + confirmation + `apply` runs for that phase.
