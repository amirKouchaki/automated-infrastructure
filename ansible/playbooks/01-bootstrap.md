# Playbook 01 - Bootstrap

## Target Groups

- `linux_servers`

## Roles Invoked

- `common`
- `docker`

## Variables Required

- Variables required by `common` defaults/overrides
- Variables required by `docker` defaults/overrides

## What It Changes

- Applies common host setup to all Linux VMs
- Installs/configures Docker according to your role settings

## What It Does Not Change

- Service-specific app deployment
- Router firewall policies
