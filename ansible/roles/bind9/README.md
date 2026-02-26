# Role - bind9

## Responsibilities

- Deploy Bind9 via Docker Compose v2.
- Render zone files from DNS records passed by playbook.
- Maintain bind-mounted data/config under `/opt/bind9/_data`.

## Does NOT Manage

- Service ownership (`services` is passed in by playbook from VM declarations).
- Traefik routing rules and certificates.
- Public DNS provider records.

## Inputs

- `bind9_dns_zones`:
  list of zones to manage (provided by playbook/config)
- `bind9_ns1_ip`
- `bind9_dns_records`:
  list of records with `fqdn`, `zone`, `name`, `target_ip`

## Outputs

- `/opt/bind9/docker-compose.yml`
- `/opt/bind9/_data/configs/zones/<zone>`
- Running Bind9 compose service

## Idempotency Notes

- Template rendering and directory/file tasks are deterministic.
- Compose deployment converges on reruns.
- Bind9 container restart is handler-driven and runs only when bind config/zone content changes.

## Related Components

- `config/vms.yaml`
- `generated/ansible/group_vars_all.yml`
- `ansible/playbooks/02-core-services.yml`
- `docs/05-dns-design.md`

## Secrets Required

- None for baseline role behavior.
