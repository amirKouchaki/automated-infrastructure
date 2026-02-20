# Role - nexus

## Responsibilities

- Manage Nexus container deployment baseline via Docker Compose v2.
- Enforce bind mount layout under `/opt/nexus/_data`.

## Does NOT Manage

- Repository/user/role creation inside Nexus.
- Reverse proxy/TLS policy for Nexus exposure.

## Inputs

- `nexus_enabled`
- `nexus_image` (required when enabled)

## Outputs

- `/opt/nexus/docker-compose.yml`
- `/opt/nexus/_data/`
- Running compose project when enabled

## Idempotency Notes

- Compose template and deployment are deterministic.
- Reruns converge to declared compose state.

## Related Components

- `terraform/05-nexus-config`
- `ansible/playbooks/02-core-services.yml`

## Secrets Required

- Future admin bootstrap credentials must be sourced from `ansible/vault/*.txt`.
