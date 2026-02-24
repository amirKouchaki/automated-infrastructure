# Terraform Phase 05 - Nexus Config

## Responsibilities

- Configure Nexus repositories used by homelab clients:
  - APT proxy (upstream Arvan Ubuntu mirror)
  - Multiple Docker proxy repositories (for example docker/quay/k8s/ghcr)
- Configure anonymous access baseline for managed repositories:
  - enable Nexus anonymous access
  - keep anonymous user as `anonymous` (Nexus internal role behavior)

## Does NOT Manage

- Service deployment of Nexus container.
- Nexus users/roles/policies beyond anonymous-mode enablement.

## Inputs

- Nexus endpoint and credentials (`nexus_url`, `nexus_username`, `nexus_password` or `nexus_password_file`)
  - In this repository flow, `nexus_url` is rendered from Nexus UI endpoint hostname (for example `https://registry.mumla.ir`), not direct VM IP.
- APT repository name/upstream/distribution
  - `distribution` is rendered from `NEXUS_APT_DISTRIBUTION` (via `config/app.yaml`), default `noble`.
- Docker proxy list (`docker_proxies`) with:
  - `name`
  - `http_port`
  - `index_type`
  - `remote_url`
  - Docker repository naming pattern is `docker-proxy-<name>` (hyphen only).
  - These values are rendered from `config/app.yaml` (`nexus.*`) into generated tfvars.

## Provider Version

- Terraform provider `datadrivers/nexus` is constrained to `~> 2.7.0` in `providers.tf`.

## Outputs

- Phase status and repository naming outputs for downstream operator visibility

## Idempotency Notes

- Repository resources are declarative and re-applying converges desired state.
- Anonymous-mode enablement is declarative and re-applying converges desired state.

## Anonymous Access Policy

- Default behavior: anonymous mode is enabled (`user_id = anonymous`).
- Nexus internal role `nx-anonymous` is immutable via API/provider and must not be modified in this phase.
- If custom anonymous repository privileges are required, use a dedicated custom role + user and point `nexus_security_anonymous.user_id` to that custom user.

## Related Components

- `ansible/roles/nexus`
- `docs/05-dns-design.md`

## Secrets Required

- `NEXUS_ADMIN_PASSWORD` should be provided via environment and exported as `TF_VAR_nexus_password` by phase runner.
