# Ansible Vault Contract

`ansible/vault/` is for Ansible role/application secrets only.

Examples:

- `traefik.txt` (for Traefik/ArvanCloud keys)
- `nexus.txt` (for Nexus role secrets)

## Scope

- Terraform and global config do not read secret files from `ansible/vault/`.
- `ansible/vault/` is consumed only by Ansible execution.

## Configuration

- Vault identities/password handling is configured in `ansible/ansible.cfg`.
- Keep vault secret files out of git.

## Safety

- Never commit real secret values.
- Keep role-specific secret naming consistent with each role README.
