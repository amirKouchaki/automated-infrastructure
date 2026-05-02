# Playbook 02 - Core Services

## Target Groups

- `bind9`
- `registry`
- `gitlab`

## Roles Invoked

- `bind9`
- `nexus`
- `gitlab`

## Variables Required

- Global flattened `services` list from `generated/ansible/group_vars_all.yml`
- Generated DNS inputs:
  - `dns_records`
  - `bind9_zones`
- Bind9 receives `bind9_dns_records` and `bind9_dns_zones`
- Nexus role is configured by its own role variables only (for example `nexus_compose_port_bindings`).
- GitLab external domain is derived from the rendered `gitlab.ui` service endpoint.

## What It Changes

- Renders bind9 compose stack and zone records from VM-declared services
- Renders nexus compose stack under `/opt/nexus` using role-owned defaults/variables
- Renders GitLab compose stack under `/opt/gitlab`
- Publishes Nexus service ports and GitLab web/SSH ports for proxy and public routing
- Starts core service compose projects

## What It Does Not Change

- Service ownership model (source remains `config/vms.yaml` per VM)
- Nexus repository provisioning (managed in Terraform phase `05-nexus-config`)
- Nexus users/roles/policies
- GitLab project/user setup, runner token rotation, and repository mirror jobs
