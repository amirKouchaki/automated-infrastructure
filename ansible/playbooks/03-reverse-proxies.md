# Playbook 03 - Reverse Proxies

## Target Groups

- `reverse_proxy`

## Roles Invoked

- `common`
- `docker`
- `traefik`

## Variables Required

- `services` endpoint rows from `generated/ansible/group_vars_all.yml`
- Optional overrides under `services[].params.traefik`

## What It Changes

- Ensures reverse-proxy hosts have baseline packages/users (`common`)
- Ensures Docker engine/daemon configuration is present on reverse-proxy hosts (`docker`)
- Deploys Traefik compose stack on `reverse_proxy` hosts
- Generates Traefik dynamic route files under `/opt/traefik/_data/dynamic/*.yml`
- Renders one dynamic file per endpoint row

## What It Does Not Change

- Application-specific hardcoded presets in role code (for example Nextcloud-only mode)
- DNS source-of-truth or service ownership model
