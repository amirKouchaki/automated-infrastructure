# Playbook 04 - Bootstrap Client Hosts

## Target Groups

- Common play: `linux_servers:!bind9:!nexus:!reverse_proxy`
- Docker play: `linux_servers:!bind9:!nexus:!reverse_proxy:!k8s_cluster`

## Roles Invoked

- `common`
- `docker`

## Variable Overrides

- Non-proxy clients:
  - `common_apt_mirror_uri` -> `client_apt_mirror_uri` (rendered from `services` nexus `apt` endpoint)
  - `docker` role excludes `k8s_cluster`
  - `docker_daemon_options.registry-mirrors` -> `client_docker_mirror_uri` (rendered from `services` nexus `docker` endpoint)
  - `docker_daemon_options.dns` -> generated `dns_server_ip` (bind9)

## What It Changes

- Switches non-proxy hosts apt/docker mirrors to Nexus host-based endpoints
- Runs `common` role on Kubernetes nodes but does not install Docker on `k8s_cluster`
- Passes bind9 DNS to Docker daemon for container resolution
- Fails fast if rendered mirror URI contract is missing or ambiguous

## What It Does Not Change

- Host resolver DNS selection (set by Terraform cloud-init policy)
- `bind9` and `nexus` hosts upstream mirror/DNS policy
- Core service deployment order
