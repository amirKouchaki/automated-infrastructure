# Role - nexus

## Responsibilities

- Deploy Nexus Repository Manager via Docker Compose v2.
- Manage Nexus bind-mounted data/config layout under `/opt/nexus/_data`.
- Render Nexus compose configuration from role variables.
- Manage compose port exposure through Nexus role variables.

## Does NOT Manage

- Nexus repository/user/permission model inside Nexus.
- Reverse proxy routing/certificates.
- DNS/Traefik service ownership (source remains `config/vms.yaml`).

## Inputs

- `nexus_base_path` (default `/opt/nexus`)
- `nexus_data_relative_path` (default `./_data`)
- `nexus_image_tag`
- `nexus_container_name`
- `nexus_container_user`, `nexus_container_user_group`
- `nexus_max_ram`
- `nexus_networks`
- `nexus_compose_port_bindings` (role-owned binding list)
  - format:
    - `published` (host port)
    - `target` (container port)
    - optional `protocol` (`tcp` or `udp`)
  - role treats these as pass-through compose settings and does not enforce port validation rules

## Outputs

- `/opt/nexus/docker-compose.yml`
- `/opt/nexus/_data/data`
- `/opt/nexus/_data/configs/nexus.properties`
- `/opt/nexus/_data/configs/nexus.secrets.json`
- Running Nexus container via compose project at `/opt/nexus`

## Idempotency Notes

- File/directory tasks converge on rerun.
- Compose deployment converges to rendered desired state.
- Port mapping is deterministic from `nexus_compose_port_bindings`.

## Related Components

- `ansible/playbooks/02-core-services.yml`
- `ansible/roles/nexus/defaults/main.yml`

## Secrets Required

- Vault material required by `nexus.secrets.json.j2` (encrypted content).
- Any future runtime credentials must remain under `ansible/vault/`.
