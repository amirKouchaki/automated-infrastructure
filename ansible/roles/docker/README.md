# Role - docker

## Responsibilities

- Install and configure Docker Engine and Docker Compose v2 for Linux hosts.
- Support online/offline installation paths defined by role variables.

## Does NOT Manage

- Service-level compose projects (handled by service roles/playbooks).
- Application-specific runtime configuration.

## Inputs

- `docker_version`
- `docker_install_type`
- `docker_packages`
- `docker_daemon_options`
- Other role defaults/vars in `defaults/` and `vars/`

## Outputs

- Docker packages and daemon configuration
- Docker Compose v2 plugin availability

## Idempotency Notes

- Role task flow is declarative and designed for convergent reruns.

## Related Components

- `ansible/playbooks/01-bootstrap.yml`
- `ansible/roles/common`
- Service roles that use `community.docker.docker_compose_v2`

## Secrets Required

- None by default.
- Any private registry credentials must be sourced from `ansible/vault/*.txt`.
