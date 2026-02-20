# Terraform Phase 05 - Nexus Config

## Responsibilities

- Scaffold Nexus provider wiring and phase isolation.

## Does NOT Manage

- Nexus repositories, users, roles, or policies.
- Service deployment of Nexus container.

## Inputs

- Nexus endpoint and credentials (when enabled)
- Domain and registry FQDN context

## Outputs

- Phase status and registry FQDN echo output

## Idempotency Notes

- Baseline creates no mutable Nexus resources.
- Safe no-op when `nexus_enabled = false`.

## Related Components

- `ansible/roles/nexus`
- `docs/05-dns-design.md`

## Secrets Required

- Provider credentials should be supplied via Terraform environment variables when this phase is enabled.
