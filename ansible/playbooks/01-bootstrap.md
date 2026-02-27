# Playbook 01 - Bootstrap

## Target Groups

- `linux_servers:&core`

## Roles Invoked

- `common`
- `docker`

## Variables Required

- Variables required by `common` defaults/overrides
- Variables required by `docker` defaults/overrides

## What It Changes

- Applies common host setup to core Linux VMs only
- Installs/configures Docker on core Linux VMs according to role settings

## What It Does Not Change

- Service-specific app deployment
- Router firewall policies
