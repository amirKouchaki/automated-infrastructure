# Playbook 02 - Core Services

## Target Groups

- `bind9:nexus` (bootstrap seed pass)
- `bind9`
- `registry`

## Roles Invoked

- `common`
- `docker`
- `bind9`
- `nexus`

## Variables Required

- Global flattened `services` list from `generated/ansible/group_vars_all.yml`
- Generated DNS inputs:
  - `dns_records`
  - `bind9_zones`
- Bind9 receives `bind9_dns_records` and `bind9_dns_zones`
- Nexus role is configured by its own role variables only (for example `nexus_compose_port_bindings`).

## What It Changes

- Runs seed bootstrap (`common` + `docker`) on `bind9` and `registry`
- Renders bind9 compose stack and zone records from VM-declared services
- Renders nexus compose stack under `/opt/nexus` using role-owned defaults/variables
- Publishes Nexus UI (`8081`) and Docker group connector (`5001`) ports for internal ingress routing
- Starts core service compose projects

## What It Does Not Change

- Service ownership model (source remains `config/vms.yaml` per VM)
- Nexus repository provisioning (managed in Terraform phase `05-nexus-config`)
- Nexus users/roles/policies
