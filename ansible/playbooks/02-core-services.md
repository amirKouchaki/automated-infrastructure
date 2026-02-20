# Playbook 02 - Core Services

## Target Groups

- `bind9`
- `registry`

## Roles Invoked

- `bind9`
- `nexus`

## Variables Required

- `bind9_enabled`, `bind9_image`
- `nexus_enabled`, `nexus_image`

## What It Changes

- Renders compose stacks under `/opt/bind9` and `/opt/nexus`
- Starts compose projects when corresponding `*_enabled` is true

## What It Does Not Change

- DNS record design and zone contents (user input required)
- Nexus repos/users/policies (user input required)
