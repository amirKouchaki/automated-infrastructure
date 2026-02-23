# Playbook 04 - Bootstrap Client Hosts

## Target Groups

- `linux_servers:!bind9:!nexus:!reverse_proxy`
- `reverse_proxy:!bind9:!nexus`

## Roles Invoked

- `common`
- `docker`

## Variable Overrides

- Non-proxy clients:
  - `common_apt_mirror_uri` -> `https://apt.<domain>`
  - `docker_daemon_options.registry-mirrors` -> `https://docker.<domain>`
  - `docker_daemon_options.dns` -> generated `dns_server_ip` (bind9)
- Reverse-proxy clients:
  - keep Arvan apt mirror defaults from `common`
  - keep Arvan docker mirror defaults in `docker_daemon_options`
  - set `docker_daemon_options.dns` -> generated `dns_server_ip` (bind9)

## What It Changes

- Switches non-proxy hosts apt/docker mirrors to Nexus host-based endpoints
- Keeps reverse-proxy hosts on Arvan apt/docker mirrors
- Passes bind9 DNS to Docker daemon for container resolution

## What It Does Not Change

- Host resolver DNS selection (set by Terraform cloud-init policy)
- `bind9` and `nexus` hosts upstream mirror/DNS policy
- Core service deployment order
