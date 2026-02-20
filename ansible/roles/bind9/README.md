# Role - bind9

## Responsibilities

- Manage Bind9 container deployment using Docker Compose v2.
- Maintain bind mount layout under `/opt/bind9/_data`.

## Does NOT Manage

- Final zone file and private record definitions without user-provided DNS inventory.
- Public DNS management.

## Inputs

- `bind9_enabled`
- `bind9_image` (required when enabled)
- Domain and record definitions (to be provided)

## Outputs

- `/opt/bind9/docker-compose.yml`
- `/opt/bind9/_data/`
- Running compose project when enabled

## Idempotency Notes

- Uses deterministic template rendering and `community.docker.docker_compose_v2`.
- Safe to rerun with unchanged inputs.

## Related Components

- `docs/05-dns-design.md`
- `ansible/playbooks/02-core-services.yml`

## Secrets Required

- None for baseline scaffold.
- Future TSIG/RNDC secrets (if used) must be provided via `ansible/vault/` files.
