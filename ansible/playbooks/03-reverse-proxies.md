# Playbook 03 - Reverse Proxies

## Target Groups

- `reverse_proxy`

## Roles Invoked

- `traefik`

## Variables Required

- `traefik_routes` passed to the role by the playbook
- Optional overrides under `traefik_routes[].params.traefik`

## What It Changes

- Deploys Traefik compose stack on `reverse_proxy` hosts
- Generates Traefik dynamic route files under `/opt/traefik/_data/dynamic/*.yml`
- Renders one dynamic file per route row

## What It Does Not Change

- Application-specific hardcoded presets in role code (for example Nextcloud-only mode)
- DNS source-of-truth or service ownership model
