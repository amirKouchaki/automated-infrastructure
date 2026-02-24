# Terraform Phase 05 - Nexus Config

## Responsibilities

- Configure Nexus repositories used by homelab clients:
  - APT proxy (upstream Arvan Ubuntu mirror)
  - Multiple Docker proxy repositories (for example docker/quay/k8s/ghcr)

## Does NOT Manage

- Service deployment of Nexus container.
- Nexus users/roles/policies beyond repository provisioning.

## Inputs

- Nexus endpoint and credentials (`nexus_url`, `nexus_username`, `nexus_password` or `nexus_password_file`)
  - In this repository flow, `nexus_url` is rendered from Nexus UI endpoint hostname (for example `https://registry.<domain>`), not direct VM IP.
- Registry FQDN context (`registry_fqdn`, `apt_fqdn`, `docker_fqdn`)
- APT repository name/upstream/distribution
- Docker proxy list (`docker_proxies`) with:
  - `name`
  - `http_port`
  - `index_type`
  - `remote_url`
  - These values are rendered from `config/app.yaml` (`nexus.*`) into generated tfvars.

## Outputs

- Phase status and FQDN/repository naming outputs for downstream operator visibility

## Idempotency Notes

- Repository resources are declarative and re-applying converges desired state.

## Related Components

- `ansible/roles/nexus`
- `docs/05-dns-design.md`

## Secrets Required

- `NEXUS_ADMIN_PASSWORD` should be provided via environment and exported as `TF_VAR_nexus_password` by phase runner.
