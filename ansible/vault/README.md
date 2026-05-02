# Ansible Vault Contract

`ansible/vault/` is for Ansible role/application secrets only.

Examples:

- `traefik.txt` (for Traefik/ArvanCloud keys)
- `nexus.txt` (for Nexus role secrets)

## Scope

- Terraform and global config do not read secret files from `ansible/vault/`.
- `ansible/vault/` is consumed only by Ansible execution.

## Configuration

- Default vault identity is configured in `ansible/ansible.cfg`:
  - `vault_identity_list = traefik@ansible/vault/traefik.txt,nexus@ansible/vault/nexus.txt`
- Keep the referenced vault password files present for role decryption.
- You can still override via environment/CLI (`ANSIBLE_VAULT_IDENTITY_LIST`, `--vault-id`, `--ask-vault-pass`).
- Keep vault secret files out of git.

## Safety

- Never commit real secret values.
- Keep role-specific secret naming consistent with each role README.
