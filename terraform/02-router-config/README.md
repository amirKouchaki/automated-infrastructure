# Terraform Phase 02 - Router Config

## Responsibilities

- Configure RouterOS interface names (WAN/LAN).
- Build LAN bridge and attach LAN interface.
- Create VLAN interfaces and assign gateway IPs.
- Apply static WAN IP baseline.
- Apply minimal NAT + firewall bootstrap policy.

## Does NOT Manage

- Final inter-VLAN policy matrix (only optional allow-list scaffold exists).
- Full VPN setup and policy.
- Advanced routing and service-specific firewall policy.

## Inputs

- RouterOS host connectivity parameters
- RouterOS admin credential from environment variable `ROUTEROS_PASSWORD` (mapped to `TF_VAR_routeros_password`)
- VLAN definitions generated from `config/*.yaml` + `.env`
- Optional inter-VLAN allow-list matrix

## Outputs

- Configured RouterOS host used by provider
- WAN/LAN interface references
- VLAN interface names

## Idempotency Notes

- Designed for convergent re-apply on stable RouterOS state.
- Minimal rules are deterministic and generated from structured inputs.

## Related Components

- `terraform/01-router`
- `docs/06-firewall-matrix.md`

## Secrets Required

- `ROUTEROS_PASSWORD` provided via shell environment or `.env` during phase execution

## Bootstrap Note

If RouterOS provider cannot reach static host before static IP is set, run once with `use_initial_host_for_bootstrap=true` targeting the initial host IP.
