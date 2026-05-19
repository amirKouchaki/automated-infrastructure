# Role - common

## Responsibilities

- Apply baseline OS package setup and sudoer bootstrapping for Linux hosts.
- Create `/opt/ansible-venv` with Python packages needed by later Ansible modules.
- Provide reusable host-prep primitives before service roles run.

## Does NOT Manage

- Docker installation (handled by `docker` role).
- Service-specific application stacks.

## Inputs

- `common_prerequisite_packages`
- `common_packages`
- `common_passwordless_sudoers`
- `common_authorized_users_ssh_keys`
- `common_apt_mirror_uri`
- `common_pip_index_url`
- `common_ansible_venv_path`
- `common_ansible_venv_packages`

## Outputs

- Baseline packages installed
- Global pip config available at `/etc/pip.conf`
- Remote Ansible module virtualenv available at `/opt/ansible-venv`
- Passwordless sudoers entries for configured users

## Idempotency Notes

- Uses declarative package/file tasks and can be rerun safely.

## Related Components

- `ansible/playbooks/01-bootstrap.yml`
- `ansible/roles/docker`

## Secrets Required

- None.
